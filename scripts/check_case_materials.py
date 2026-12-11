"""Audit built-in resource bytes; explicitly repair provable CRLF-only drift.

No package loader, manifest, historical data, or uploaded package is modified.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from intentflow_core.case_packages import read_directory, portable_path

CASES = ('property-management', 'campus-enrollment')


def check(root, fix=False):
    pending, errors, directories = [], [], []
    for case in CASES:
        directory = root / 'examples' / case
        directories.append(directory)
        try:
            manifest = json.loads((directory / 'manifest.json').read_bytes())
            hashes = manifest['resource_hashes']
            for name, expected in hashes.items():
                portable_path(name)
                path = directory / name
                if path.resolve() != path or not path.is_file():
                    raise ValueError(f'Missing or unsafe resource: {case}/{name}')
                raw = path.read_bytes()
                actual = sha256(raw).hexdigest()
                normalized = raw.replace(b'\r\n', b'\n')
                matches = sha256(normalized).hexdigest() == expected
                print(json.dumps(dict(path=f'{case}/{name}', bytes=len(raw),
                    sha256=actual, expected=expected, crlf=raw.count(b'\r\n'),
                    lf_matches=matches)))
                if actual != expected:
                    if matches and b'\r\n' in raw:
                        pending.append((path, raw, normalized))
                    else:
                        errors.append(f'Content mismatch: {case}/{name}')
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(str(error))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    if pending and not fix:
        print(f'{len(pending)} CRLF-only mismatches; use --fix-line-endings explicitly.', file=sys.stderr)
        return 1
    # Preflight both complete case manifests, including semantic/path constraints,
    # against normalized disposable copies before touching the original resources.
    if fix and pending:
        import tempfile
        import shutil
        with tempfile.TemporaryDirectory() as temporary:
            staged = Path(temporary).resolve()
            for directory in directories:
                copy = staged / directory.name
                shutil.copytree(directory, copy)
                for path, raw, normalized in pending:
                    if path.is_relative_to(directory):
                        (copy / path.relative_to(directory)).write_bytes(normalized)
                read_directory(copy)
        if any(path.read_bytes() != raw for path, raw, _ in pending):
            print('Resources changed during preflight; no repair written.', file=sys.stderr)
            return 1
        for path, _, normalized in pending:
            path.write_bytes(normalized)
            print(f'Repaired CRLF: {path.relative_to(root)}')
    for directory in directories:
        read_directory(directory)
    print(f'OK: {len(directories)} built-in cases; repaired {len(pending) if fix else 0} resources.')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--fix-line-endings', action='store_true')
    parser.add_argument('--root', type=Path, default=ROOT,
                        help='Checkout root; only the two registered built-in case paths are inspected.')
    args = parser.parse_args()
    try:
        return check(args.root.resolve(), args.fix_line_endings)
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
