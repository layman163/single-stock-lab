"""Linux CLI controls. No service configuration or global host changes."""

import hashlib
import json
import os
import stat
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path


def restrict(limit, nice):
    cpus = sorted(os.sched_getaffinity(0))
    if limit is not None:
        if not 1 <= limit <= len(cpus):
            raise ValueError(f"cpu-limit must be in 1..{len(cpus)} for this affinity")
        os.sched_setaffinity(0, cpus[:limit])
    if not 0 <= nice <= 19:
        raise ValueError("nice must be in 0..19")
    os.nice(max(0, nice - os.nice(0)))


def available():
    with Path("/proc/meminfo").open() as f:
        kb = next(int(s.split()[1]) for s in f if s.startswith("MemAvailable:"))
    amount = kb // 1024
    # A container's headroom may be less than the VM-wide number.
    base = Path("/sys/fs/cgroup")
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::/"):
            current = (base / line[4:]).resolve()
            while current.is_relative_to(base):
                maximum = current / "memory.max"
                if maximum.exists() and (value := maximum.read_text().strip()) != "max":
                    amount = min(
                        amount,
                        (int(value) - int((current / "memory.current").read_text())) // 1048576,
                    )
                current = current.parent
    return max(0, amount)


def configure_bwrap(path, digest):
    if path is None and digest is None:
        return
    import studio

    if not path or not digest or not Path(path).is_absolute():
        raise ValueError("explicit absolute bwrap path and trusted SHA-256 required")
    source = Path(path)
    mode = source.lstat().st_mode
    if not stat.S_ISREG(mode) or mode & 0o6022 or not os.access(source, os.X_OK):
        raise ValueError(
            "bwrap must be executable, regular, non-setid and not group/world writable"
        )
    with source.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError("bwrap digest mismatch")
    studio.BWRAP = source


class Progress:
    def __init__(self, root, args, total):
        self.root = root
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.counts = dict(total=total, completed=0, eligible=0, errors=0, error_records=0)
        self.fields = dict(
            workers=args.workers,
            affinity=sorted(os.sched_getaffinity(0)),
            nice=os.nice(0),
            reserve_mib=args.reserve_mib,
            worker_mib=args.worker_mib,
            state="starting",
            active=[],
        )
        self.thread = threading.Thread(target=self.pulse, daemon=True)
        self.failure = None
        self.stopping = threading.Event()

    def paused(self):
        if os.path.lexists(self.root / "STOP"):
            self.stopping.set()
        return self.stopping.is_set()

    def record(self, summary):
        with self.lock:
            self.counts["completed"] += 1
            self.counts["eligible"] += int(summary["eligible"])
            self.counts["errors"] += summary["errors"]
            self.counts["error_records"] += int(summary["errors"] > 0)

    def update(self, **fields):
        if self.failure:
            raise self.failure
        with self.lock:
            self.fields.update(fields)
            data = dict(
                self.fields,
                **self.counts,
                updated=datetime.now(timezone.utc).isoformat(),
                elapsed_s=round(time.monotonic() - self.start, 2),
                available_mib=available(),
                stop_requested=self.paused(),
            )
            tmp = self.root / "progress.tmp"
            tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf8")
            tmp.replace(self.root / "progress.json")

    def pulse(self):
        while not self.stop.wait(15):
            try:
                self.update()
            except Exception as exc:
                self.failure = exc
                return

    def __enter__(self):
        self.update()
        self.thread.start()
        return self

    def __exit__(self, typ, *_):
        self.stop.set()
        self.thread.join()
        self.update(
            state="failed"
            if typ
            else "paused"
            if self.paused() or self.counts["completed"] < self.counts["total"]
            else "complete",
            active=[],
        )

    def admit(self, jobs):
        free = available()
        ceiling = min(
            self.fields["workers"],
            max(0, (free - self.fields["reserve_mib"]) // self.fields["worker_mib"]),
        )
        state = (
            "draining"
            if self.paused()
            else "memory_wait"
            if len(jobs) >= ceiling and ceiling < self.fields["workers"]
            else "running"
        )
        if state != self.fields["state"]:
            print(state, "available MiB", free, "admission", ceiling, file=sys.stderr, flush=True)
        self.update(state=state, active=list(jobs.values()), admission=ceiling)
        return state == "running" and len(jobs) < ceiling
