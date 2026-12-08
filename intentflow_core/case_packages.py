"""Bounded ZIP validation and publication of immutable static case editions."""
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import ip_address
from contextlib import ExitStack
import json
import ntpath
from pathlib import Path, PureWindowsPath
import re
import stat
import struct
from tempfile import TemporaryDirectory
from unicodedata import normalize
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile

from packaging.version import InvalidVersion, Version

from intentflow_core.case_adapter import ADAPTER_REGISTRY
from intentflow_core.release import VERSION
from intentflow_core.startup import lease
from intentflow_core.versioning import VersionConflict


MAX_FILES = 1000
MAX_TOTAL_BYTES = 100 * 1024 * 1024
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_RATIO = 100
MAX_ARCHIVE_BYTES = MAX_TOTAL_BYTES + 12 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
STATIC_SUFFIXES = frozenset({'.md', '.json', '.csv'})
CAPABILITIES = frozenset({'four_rounds', 'finite_decisions_r3', 'evidence_feedback_v2', 'maintenance_events_r4'})
ID = re.compile(r'[a-z0-9][a-z0-9._-]{0,79}', re.ASCII)
SHA256 = re.compile(r'[0-9a-f]{64}', re.ASCII)
MANIFEST_KEYS = frozenset({'schema_version', 'case_id', 'title', 'case_version', 'min_app_version', 'adapter_id',
                           'capabilities', 'rounds', 'decision_options', 'resource_hashes'})

def windows_reserved(name):
    if hasattr(ntpath, 'isreserved'):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()


def is_loopback(host):
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def unique_keys(items):
    document = {}
    for key, value in items:
        if key in document:
            raise ValueError('JSON 中存在重复字段')
        document[key] = value
    return document


def canonical(document):
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


@dataclass(frozen=True)
class Package:
    manifest: dict

    @property
    def validation_hash(self):
        return sha256(canonical(self.manifest)).hexdigest()

    def receipt(self):
        return {**self.manifest, 'validation_hash':self.validation_hash}


def portable_path(name):
    parts = name.split('/')
    if len(name) > 240 or normalize('NFC', name) != name:
        raise ValueError('案例包路径长度或字符规范不受支持')
    for segment in parts:
        if (not segment or segment in {'.', '..'} or segment.startswith('.') or segment.endswith(('.', ' '))
                or windows_reserved(segment)
                or any(ord(char) < 32 or char in '\\:<>"|?*' for char in segment)):
            raise ValueError('案例包只允许可移植的相对文件路径')
    return parts


def check_extra_fields(info):
    offset = 0
    while offset < len(info.extra):
        if len(info.extra) - offset < 4:
            raise ValueError('ZIP 附加属性格式不正确')
        tag, size = struct.unpack_from('<HH', info.extra, offset)
        offset += 4 + size
        # UNIX link targets and ASi link metadata are not static resources.
        if tag in {0x000D, 0x756E} or offset > len(info.extra):
            raise ValueError('案例包不支持链接或不完整的 ZIP 附加属性')


def check_end_record(stream):
    length = stream.seek(0, 2)
    if length > MAX_ARCHIVE_BYTES:
        raise ValueError('案例包压缩文件超过上传上限')
    trailing_bytes = min(length, 65535 + 22)
    stream.seek(length - trailing_bytes)
    ending = stream.read(trailing_bytes)
    offset = ending.rfind(b'PK\x05\x06')
    if offset < 0 or offset + 22 > len(ending):
        raise ValueError('缺少 ZIP 目录结束记录')
    _, disk, central_disk, disk_count, total_count, central_size, central_offset, comment = struct.unpack_from(
        '<4s4H2LH', ending, offset)
    if (disk or central_disk or disk_count != total_count or total_count > MAX_FILES * 10 + 1
            or central_size > 8 * 1024 * 1024 or central_offset + central_size != length-trailing_bytes+offset
            or offset + 22 + comment != len(ending)):
        raise ValueError('ZIP 目录格式不受支持或条目数超过上限')


