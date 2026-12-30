"""US market-data preferences and incremental pulls. No order or account endpoints."""

import os
import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from threading import RLock, Lock

import alpaca_feed
import barstore
import keystore
import paper_backup

_ENV = (
    ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY"),
    ("ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"),
    ("ALPACA_API_KEY", "ALPACA_SECRET_KEY"),
    ("ALPACA_API_KEY", "ALPACA_API_SECRET"),
)
ENV_KEYS = {name for pair in _ENV for name in pair}
_FEEDS = ("sip", "iex")
_ERRORS = {
    "rate": "Alpaca 请求达到频率上限，请稍后再试。",
    "auth": "Alpaca 未通过身份验证，请检查 Key ID 与 Secret Key 是否配对。",
    "permission": "当前密钥缺少所需的行情权限，请在 Alpaca 检查权限。",
    "data": "Alpaca 行情或公司行动数据不完整，已停止使用这批数据。",
    "empty": "Alpaca 未返回足够的已收盘日线。",
    "unavailable": "暂时无法连接 Alpaca，请检查网络后重试。",
}
_PROFILE_LOCK = RLock()
_SYNC = Lock()
_initialized = False
_credentials = None
_feed = None
_source = "none"
_state = "missing"
_message = ""
_retry_at = 0.0


class SettingsError(ValueError):
    """Only safe, human-readable messages can reach the settings UI."""


def _keys(key, secret):
    # Reject whitespace/control characters before constructing any HTTP headers.
    if not all(
        isinstance(v, str) and re.fullmatch(r"[!-~]{8,256}", v.strip()) for v in (key, secret)
    ):
        raise SettingsError("请填写完整的 Key ID 和 Secret Key，检查是否有空格或换行。")
    return key.strip(), secret.strip()


def _init():
    global _initialized, _credentials, _feed, _source, _state, _message
    if _initialized:
        return
    _initialized = True
    try:
        for a, b in _ENV:
            if os.getenv(a) and os.getenv(b):
                _credentials = _keys(os.environ[a], os.environ[b])
                _source, _state = "environment", "ready"
                return
        saved = keystore.read()
        if saved:
            key, secret, feed = saved
            if feed not in _FEEDS:
                raise SettingsError("保存的行情类型无效，请重新连接。")
            _credentials = _keys(key, secret)
            _feed, _source, _state = feed, "keychain", "ready"
    except (keystore.KeyStoreError, SettingsError) as exc:
        _state, _message = "error", str(exc)


def verified_feed():
    """Safe for read-only clients. Avoid keychain access and account metadata."""
    with _PROFILE_LOCK:
        return _feed if _state == "verified" and _feed in _FEEDS else None


def status():
    with _PROFILE_LOCK:
        _init()
        return dict(
            configured=bool(_credentials),
            feed=_feed,
            source=_source,
            state=_state,
            message=_message,
            paper_backup=paper_backup.availability(),
        )


def _problem(exc):
    return _ERRORS.get(getattr(exc, "kind", None), "Alpaca 行情校验失败，请稍后重试。")


def configure(request):
    """Validate before changing anything. Failed updates leave the old setup intact."""
    global _credentials, _feed, _source, _state, _message, _retry_at
    with _PROFILE_LOCK:
        _init()
        action = request.get("action")
        if action == "disconnect":
            if _source == "environment":
                raise SettingsError("请从启动环境中移除 Alpaca 变量后重启。")
            if _source == "keychain":
                keystore.clear()
            _credentials, _feed, _source = None, None, "none"
            _state, _message, _retry_at = "missing", "", 0.0
            return status()
        if action == "backup":
            paper_backup.save(*_keys(request.get("key_id"), request.get("secret")))
            return status()
        if action == "restore":
            if _credentials:
                raise SettingsError("请先断开现有连接，再从 OneDrive 连接。")
            creds, persist = _keys(*paper_backup.load()), False
        elif action == "connect":
            if _source == "environment":
                raise SettingsError("请在启动环境中更新密钥。")
            creds = _keys(request.get("key_id"), request.get("secret"))
            persist = request.get("remember") is True
            if _source == "keychain" and not persist:
                raise SettingsError("替换已保存的密钥时请勾选钥匙串，或先断开原连接。")
        elif action == "test" and _credentials:
            creds, persist = _credentials, _source == "keychain"
        else:
            raise SettingsError("请先填写 Alpaca 密钥。")
        try:
            feed = alpaca_feed.validate(creds)
            if feed not in _FEEDS:
                raise SettingsError("未获得可用的美股日线权限。")
        except alpaca_feed.AlpacaError as exc:
            if action == "test":
                _state, _message = "error", _problem(exc)
            raise SettingsError(_problem(exc)) from None
        if persist and (action == "connect" or feed != _feed):
            keystore.write(*creds, feed)
        if action in ("connect", "restore"):
            _source = "keychain" if persist else "session"
        _credentials, _feed = creds, feed
        _state, _message, _retry_at = "verified", "", 0.0
        return status()


