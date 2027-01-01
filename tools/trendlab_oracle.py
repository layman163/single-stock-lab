"""Pinned, offline-only TrendLab Rust reference. No Cargo scripts or network."""

import ctypes
import inspect
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from import_daily_bt import read
from import_user_rules import digest
from verify_causal_ports import studio

REV = "3d94953885d97c1f568dffda38e32fe8aecac078"
BASE = "crates/trendlab-core/src/"
HASHES = {
    "LICENSE": "b8ba265b508bf3abee7b0c0d6178ab9fee57a52ec42aff325c19d88d7453228a",
    BASE + "indicators.rs": "c45f41984a755ae050e44ba13facb42a14f8848a0abd5190fa9d7073715f4a72",
    BASE + "strategy.rs": "721eb82edef5d8ac20253e304e4b7691927e8624b9713047807df07b7672b722",
    BASE + "backtest.rs": "3260e21fc9a9fd22c59e9c3454856bcf9683afacd1848d1bbe44ac9a6304e148",
    BASE + "bar.rs": "817c869dd0124e69195a29122c2812488c29b46c04b18796d08a85862b4a2d48",
}


def sources(root):
    blobs = {path: read(root, REV, path) for path in HASHES}
    if {p: digest(b) for p, b in blobs.items()} != HASHES:
        raise ValueError("Unreviewed Rust input")
    return {Path(p).name: b.decode() for p, b in blobs.items()}


def render(root):
    texts = sources(root)

    def part(name, a, b):
        return "\n".join(texts[name + ".rs"].splitlines()[a - 1 : b]) + "\n"

    # All selected functions are date-independent. Only an ordinal is carried for fill matching.
    bar = part("bar", 6, 32).replace("DateTime<Utc>", "usize")
    ind = part("indicators", 5, 5) + part("indicators", 7, 1052) + part("indicators", 1222, 2321)
    strat = (
        (part("strategy", 3, 2640) + part("strategy", 3088, 4604))
        .replace("opening_range, ", "")
        .replace(", OpeningPeriod", "")
    )
    back = (
        part("backtest", 9, 10)
        + part("backtest", 12, 12)
        + part("backtest", 15, 444)
        + part("backtest", 843, 871)
    )
    back = back.replace("chrono::DateTime<chrono::Utc>", "usize")
    code = "mod error {#[derive(Debug)] pub enum TrendLabError {Config(String),Strategy(String)} pub type Result<T>=std::result::Result<T,TrendLabError>;}\n"
    for mod, body in [("bar", bar), ("indicators", ind), ("strategy", strat), ("backtest", back)]:
        body = body.replace(", Serialize, Deserialize", "").replace(
            ", serde::Serialize, serde::Deserialize", ""
        )
        code += (
            "mod "
            + mod
            + " {\n"
            + "\n".join(l for l in body.splitlines() if not l.strip().startswith("#[serde("))
            + "\n}\n"
        )
    return code + HARNESS


HARNESS = (
    """
use strategy::*;
use backtest::*;
use bar::Bar;
use std::sync::Mutex;
struct Trace(Box<dyn Strategy>,Mutex<Vec<i32>>);
impl Strategy for Trace{
 fn id(&self)->&str{self.0.id()}
 fn warmup_period(&self)->usize{self.0.warmup_period()}
 fn reset(&mut self){self.0.reset();}
 fn signal(&self,b:&[Bar],p:Position)->Signal{
   let sig=self.0.signal(b,p);
   self.1.lock().unwrap()[b.len()-1]=match sig{
     Signal::EnterLong=>1,Signal::ExitLong=>-1,Signal::Hold=>0,_=>panic!()
   };
   sig
 }
}
#[no_mangle]
pub extern "C" fn replay(ptr:*const f64,n:usize,cash:f64,fee:f64,slip:f64){
 let a=unsafe{std::slice::from_raw_parts(ptr,n*5)};
 let bars:Vec<_>=a.chunks_exact(5).enumerate().map(|(ts,x)|Bar{ts,open:x[0],high:x[1],low:x[2],close:x[3],volume:x[4],symbol:String::new(),timeframe:"1d".into()}).collect();
 macro_rules! run {($name:ident,$s:expr)=>{{
 let mut t=Trace(Box::new($s),Mutex::new(vec![0;n]));
 let cfg=BacktestConfig{initial_cash:cash,cost_model:CostModel{fees_bps_per_side:fee,slippage_bps:slip},..Default::default()};
 assert!(!cfg.pyramid_config.enabled && cfg.qty==1.0);
 let r=run_backtest(&bars,&mut t,cfg).unwrap();
 let sig=t.1.lock().unwrap();
 let mut fills=r.fills.iter().peekable();
 println!("{}",stringify!($name));
 for x in r.equity{
 let mut f=(0.0,0.0,0.0);
 if fills.peek().map(|s|s.ts)==Some(x.ts){
 let y=fills.next().unwrap();
 f=(if y.side==Side::Buy{y.qty}else{-y.qty},y.price,y.fees);
 }
 println!("{} {} {} {} {} {} {}",sig[x.ts],x.cash,x.position_qty,x.equity,f.0,f.1,f.2);
 }
 assert!(fills.next().is_none());
 }}}
"""
    + "".join(
        f"run!({n},{n}Strategy::standard());\n"
        for n in [
            "KeltnerBreakout",
            "STARCBreakout",
            "Supertrend",
            "DmiAdx",
            "AroonCross",
            "BollingerSqueeze",
            "DarvasBox",
            "LarryWilliams",
            "HeikinAshiRegime",
            "ParabolicSAR",
            "RSI",
            "MACD",
            "Stochastic",
            "WilliamsR",
            "CCI",
            "ROC",
            "RSIBollinger",
            "MACDAdx",
            "OscillatorConfluence",
            "Ichimoku",
        ]
    )
    + """
run!(FiftyTwoWeekHigh,FiftyTwoWeekHighStrategy::annual());
run!(Cooldown,SupertrendCooldownStrategy::new(10,3.0,5));
}
"""
)