def archive_files(archive):
    files = {}
    paths = {}
    explicit = set()
    byte_count = 0
    for info in archive.infolist():
        directory = info.is_dir()
        name = info.orig_filename.removesuffix('/') if directory else info.orig_filename
        parts = portable_path(name)
        mode = stat.S_IFMT(info.external_attr >> 16)
        if mode not in {0, stat.S_IFDIR if directory else stat.S_IFREG}:
            raise ValueError('案例包不支持链接和特殊文件')
        check_extra_fields(info)
        if info.flag_bits & 1 or info.compress_type not in {ZIP_STORED, ZIP_DEFLATED}:
            raise ValueError('案例包只支持未加密的常规 ZIP 条目')
        for depth in range(1, len(parts) + 1):
            prefix = '/'.join(parts[:depth])
            key = prefix.casefold()
            node_type = 'file' if depth == len(parts) and not directory else 'directory'
            if key in paths and paths[key] != (prefix, node_type):
                raise ValueError('ZIP 中路径大小写冲突或文件覆盖目录')
            paths[key] = (prefix, node_type)
        if name in explicit:
            raise ValueError('ZIP 中存在重复路径')
        explicit.add(name)
        if directory:
            if info.file_size:
                raise ValueError('ZIP 目录条目不能含文件内容')
            continue
        if Path(name).suffix not in STATIC_SUFFIXES:
            raise ValueError('案例包只支持 Markdown、JSON 和 CSV 静态资源')
        if info.file_size > MAX_FILE_BYTES:
            raise ValueError('ZIP 单文件超过解压上限')
        if info.file_size > MAX_RATIO * max(info.compress_size, 1):
            raise ValueError('ZIP 条目压缩比超过上限')
        byte_count += info.file_size
        if byte_count > MAX_TOTAL_BYTES:
            raise ValueError('ZIP 解压总字节数超过上限')
        files[name] = info
        if len(files) > MAX_FILES:
            raise ValueError('ZIP 文件数超过上限')
    if 'manifest.json' not in files:
        raise ValueError('案例包根目录缺少 manifest.json')
    return files


def inspect_manifest(content, files):
    manifest = json.loads(content.decode('utf-8'), object_pairs_hook=unique_keys)
    if (not isinstance(manifest, dict) or set(manifest) != MANIFEST_KEYS
            or type(manifest['schema_version']) is not int or manifest['schema_version'] != 1):
        raise ValueError('案例包清单字段或版本无效')
    for key in ('case_id', 'case_version', 'adapter_id'):
        value = manifest[key]
        if not isinstance(value, str) or not ID.fullmatch(value):
            raise ValueError('案例、方案适配器或版本标识无效')
        portable_path(value)
    if manifest['adapter_id'] not in ADAPTER_REGISTRY or manifest['adapter_id'] != manifest['case_id']:
        raise ValueError('案例未匹配应用内登记的适配器')
    title = manifest['title']
    if not isinstance(title, str) or not title.strip() or len(title) > 160:
        raise ValueError('案例标题无效')
    try:
        minimum = manifest['min_app_version']
        if not isinstance(minimum, str) or len(minimum) > 40 or Version(minimum) > Version(VERSION):
            raise ValueError('当前应用版本低于案例包要求')
    except InvalidVersion as exc:
        raise ValueError('案例包要求的应用版本无效') from exc
    rounds = manifest['rounds']
    if rounds != [1, 2, 3, 4] or any(type(number) is not int for number in rounds):
        raise ValueError('案例包必须声明四轮')
    for key, validator in (('capabilities', CAPABILITIES.__contains__),
                           ('decision_options', lambda value: re.fullmatch(r'[A-Z][A-Z0-9]{0,15}', value))):
        values = manifest[key]
        if (not isinstance(values, list) or any(not isinstance(item, str) or not validator(item) for item in values)
                or len(values) != len(set(values))):
            raise ValueError('案例包能力或方案声明无效')
    hashes = manifest['resource_hashes']
    if (not isinstance(hashes, dict) or not hashes or set(hashes) != set(files) - {'manifest.json'}
            or any(not isinstance(item, str) or not SHA256.fullmatch(item) for item in hashes.values())):
        raise ValueError('案例包资源清单必须提供每个静态文件的 SHA-256')
    return Package(manifest)


def read_entry(archive, info, consumed, destination=None):
    total = 0
    content = bytearray()
    with archive.open(info) as member:
        while chunk := member.read(CHUNK_SIZE):
            total += len(chunk)
            if total > MAX_FILE_BYTES or total > info.file_size:
                raise ValueError('ZIP 单文件超过解压上限')
            if total > MAX_RATIO * max(info.compress_size, 1):
                raise ValueError('ZIP 条目压缩比超过上限')
            if consumed + total > MAX_TOTAL_BYTES:
                raise ValueError('ZIP 解压总字节数超过上限')
            content.extend(chunk)
    if total != info.file_size:
        raise ValueError('ZIP 条目未能完整解压')
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    return content