def _read_profile():
    with _PROFILE_LOCK:
        _init()
        return _credentials, _feed, _message, time.monotonic() < _retry_at


def _report(creds, feed, problem=None):
    global _feed, _state, _message, _retry_at
    with _PROFILE_LOCK:
        if creds is not _credentials:
            return
        if problem:
            if problem.kind == "empty":
                return
            _state, _message = "error", _problem(problem)
            if problem.kind in ("rate", "auth", "permission", "unavailable"):
                _retry_at = time.monotonic() + (65 if problem.kind == "rate" else 30)
        else:
            _feed, _state, _message, _retry_at = feed, "verified", "", 0.0


def _view(symbol, saved, feed, cached, warning=""):
    rows = saved["rows"]
    note = "。".join(x.strip("。") for x in [saved["note"], warning] if x)
    return symbol, rows, saved["pay"], "Alpaca " + feed.upper(), note, saved["fetched"], cached


def _recent(saved, cutoff):
    if not saved or not saved["rows"] or saved["rows"][-1][0] > cutoff:
        return False
    age = time.time() - datetime.fromisoformat(saved["fetched"]).timestamp()
    return saved["cutoff"] == cutoff and (saved["rows"][-1][0] == cutoff or 0 <= age < 1800)


def history(symbol, last):
    """Return a complete, single-feed history or a reason for using the legacy chain."""
    with _SYNC:
        creds, feed, message, paused = _read_profile()
        if not creds:
            return None, message
        saved = None
        try:
            if feed is None:
                if paused:
                    return None, message
                feed = alpaca_feed.validate(creds)
                _report(creds, feed)
            saved = barstore.get(symbol, feed)
            # Pre-activity caches are still a valid offline fallback. Re-fetch
            # the full series once instead of splicing new fields into old bars.
            legacy = saved and "activity" not in saved["rows"][0][-1]
            if not legacy and _recent(saved, last):
                return _view(symbol, saved, feed, True), ""
            if paused:
                warning = message
            else:
                start = "2016-01-01"
                if saved and not legacy:
                    # Re-read only the tail to capture late distributions or corrections.
                    start = max(
                        start,
                        (date.fromisoformat(saved["rows"][-1][0]) - timedelta(days=14)).isoformat(),
                    )
                rows, pay, note = alpaca_feed.load(symbol, start, last, creds, feed=feed)
                if len(rows) < 2 and not saved:
                    return None, _ERRORS["empty"]
                for row in rows:
                    row[-1].setdefault("activity", [None, None])
                barstore.update(
                    symbol, feed, rows, pay, note, last, replace_from=start if saved else None
                )
                updated = barstore.get(symbol, feed)
                _report(creds, feed)
                return _view(symbol, updated, feed, False), ""
        except alpaca_feed.AlpacaError as exc:
            _report(creds, feed, exc)
            warning = _problem(exc)
        except (OSError, sqlite3.Error, ArithmeticError, ValueError):
            warning = "Alpaca 本地行情更新失败，已保留上次数据。"
        if saved and saved["rows"][-1][0] <= last:
            age = time.time() - datetime.fromisoformat(saved["fetched"]).timestamp()
            if 0 <= age < 7 * 86400:
                return _view(symbol, saved, feed, True, warning + "本次使用本地历史。"), ""
        return None, warning
