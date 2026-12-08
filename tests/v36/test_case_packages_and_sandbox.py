"""Static case packages are verified before local resource publication."""
import hashlib
import io
import json
import stat
import struct
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app


RESOURCE = 'case-materials/rules.md'
CONTENT = '阅读后核对报名人数。'.encode()


def package(*, entries=None, compression=ZIP_STORED, **changes):
    resources = {RESOURCE: CONTENT} if entries is None else entries
    manifest = {
        'schema_version': 1, 'case_id': 'campus-enrollment', 'adapter_id': 'campus-enrollment',
        'title': '校园活动报名', 'case_version': 'campus-contract-1.1', 'min_app_version': '3.5.0',
        'capabilities': ['four_rounds'], 'rounds': [1, 2, 3, 4], 'decision_options': ['M', 'Q'],
        'resource_hashes': {name: hashlib.sha256(content).hexdigest()
                            for name, content in resources.items() if isinstance(name, str)},
        **changes,
    }
    output = io.BytesIO()
    with ZipFile(output, 'w', compression=compression) as archive:
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False))
        for name, content in resources.items():
            archive.writestr(name, content)
    return output.getvalue()


@pytest.fixture
def local(tmp_path):
    data = tmp_path / 'data'
    app = create_app(data_root=data, allow_case_package_imports=True)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 47000)) as client:
        yield client, data
    app.state.engine.dispose()


def validate(client, raw):
    return client.post('/api/case-packages/validate', content=raw,
                       headers={'content-type': 'application/zip'})


def apply(client, raw, checksum, request_id='example-import'):
    return client.post('/api/case-packages/import', content=raw, headers={
        'content-type':'application/zip', 'x-validation-hash':checksum,
        'x-request-id':request_id, 'x-confirmed':'true'})


@pytest.mark.parametrize('name', [
    '../escape.md', '/absolute.md', 'C:/drive.md', '\\\\host\\share\\network.md',
    'case-materials/../escape.md', 'case-materials/CON.md', 'case-materials/name.md:alternate',
])
def test_paths_outside_portable_package_are_rejected(local, name):
    client, data = local
    response = validate(client, package(entries={name: CONTENT}))
    assert response.status_code == 400, response.text
    assert not (data / 'case-packages').exists()
    assert not (data.parent / 'escape.md').exists()


def test_link_collision_and_file_over_directory_are_rejected(local):
    client, data = local
    symlink = ZipInfo('case-materials/symlink.md')
    symlink.create_system = 3
    symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
    hardlink = ZipInfo('case-materials/hardlink.md')
    record = b'\x00' * 12 + b'other.md'
    hardlink.extra = struct.pack('<HH', 0x000d, len(record)) + record
    entries = [
        {symlink: b'target.md'}, {hardlink: CONTENT},
        {'case-materials/Readme.md':CONTENT, 'case-materials/readme.md':CONTENT},
        {'case-materials/A/one.md':CONTENT, 'case-materials/a/two.md':CONTENT},
        {'case-materials/path.md':CONTENT, 'case-materials/path.md/nested.md':CONTENT},
    ]
    for invalid in entries:
        response = validate(client, package(entries=invalid))
        assert response.status_code == 400, response.text
    assert not (data / 'case-packages').exists()


def test_zip_limits_on_count_total_members_and_ratio(local, monkeypatch):
    from intentflow_core import case_packages
    client, data = local
    with monkeypatch.context() as limits:
        limits.setattr(case_packages, 'MAX_FILES', 2)
        response = validate(client, package(entries={'a.md':CONTENT,'b.md':CONTENT}))
        assert response.status_code == 400 and '文件数' in response.text
    with monkeypatch.context() as limits:
        limits.setattr(case_packages, 'MAX_TOTAL_BYTES', 1600)
        response = validate(client, package(entries={'a.md':b'a'*800, 'b.md':b'b'*800}))
        assert response.status_code == 400 and '总字节' in response.text
    with monkeypatch.context() as limits:
        limits.setattr(case_packages, 'MAX_FILE_BYTES', 1024)
        response = validate(client, package(entries={'a.md':b'a'*2048}))
        assert response.status_code == 400 and '单文件' in response.text
    response = validate(client, package(compression=ZIP_DEFLATED, entries={'large.md':b'a'*64000}))
    assert response.status_code == 400 and '压缩比' in response.text
    assert not (data / 'case-packages').exists()


@pytest.mark.parametrize('changes', [
    {'adapter_id':'external-module'}, {'min_app_version':'99.0.0'},
    {'resource_hashes':{RESOURCE:'0'*64}}, {'resource_hashes':{}},
    {'schema_version':True}, {'case_id':'property-management'},
])
def test_manifest_identity_app_and_hashes_are_verified(local, changes):
    client, data = local
    response = validate(client, package(**changes))
    assert response.status_code == 400, response.text
    assert not (data / 'case-packages').exists()


def test_import_is_local_confirmed_version_pinned_and_idempotent(local, tmp_path):
    client, data = local
    raw = package()
    checked = validate(client, raw)
    assert checked.status_code == 200, checked.text
    digest = checked.json()['validation_hash']
    assert not (data / 'case-packages').exists()
    assert apply(client, raw, '0'*64).status_code == 409
    first = apply(client, raw, digest)
    assert first.status_code == 201, first.text
    repeated = apply(client, raw, digest)
    assert repeated.status_code == 200 and first.json() == repeated.json()
    revised = package(case_version='campus-contract-1.2')
    revised_hash = validate(client, revised).json()['validation_hash']
    assert apply(client, revised, revised_hash).status_code == 409
    self_same_version = package(title='同标签的不同案例')
    varied = validate(client, self_same_version).json()['validation_hash']
    assert apply(client, self_same_version, varied, 'another-import').status_code == 409
    assert (data/'case-packages'/'campus-enrollment'/'campus-contract-1.1'/RESOURCE).read_bytes() == CONTENT
    catalog = client.get('/api/cases').json()
    assert any(item['case_version'] == 'campus-contract-1.1' for item in catalog['cases'])

    blocked_data = tmp_path / 'blocked'
    app = create_app(data_root=blocked_data)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 47000)) as blocked:
        assert validate(blocked, raw).status_code == 200
        assert apply(blocked, raw, digest).status_code == 403
    app.state.engine.dispose()
    assert not (blocked_data / 'case-packages').exists()
