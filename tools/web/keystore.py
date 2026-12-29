"""Alpaca market data credentials in one generic password in the user's default
macOS keychain. Storage is a UTF-8 JSON object with key_id, secret and feed.
The OS may request access or unlocking. No fallback file, command or environment
variable is used. Only read() requests the saved secret from Security.framework.
"""

from contextlib import contextmanager
import ctypes as ct
from functools import lru_cache
import json
import threading
import sys


class KeyStoreError(ValueError):
    """A displayable error which never includes credentials or the native payload."""


_SERVICE = b"Single Stock Lab Alpaca"
_ACCOUNT = b"market-data"
_NAMES = (len(_SERVICE), _SERVICE, len(_ACCOUNT), _ACCOUNT)
_NOT_FOUND = -25300
_LOCK = threading.Lock()
_BAD_DATA = "Alpaca 凭据格式有误，请重新填写并保存。"
_UNAVAILABLE = "无法访问 macOS 钥匙串，请检查钥匙串是否已解锁并允许访问。"


@lru_cache(maxsize=1)
def _native():
    # OSStatus is signed 32-bit. Never let ctypes truncate the retained CF refs.
    sec = ct.CDLL("/System/Library/Frameworks/Security.framework/Security")
    cf = ct.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    ref, size, text = ct.c_void_p, ct.c_uint32, ct.c_char_p
    out = ct.POINTER(ref)
    target = [ref, size, text, size, text]
    for func, args in [
        (sec.SecKeychainCopyDefault, [out]),
        (sec.SecKeychainFindGenericPassword, target + [ct.POINTER(size), out, out]),
        (sec.SecKeychainAddGenericPassword, target + [size, ref, out]),
        (sec.SecKeychainItemModifyAttributesAndData, [ref, ref, size, ref]),
        (sec.SecKeychainItemDelete, [ref]),
        (sec.SecKeychainItemFreeContent, [ref, ref]),
    ]:
        func.argtypes, func.restype = args, ct.c_int32
    cf.CFRelease.argtypes, cf.CFRelease.restype = [ref], None
    return sec, cf.CFRelease


def _check(code):
    if code == -128:
        raise KeyStoreError("已取消钥匙串访问。")
    if code:
        raise KeyStoreError(_UNAVAILABLE)


@contextmanager
def _keychain():
    # Serialize lookups and updates across the local HTTP request threads.
    with _LOCK:
        try:
            sec, release = _native()
            chain = ct.c_void_p()
            _check(sec.SecKeychainCopyDefault(ct.byref(chain)))
            if not chain:
                raise KeyStoreError(_UNAVAILABLE)
            try:
                yield sec, chain, release
            finally:
                release(chain)
        except (OSError, AttributeError, ct.ArgumentError):
            raise KeyStoreError(_UNAVAILABLE) from None


def _fields(key_id, secret, feed):
    values = key_id, secret, feed
    if not all(
        isinstance(v, str) and v.strip() and v.isprintable() and len(v) <= 1024 for v in values
    ):
        raise KeyStoreError(_BAD_DATA)
    return values


def read() -> tuple[str, str, str] | None:
    """Return (key ID, secret, feed), or None only if this item does not exist."""
    if sys.platform != "darwin":
        return None
    with _keychain() as (sec, chain, _):
        size, data = ct.c_uint32(), ct.c_void_p()
        status = sec.SecKeychainFindGenericPassword(
            chain, *_NAMES, ct.byref(size), ct.byref(data), None
        )
        if status == _NOT_FOUND:
            return None
        _check(status)
        try:
            if not data or not 0 < size.value <= 16384:
                raise KeyStoreError(_BAD_DATA)
            obj = json.loads(ct.string_at(data, size.value).decode("utf-8"))
            return _fields(obj["key_id"], obj["secret"], obj["feed"])
        except (KeyError, TypeError, ValueError, RecursionError):
            raise KeyStoreError(_BAD_DATA) from None
        finally:
            if data:
                sec.SecKeychainItemFreeContent(None, data)


def _change(payload):
    with _keychain() as (sec, chain, release):
        item = ct.c_void_p()
        status = sec.SecKeychainFindGenericPassword(chain, *_NAMES, None, None, ct.byref(item))
        if status == _NOT_FOUND:
            if payload is not None:
                _check(
                    sec.SecKeychainAddGenericPassword(chain, *_NAMES, len(payload), payload, None)
                )
            return
        _check(status)
        if not item:
            raise KeyStoreError(_UNAVAILABLE)
        try:
            if payload is None:
                _check(sec.SecKeychainItemDelete(item))
            else:
                _check(
                    sec.SecKeychainItemModifyAttributesAndData(item, None, len(payload), payload)
                )
        finally:
            release(item)


def write(key_id: str, secret: str, feed: str) -> None:
    """Add or update in place, preserving existing item access settings."""
    _fields(key_id, secret, feed)
    payload = json.dumps(
        dict(key_id=key_id, secret=secret, feed=feed), ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    _change(payload)


def clear() -> None:
    """Delete only this service/account pair. A missing entry is already clear."""
    _change(None)
