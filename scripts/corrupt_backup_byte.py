"""Flip one bit in the middle of a file, in place.

Used only to simulate bit-rot/transfer corruption of a backup file in the
disposable-Postgres CI drill, proving the restore path actually rejects a
corrupted backup rather than silently restoring it. Never used against a
real backup or any production path.
"""
import argparse
from pathlib import Path


def corrupt(path):
    data = bytearray(Path(path).read_bytes())
    if not data:
        raise ValueError('Cannot corrupt an empty file')
    mid = len(data) // 2
    data[mid] ^= 0xFF
    Path(path).write_bytes(bytes(data))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    corrupt(args.path)


if __name__ == '__main__':
    main()
