"""Offline Linux/CPython 3.12 reference runner, separate from the app and broker."""

import inspect
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from import_daily_systems import BASE, MR, QR, SYSTEM, digest, files, paths, signal
from verify_causal_ports import market, studio


def reference():
    confine()  # noqa: F821 - injected from the Studio worker before loading any input
    import ast
    import io
    import types

    import numpy as np
    import pandas as pd
    import vector_ta  # noqa: F401 - require the pinned backend, no silent fallback

    request = json.load(sys.stdin)
    ns = {
        "np": np,
        "pd": pd,
        "BtIndicator": type("Feed", (), {"__len__": lambda self: len(self.index)}),
        "__name__": "reference",
    }

    def load(source):
        tree = ast.parse(source)
        keep = []
        for node in tree.body:
            if (
                isinstance(node, ast.FunctionDef)
                or isinstance(node, ast.ClassDef)
                and node.name == "TradingSystemBase"
            ):
                keep.append(node)
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                name = node.targets[0] if isinstance(node, ast.Assign) else node.target
                if getattr(name, "id", "") in (
                    "SYSTEMS",
                    "MA9",
                    "LIB_ORDER",
                    "LIB_TABLE",
                    "_LIB_MODULE",
                    "N",
                ):
                    keep.append(node)
        tree.body = keep
        exec("from __future__ import annotations\n" + ast.unparse(tree), ns)  # noqa: S102 - isolated audit worker only

    for source in request["lib"]:
        load(source)
    rules = {}
    for cat, recipes in ns["SYSTEMS"].items():
        for name, spec in recipes.items():
            rules[name] = ns["build"](cat, name, spec)
    for key, source in request["quant"].items():
        load(source)
        rules[key] = ns["signal"]
    adapters = {}
    for key, body in request["adapters"].items():
        scope = {}
        exec(body, scope)  # noqa: S102 - isolated audit worker only
        adapters[key] = scope["DailySignal"]
    out = {}
    for mode, csv in request["markets"].items():
        b = pd.read_csv(io.StringIO(csv), index_col="Date", parse_dates=True)
        b.columns = b.columns.str.lower()
        out[mode] = {}
        for size in (768, 257, 513):
            frame = b.iloc[:size]
            d = types.SimpleNamespace(
                **{
                    col: pd.DataFrame({sym: frame[col] for sym in ns["MA9"] + ["QQQ"]})
                    for col in ("high", "low", "close")
                }
            )
            for name, rule in rules.items():
                if name.isdigit():
                    a = rule(d).iloc[:, 0]
                else:
                    inst = rule()
                    inst.index = frame.index
                    inst.pandas_object = frame
                    r = inst.next()
                    a = r.long_signal - r.short_signal
                values = a.tolist()
                if size == 768:
                    out[mode][name] = values
                    if name in adapters:
                        port = adapters[name]()
                        actual = [
                            port.step(
                                row.Index.date(), row.open, row.high, row.low, row.close, row.volume
                            )
                            for row in frame.itertuples()
                        ]
                        bad = np.flatnonzero(~np.isclose(actual, values, rtol=0, atol=1e-12))
                        if bad.size:
                            first = int(bad[0])
                            raise ValueError((mode, name, first, values[first], actual[first]))
                elif values != out[mode][name][:size]:
                    raise ValueError((name, mode, size))
    print(json.dumps(out, allow_nan=False))


def main(qroot, mroot, wheel, output):
    q = files(qroot, "Essa-Shakeel")
    m = files(mroot, "MiniBtMaster")
    table = paths(qroot)
    data = {
        "adapters": {k: signal(k, v[2]) for k, v in {**QR, **MR}.items()},
        "lib": [r.decode() for r in (q("strategies/lib.py"), m(BASE), m(SYSTEM))],
        "quant": {i: q(table[i]).decode() for i in QR},
        "markets": {k: market(k, 768)["prices"] for k in ("trend", "cycle", "shock")},
    }
    raw = wheel.read_bytes()
    if digest(raw) != "921947f1755cb1cac754729ca093452b92a1a04fa29bddbd457d7043db44ee7e":
        raise ValueError("wrong vector-ta wheel")
    results = isolated(reference, data, raw)
    for name in results["trend"]:
        print(name, *[sum(bool(x) for x in stream[name]) for stream in results.values()])
    output.write_text(tapes(results))


def isolated(worker_function, data, raw=None, *, with_pydantic=False):
    """Offline audit only. Apply the Studio sandbox before processing upstream input."""
    import io

    with (
        tempfile.TemporaryDirectory() as tmp,
        tempfile.TemporaryFile() as out,
        tempfile.TemporaryFile() as err,
    ):
        worker = Path(tmp) / "worker.py"
        policy = (studio.HERE / "studio_worker.py").read_text().split("ALLOWED =")[0]
        worker.write_text(policy + inspect.getsource(worker_function) + "\nreference()\n")
        cmd = [
            str(studio.BWRAP),
            "--unshare-user",
            "--unshare-all",
            "--disable-userns",
            "--new-session",
            "--die-with-parent",
            "--clearenv",
            "--cap-drop",
            "ALL",
            "--setenv",
            "LANG",
            "C.UTF-8",
            "--setenv",
            "OPENBLAS_NUM_THREADS",
            "1",
            "--setenv",
            "OMP_NUM_THREADS",
            "1",
            "--setenv",
            "MKL_NUM_THREADS",
            "1",
            "--setenv",
            "NUMEXPR_NUM_THREADS",
            "1",
        ]

        def mount(src, dest):
            cmd.extend(["--ro-bind", str(src), dest])

        for lib in ("lib", "lib64"):
            mount("/usr/" + lib, "/usr/" + lib)
            cmd.extend(["--symlink", "usr/" + lib, "/" + lib])
        mount(Path(sys.executable).resolve(), "/py/bin/python3")
        mount(Path(sys.base_prefix) / "lib", "/py/lib")
        mount(worker, "/worker.py")
        # QuantSim parameter validation in the offline oracle only.
        packages = studio.PACKAGES
        if with_pydantic:
            packages += (
                "pydantic",
                "pydantic_core",
                "typing_extensions.py",
                "typing_inspection",
                "annotated_types",
            )
        for name in packages:
            if (studio.LIBS / name).exists():
                mount(studio.LIBS / name, "/deps/" + name)
        if raw is not None:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                for name in ("__init__.py", "vector_ta.cpython-312-x86_64-linux-gnu.so"):
                    path = Path(tmp) / name
                    path.write_bytes(archive.read("vector_ta/" + name))
                    mount(path, "/deps/vector_ta/" + name)
        cmd.extend(["--remount-ro", "/", "/py/bin/python3", "-I", "-B", "-S", "/worker.py"])
        proc = subprocess.run(
            cmd,
            check=False,
            env={},
            cwd="/",
            input=json.dumps(data).encode(),
            stdout=out,
            stderr=err,
            timeout=30,
        )
        if proc.returncode:
            err.seek(0)
            raise RuntimeError(err.read(2048))
        err.seek(0)
        messages = err.read(4000)
        if messages:
            raise ValueError(messages)
        out.seek(0)
        results = json.load(out)
        return results


def tapes(results):
    # Only Carver has continuous weights. Quant 80 signs represent +/-1/9.
    return (
        json.dumps(
            {
                m: {
                    k: a
                    if k == "86"
                    else "".join("+" if x > 0 else "-" if x < 0 else "." for x in a)
                    for k, a in d.items()
                    if k in MR or k in map(str, QR)
                }
                for m, d in results.items()
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
