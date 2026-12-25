"""Verify the exact file set and SHA-256 digests of the candidate directory."""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    try:
        expected = {}
        for line in (ROOT / 'MANIFEST.sha256').read_text().splitlines():
            digest, name = line.split('  ', 1)
            if name in expected:
                raise ValueError(f'duplicate manifest path: {name}')
            expected[name] = digest
        files = {p.relative_to(ROOT).as_posix(): p for p in ROOT.rglob('*')
                 if p.is_file() and p != ROOT / 'MANIFEST.sha256'}
        if set(files) != set(expected):
            raise ValueError(f'file set mismatch: {sorted(set(files) ^ set(expected))}')
        for name, path in files.items():
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected[name]:
                raise ValueError(f'digest mismatch or symlink: {name}')
    except (ValueError, OSError) as error:
        print(f'FAIL: {error}', file=sys.stderr)
        return 1
    print(f'PASS: {len(files)}/{len(files)} SHA-256 digests, exact file set')
    return 0


if __name__ == '__main__':
    sys.exit(main())
