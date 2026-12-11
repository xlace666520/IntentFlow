"""Built-in byte integrity and explicit all-or-nothing newline repair."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from intentflow_core.case_packages import read_directory

ROOT = Path(__file__).resolve().parents[2]
CASES = ('property-management', 'campus-enrollment')


@pytest.mark.parametrize('case', CASES)
def test_builtin_material_bytes(case):
    directory = ROOT / 'examples' / case
    package = read_directory(directory)
    for name, expected in package.manifest['resource_hashes'].items():
        raw = (directory / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        text = raw.decode('utf-8')
        assert text.splitlines() == text.replace('\r\n', '\n').splitlines()
        if name.endswith('.json'):
            assert json.loads(text) == json.loads(raw)


def copy_cases(tmp_path):
    for case in CASES:
        shutil.copytree(ROOT / 'examples' / case, tmp_path / 'examples' / case)
    return tmp_path


def run_tool(root, *args):
    return subprocess.run([sys.executable, str(ROOT / 'scripts/check_case_materials.py'),
                           '--root', str(root), *args], capture_output=True, text=True)


def resources(root):
    for case in CASES:
        directory = root / 'examples' / case
        manifest = json.loads((directory / 'manifest.json').read_bytes())
        for name, expected in manifest['resource_hashes'].items():
            yield directory / name, expected


def normalize_copy(root):
    for path, expected in resources(root):
        raw = path.read_bytes().replace(b'\r\n', b'\n')
        assert hashlib.sha256(raw).hexdigest() == expected
        path.write_bytes(raw)


def test_explicit_repair_restores_exact_manifest_bytes(tmp_path):
    root = copy_cases(tmp_path)
    normalize_copy(root)
    originals = {p: p.read_bytes() for p, _ in resources(root)}
    for path, raw in originals.items():
        path.write_bytes(raw.replace(b'\n', b'\r\n'))
    assert run_tool(root, '--check').returncode != 0
    result = run_tool(root, '--fix-line-endings')
    assert result.returncode == 0, result.stdout + result.stderr
    assert all(p.read_bytes() == raw for p, raw in originals.items())
    assert run_tool(root, '--check').returncode == 0


@pytest.mark.parametrize('damage', ['content', 'missing', 'bom', 'content-and-crlf'])
def test_repair_preflights_every_resource_before_writing(tmp_path, damage):
    root = copy_cases(tmp_path)
    normalize_copy(root)
    paths = [p for p, _ in resources(root)]
    paths[0].write_bytes(paths[0].read_bytes().replace(b'\n', b'\r\n'))
    victim = paths[-1]
    if damage == 'missing':
        victim.unlink()
    elif damage == 'bom':
        victim.write_bytes(b'\xef\xbb\xbf' + victim.read_bytes())
    else:
        raw = victim.read_bytes() + b'changed'
        victim.write_bytes(raw.replace(b'\n', b'\r\n') if damage.endswith('crlf') else raw)
    before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    assert run_tool(root, '--fix-line-endings').returncode != 0
    assert {p: p.read_bytes() for p in root.rglob('*') if p.is_file()} == before