def read_package(stream, destination=None):
    try:
        check_end_record(stream)
        with ZipFile(stream) as archive:
            files = archive_files(archive)
            manifest = read_entry(archive, files['manifest.json'], 0)
            package = inspect_manifest(manifest, files)
            consumed = len(manifest)
            for name, expected in package.manifest['resource_hashes'].items():
                content = read_entry(archive, files[name], consumed, destination / name if destination else None)
                consumed += len(content)
                if sha256(content).hexdigest() != expected:
                    raise ValueError(f'资源 SHA-256 核对失败：{name}')
                text = content.decode('utf-8')
                if Path(name).suffix == '.json':
                    json.loads(text, object_pairs_hook=unique_keys)
            if destination:
                (destination / 'manifest.json').write_bytes(canonical(package.manifest))
            return package
    except (BadZipFile, UnicodeError, NotImplementedError, RuntimeError):
        raise ValueError('案例包包含无效 ZIP 或非 UTF-8 静态内容') from None


def read_directory(directory):
    path = directory/'manifest.json'
    if path.resolve() != path or not path.is_file():
        raise ValueError('未找到登记的案例包清单')
    with path.open('rb') as stream:
        content = stream.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise ValueError('案例包清单超过单文件上限')
    preview = json.loads(content, object_pairs_hook=unique_keys)
    if not isinstance(preview, dict) or not isinstance(preview.get('resource_hashes'), dict):
        raise ValueError('案例包资源清单格式无效')
    paths = set(preview['resource_hashes']) | {'manifest.json'}
    if len(paths) > MAX_FILES:
        raise ValueError('案例包文件数超过上限')
    package = inspect_manifest(content, paths)
    total = len(content)
    for name, expected in package.manifest['resource_hashes'].items():
        portable_path(name)
        resource = directory/name
        if resource.suffix not in STATIC_SUFFIXES or resource.resolve() != resource or not resource.is_file():
            raise ValueError(f'案例包资源路径或类型无效：{name}')
        with resource.open('rb') as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES or sha256(data).hexdigest() != expected:
            raise ValueError(f'案例包资源大小或 SHA-256 不匹配：{name}')
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise ValueError('案例包资源总字节超过上限')
    return package


def binding(package, source):
    manifest = package.manifest
    return {'case_id':manifest['case_id'], 'case_version':manifest['case_version'],
            'adapter_id':manifest['adapter_id'], 'validation_hash':package.validation_hash,
            'resource_hashes':manifest['resource_hashes'], 'source':source}


def builtin_binding(root, case_id):
    return binding(read_directory(root/'examples'/case_id), 'builtin')


class CasePackageStore:
    def __init__(self, data_root):
        self.root = Path(data_root).resolve() / 'case-packages'

    def catalog(self):
        manifests = []
        for path in sorted(self.root.glob('*/*/manifest.json')):
            if path.resolve() != path or not path.is_file():
                continue
            try:
                package = Package(json.loads(path.read_text(encoding='utf-8')))
                if (path.parent.parent.name, path.parent.name) == (
                        package.manifest['case_id'], package.manifest['case_version']):
                    manifests.append(package.receipt())
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return manifests

    def find(self, case_id, case_version):
        if case_id not in ADAPTER_REGISTRY or not isinstance(case_version, str) or not ID.fullmatch(case_version):
            raise ValueError('案例或版本标识无效')
        portable_path(case_version)
        directory = self.root/case_id/case_version
        package = read_directory(directory)
        if (package.manifest['case_id'], package.manifest['case_version']) != (case_id, case_version):
            raise ValueError('案例包清单与登记位置不一致')
        return package, directory

    def install(self, stream, expected_hash, request_id):
        package = read_package(stream)
        if package.validation_hash != expected_hash:
            raise VersionConflict('案例包与已核对的预检结果不一致')
        target = self.root / package.manifest['case_id'] / package.manifest['case_version']
        request = self.root / '.requests' / (sha256(request_id.encode()).hexdigest() + '.json')
        lock = self.root / '.import.lock'
        if any(path.resolve() != path for path in (target, request, lock)):
            raise ValueError('案例包存储目录包含链接')
        with ExitStack() as guard:
            try:
                guard.enter_context(lease(lock, timeout=5))
            except RuntimeError:
                raise VersionConflict('已有案例包正在导入，请稍后重试') from None
            if request.exists() and request.read_text(encoding='utf-8') != expected_hash:
                raise VersionConflict('请求编号已用于另一个案例包')
            existing = target / 'manifest.json'
            if existing.exists() and existing.read_bytes() != canonical(package.manifest):
                raise VersionConflict('已有同版本案例包，无法覆盖既有资源')
            request.parent.mkdir(parents=True, exist_ok=True)
            if not request.exists():
                pending = request.with_suffix('.tmp')
                if pending.resolve() != pending:
                    raise ValueError('案例包请求目录包含链接')
                pending.write_text(expected_hash, encoding='utf-8')
                pending.replace(request)
            if existing.exists():
                return package, False
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix='.import-', dir=self.root) as temporary:
                staged = Path(temporary) / 'package'
                staged.mkdir()
                read_package(stream, staged)
                staged.rename(target)
            return package, True
