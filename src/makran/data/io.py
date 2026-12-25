"""Read verified input bytes and publish into a new output directory."""
from __future__ import annotations

import hashlib
import json
import re
import ctypes
import errno
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from makran.errors import InputValidationError


def verified_bytes(path: Path, expected: str) -> bytes:
    """Return exactly the bytes checked against a required SHA-256 digest."""
    if not path.is_file():
        raise InputValidationError(f"Required input not found: {path}")
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
        raise InputValidationError(f"A 64-character expected SHA-256 is required for {path}")
    payload = path.read_bytes()
    actual = hashlib.sha256(payload).hexdigest()
    if actual != expected.lower():
        raise InputValidationError(f"SHA-256 mismatch for {path}: expected {expected.lower()}, got {actual}")
    return payload


def validate_output_path(root: Path, directory: Path) -> Path:
    """Require an existing explicit root and a fresh direct child outside archives."""
    root = root.absolute()
    directory = directory.absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError(f'Output root must exist and contain no symlinks: {root}')
    repository = Path(__file__).resolve().parents[3]
    protected = [repository.parent / 'Makran', repository.parent / 'makran-github', repository]
    if any(root == path or path in root.parents for path in protected):
        raise ValueError(f'Output root is inside a protected research directory: {root}')
    if directory.parent != root or directory.resolve().parent != root or directory.name in ('', '.', '..'):
        raise ValueError('Output directory must be a direct child of the permitted root without symlinks')
    if directory.exists() or directory.is_symlink():
        raise FileExistsError(f'Output directory already exists: {directory}')
    return directory


def write_new_run(directory: Path, outputs: dict[str, object], root: Path) -> None:
    """Atomically publish a complete new run without replacing an existing entry."""
    if not outputs or any(Path(name).name != name for name in outputs):
        raise ValueError("Output names must be nonempty, simple filenames")
    directory = validate_output_path(root, directory)
    temporary = Path(tempfile.mkdtemp(prefix='.makran-pending-', dir=root))
    try:
        for name, value in outputs.items():
            if isinstance(value, bytes):
                with (temporary / name).open('xb') as stream:
                    stream.write(value)
            else:
                with (temporary / name).open('x', encoding='utf-8') as stream:
                    json.dump(value, stream, indent=2, allow_nan=False)
                    stream.write('\n')
        validate_output_path(root, directory)
        libc = ctypes.CDLL(None, use_errno=True)
        rename = getattr(libc, 'renameat2', None)
        if rename is None:
            raise OSError(errno.ENOTSUP, 'Atomic no-replace directory publication is unavailable')
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        if rename(-100, os.fsencode(temporary), -100, os.fsencode(directory), 1) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), str(directory))
    except Exception as error:
        shutil.rmtree(temporary, ignore_errors=True)
        failure = root / f'.makran-failed-{uuid.uuid4().hex}.json'
        try:
            with failure.open('x', encoding='utf-8') as stream:
                json.dump({'status': 'failed', 'intended_run': directory.name, 'error': str(error)}, stream)
        except OSError:
            pass
        raise