def box():
    return [
        str(studio.BWRAP),
        "--unshare-user",
        "--unshare-all",
        "--disable-userns",
        "--new-session",
        "--die-with-parent",
        "--clearenv",
        "--cap-drop",
        "ALL",
        "--ro-bind",
        "/usr/lib",
        "/usr/lib",
        "--symlink",
        "usr/lib",
        "/lib",
        "--ro-bind",
        "/usr/lib64",
        "/usr/lib64",
        "--symlink",
        "usr/lib64",
        "/lib64",
    ]


def build(root, prefix, target):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "ref.rs"
        src.write_text(render(root))
        cmd = box() + [
            "--ro-bind",
            str(prefix),
            "/rust",
            "--ro-bind",
            "/usr/bin",
            "/usr/bin",
            "--ro-bind",
            "/usr/libexec/gcc",
            "/usr/libexec/gcc",
            "--ro-bind",
            str(src),
            "/ref.rs",
            "--tmpfs",
            "/tmp",
            "--dir",
            "/out",
            "--bind",
            str(target),
            "/out",
            "--setenv",
            "LD_LIBRARY_PATH",
            "/rust/lib/x86_64-linux-gnu",
            "--setenv",
            "PATH",
            "/usr/bin",
            "--remount-ro",
            "/",
            "/rust/bin/rustc",
            "--edition=2021",
            "--crate-type=cdylib",
            "-Awarnings",
            "-Clinker=gcc",
            "-Copt-level=2",
            "-Cpanic=abort",
            "/ref.rs",
            "-o",
            "/out/ref.so",
        ]
        subprocess.run(
            ["prlimit", "--cpu=30", "--as=3221225472", "--fsize=33554432", "--", *cmd],
            check=True,
            timeout=50,
            env={},
        )


def reference():
    confine()  # noqa: F821
    rows, cash, fee, slip = json.load(sys.stdin)
    data = (ctypes.c_double * (5 * len(rows)))(*(x for r in rows for x in r))
    lib = ctypes.CDLL("/ref.so")
    lib.replay.argtypes = [
        ctypes.POINTER(ctypes.c_double),
        ctypes.c_size_t,
        *([ctypes.c_double] * 3),
    ]
    lib.replay.restype = None
    lib.replay(data, len(rows), cash, fee, slip)


def run(target, rows, cash=100000, fee=5, slip=0):
    with tempfile.TemporaryDirectory() as tmp:
        worker = Path(tmp) / "worker.py"
        worker.write_text(
            (studio.HERE / "studio_worker.py").read_text().split("ALLOWED =")[0]
            + inspect.getsource(reference)
            + "\nreference()\n"
        )
        cmd = box() + [
            "--ro-bind",
            str(Path(sys.executable).resolve()),
            "/py/bin/python3",
            "--ro-bind",
            str(Path(sys.base_prefix) / "lib"),
            "/py/lib",
            "--ro-bind",
            str(worker),
            "/worker.py",
            "--ro-bind",
            str(target / "ref.so"),
            "/ref.so",
            "--remount-ro",
            "/",
            "/py/bin/python3",
            "-I",
            "-S",
            "-B",
            "/worker.py",
        ]
        with tempfile.TemporaryFile() as out:
            subprocess.run(
                cmd,
                input=json.dumps([[r[1:] for r in rows], cash, fee, slip]).encode(),
                stdout=out,
                check=True,
                timeout=35,
                env={},
                cwd="/",
            )
            out.seek(0)
            lines = iter(out.read().decode().splitlines())
            return {name: [list(map(float, next(lines).split())) for _ in rows] for name in lines}
