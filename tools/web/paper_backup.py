"""Opt-in, current-user Windows backup of one Alpaca Paper Trading key pair.

Only ciphertext goes into the user's OneDrive/key directory. Loading the backup
requires an explicit local settings action, never a page load or service start.
"""

import ctypes as ct
import json
import os
from pathlib import Path
import sys
import tempfile

from keystore import KeyStoreError


_NAME = "Alpaca-Paper.dpapi"
_FAILED = "无法使用当前 Windows 账户加密或解密模拟密钥。"
_EXISTS = "保留了 OneDrive 中的已有备份。如需更换，请先移走原文件。"
_INVALID = "无法读取模拟密钥备份，请检查文件和本机 Windows 账户。"
_LIMIT = 16384


def _path():
    root = os.environ.get("OneDriveConsumer") or os.environ.get("OneDrive")
    if sys.platform == "win32" and root:
        folder = Path(root)
        target = folder / "key"
        if (
            folder.is_absolute() and folder.is_dir() and not target.is_symlink()
            and (not target.exists() or target.is_dir())
            and target.resolve() == folder.resolve() / "key"
        ):
            return target / _NAME
    return None


def availability():
    try:
        path = _path()
        if path is not None and not path.is_symlink():
            return "saved" if path.is_file() else "available"
    except OSError:
        pass
    return None


class _Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("data", ct.c_void_p)]


def _dpapi(data, *, protect):
    """Use DPAPI in the interactive user's scope, with prompting disabled."""
    buf = ct.create_string_buffer(data)
    src, dst = _Blob(len(data), ct.addressof(buf)), _Blob()
    try:
        dll = ct.WinDLL("crypt32.dll")
        op = dll.CryptProtectData if protect else dll.CryptUnprotectData
        release = ct.WinDLL("kernel32.dll").LocalFree
        ref, ptr = ct.POINTER(_Blob), ct.c_void_p
        op.argtypes = [ref, ptr, ref, ptr, ptr, ct.c_uint32, ref]
        op.restype = ct.c_int
        release.argtypes, release.restype = [ptr], ptr
        if not op(ct.byref(src), None, None, None, None, 1, ct.byref(dst)):
            raise KeyStoreError(_FAILED)
        if not dst.data or not 0 < dst.size <= _LIMIT:
            raise KeyStoreError(_FAILED)
        return ct.string_at(dst.data, dst.size)
    except (OSError, AttributeError, ct.ArgumentError):
        raise KeyStoreError(_FAILED) from None
    finally:
        ct.memset(src.data, 0, src.size)
        if dst.data:
            ct.memset(dst.data, 0, dst.size)
            release(dst.data)


def save(key_id, secret):
    if not key_id.startswith("PK"):
        raise KeyStoreError("仅支持备份 Paper Trading 模拟密钥，请检查 Key ID。")
    try:
        path = _path()
        if path is None:
            raise KeyStoreError("未找到本机 OneDrive 文件夹。")
        path.parent.mkdir(exist_ok=True)
        if path != _path() or path.exists() or path.is_symlink():
            raise KeyStoreError(_EXISTS)
        clear = json.dumps({"key_id": key_id, "secret": secret}).encode("utf-8")
        encrypted = _dpapi(clear, protect=True)
        # A same-volume rename on Windows never replaces an existing target.
        with tempfile.TemporaryDirectory(dir=path.parent) as staging:
            tmp = Path(staging) / _NAME
            tmp.write_bytes(encrypted)
            if _dpapi(tmp.read_bytes(), protect=False) != clear:
                raise KeyStoreError(_FAILED)
            tmp.rename(path)
    except FileExistsError:
        raise KeyStoreError(_EXISTS) from None
    except OSError:
        raise KeyStoreError("无法写入 OneDrive 的 key 文件夹，请检查目录权限。") from None


def load():
    try:
        path = _path()
        if path is None or path.is_symlink() or not path.is_file():
            raise KeyStoreError(_INVALID)
        with path.open("rb") as stream:
            data = stream.read(_LIMIT + 1)
        if not 0 < len(data) <= _LIMIT:
            raise KeyStoreError(_INVALID)
        payload = json.loads(_dpapi(data, protect=False))
        key, secret = payload["key_id"], payload["secret"]
        if not isinstance(key, str) or not key.startswith("PK") or not isinstance(secret, str):
            raise KeyStoreError(_INVALID)
        return key, secret
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        raise KeyStoreError(_INVALID) from None
