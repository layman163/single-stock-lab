"""V2 pins a single authenticated pull broker. No URL or executor comes from JSON."""

import remote_studio
import studio

TARGET = "Devsky warm-120"
_binding = None


def configure(broker, *, allow_private=False):
    """Startup only. The host must reuse its existing worker-authenticated broker."""
    global _binding
    if broker is None:
        _binding = None
        return
    if not isinstance(broker, remote_studio.Broker) or broker is not studio._remote:
        raise ValueError("Expected the configured Studio broker")
    _binding = (broker, allow_private is True)


def ready(private=False):
    return bool(
        _binding
        and _binding[0] is studio._remote
        and (not private or _binding[1])
        and _binding[0].authenticated_available()
    )


def capabilities():
    return {
        "target": TARGET if _binding else None,
        "online": ready(),
        "privateEnabled": bool(_binding and _binding[1]),
    }


def consent(req, action):
    if not ready(True) or req.get("remoteConsent") != {"target": TARGET, "action": action}:
        raise ValueError("私有策略远端执行未启用、未授权或执行器离线。")


def execute_for(target, row=None, *, private=False):
    """Capture the destination once for full runs, pressure cases and prefix checks."""
    if target == "local":
        if studio._remote is not None or not studio.local_available():
            raise studio.WorkerUnavailable("本地隔离器不可用。")
        return studio.local_sandbox
    if target != TARGET or not ready(private):
        raise studio.WorkerUnavailable("远端隔离器未连接或未通过认证。")
    if not private and (row is None or row["origin"] != "oss" or not row["uid"].startswith("oss:")):
        raise ValueError("仅允许目录原版。")
    broker = _binding[0]

    def submit(payload):
        if not ready(private) or broker is not _binding[0]:
            raise studio.WorkerUnavailable("执行器已变更或断开。")
        if row is None:
            if not private or payload.get("action") != "inspect":
                raise ValueError("仅允许已授权的依赖检查。")
        elif (
            payload.get("action") != "run"
            or payload.get("code") != row["code"]
            or payload.get("entry") != row["entry"]
            or payload.get("modules") != row["modules"]
            or payload.get("params") != row["params"]
        ):
            raise ValueError("任务与已冻结策略不一致。")
        try:
            return broker.submit(payload)
        except remote_studio.WorkerRejected as exc:
            raise studio.StudioError(str(exc)) from None
        except remote_studio.BrokerError as exc:
            raise studio.WorkerUnavailable("远端隔离器不可用，请稍后恢复。") from exc

    return submit
