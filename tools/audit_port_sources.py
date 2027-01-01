"""Regenerate reviewed published candidates from pinned Git objects and compare them."""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

import import_ampyfin
import import_bt_batch20 as batch20
import import_bt_cohort as cohort
import import_bt_selection as selection
import import_daily25 as daily25
import import_daily26 as daily26
import import_daily27 as daily27
import import_daily28 as daily28
import import_daily29 as daily29
import import_daily30 as daily30
import import_daily31 as daily31
import import_daily66 as daily66
import import_daily35 as daily35
import import_daily36 as daily36
import import_daily37 as daily37
import import_daily38 as daily38
import import_daily39 as daily39
import import_daily42 as daily42
import import_daily43 as daily43
import import_daily44 as daily44
import import_daily45 as daily45
import import_daily47 as daily47
import import_daily48 as daily48
import import_daily49 as daily49
import import_daily50 as daily50
import import_daily52 as daily52
import import_daily54 as daily54
import import_daily55 as daily55
import import_daily56 as daily56
import import_daily57 as daily57
import import_daily58 as daily58
import import_daily59 as daily59
import import_daily60 as daily60
import import_daily61 as daily61
import import_daily62 as daily62
import import_daily63 as daily63
import import_daily65 as daily65
import import_daily67 as daily67
import import_daily_bt as daily_bt
import import_daily_systems as daily
import import_fmz_signals
import import_gekko_signals
import import_pandas21 as pandas21
import import_pine_archive
import import_pine_signals
import import_quantstrat_signals
import import_research_signals as research
import import_scale_signals as scale
import import_stockforge as forge
import import_ta4j_signals
import import_user_rules as users
import import_vnpy_signals

sys.path.insert(0, str(Path(__file__).resolve().parent / "web"))
import oss_catalog


def audit(root, importer, published):
    candidates = {r["id"]: r for r in importer.collect(root)["entries"]}
    count = 0
    for row in published:
        if not row["sourceUrl"].startswith(importer.REPO + "/blob/"):
            continue
        expected = candidates[row["id"]]
        if row.get("rejected"):
            expected["note"] += f" 合成回测中出现 {row['rejected']} 次拒单或保证金不足。"
        for key in (
            "entry",
            "title",
            "note",
            "code",
            "path",
            "sourceUrl",
            "sourceSha256",
            "license",
            "fingerprint",
            "framework",
        ):
            if expected[key] != row[key]:
                raise ValueError(f"{row['entry']} differs from generated {key}")
        for key in ("author", "sourceFiles"):
            if key in expected and expected[key] != row.get(key):
                raise ValueError("Source metadata differs")
        raw = subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", importer.COMMIT + ":" + row["path"]]
        )
        if hashlib.sha256(raw).hexdigest() != row["sourceSha256"]:
            raise ValueError("Source digest mismatch")
        count += 1
    print(importer.REPO, importer.COMMIT, count)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quantlab", type=Path)
    parser.add_argument("techrules", type=Path)
    parser.add_argument("trendlab", type=Path)
    parser.add_argument("crazyalgo", type=Path)
    parser.add_argument("wcclassic", type=Path)
    parser.add_argument("btweb", type=Path)
    parser.add_argument("tradebot", type=Path)
    parser.add_argument("nexus", type=Path)
    parser.add_argument("academy", type=Path)
    parser.add_argument("him", type=Path)
    parser.add_argument("dolinska", type=Path)
    parser.add_argument("emmadi", type=Path)
    parser.add_argument("raven", type=Path)
    parser.add_argument("liu", type=Path)
    parser.add_argument("tradelab", type=Path)
    parser.add_argument("quantvol", type=Path)
    parser.add_argument("niftycash", type=Path)
    parser.add_argument("qrdaily", type=Path)
    parser.add_argument("stockdaily", type=Path)
    parser.add_argument("swingoffline", type=Path)
    parser.add_argument("duckling", type=Path)
    parser.add_argument("ludoon", type=Path)
    parser.add_argument("pine", type=Path)
    parser.add_argument("vnpy", type=Path)
    parser.add_argument("ta4j", type=Path)
    parser.add_argument("fmz", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("gekko", type=Path)
    parser.add_argument("quantstrat", type=Path)
    parser.add_argument("ai", type=Path)
    parser.add_argument("pts", type=Path)
    for owner in (*scale.PROJECTS, *users.PROJECTS, *daily.PROJECTS, *daily_bt.PROJECTS, *cohort.PROJECTS, *selection.PROJECTS, *batch20.PROJECTS, *pandas21.PROJECTS, *forge.PROJECTS, *daily25.PROJECTS, *daily26.PROJECTS, *daily27.PROJECTS, *daily28.PROJECTS, *daily29.PROJECTS, *daily30.PROJECTS, *daily31.PROJECTS, *daily66.PROJECTS, *daily35.PROJECTS, daily36.OWNER, *daily37.PROJECTS, *daily38.PROJECTS, daily39.X, daily42.Q, daily43.OWNER, daily44.OWNER, daily45.OWNER):
        parser.add_argument(owner, type=Path)
    parser.add_argument("ampyfin", type=Path)
    parser.add_argument("viprasol", type=Path)
    a = parser.parse_args()
    rows = [r for r in oss_catalog.load()["entries"] if "sourceSha256" in r]
    total = sum(
        audit(root, importer, rows)
        for root, importer in (
            *((getattr(a, owner), daily_bt.importer(owner)) for owner in daily_bt.PROJECTS),
            *((getattr(a, owner), cohort.importer(owner)) for owner in cohort.PROJECTS),
            *((getattr(a, owner), selection.importer(owner)) for owner in selection.PROJECTS),
            *((getattr(a, owner), batch20.importer(owner)) for owner in batch20.PROJECTS),
            *((getattr(a, owner), pandas21.importer(owner)) for owner in pandas21.PROJECTS),
            *((getattr(a, owner), forge.importer(owner)) for owner in forge.PROJECTS),
            *((getattr(a, owner), daily25.importer(owner)) for owner in daily25.PROJECTS),
            *((getattr(a, owner), daily26.importer(owner)) for owner in daily26.PROJECTS),
            *((getattr(a, owner), daily27.importer(owner)) for owner in daily27.PROJECTS),
            *((getattr(a, owner), daily28.importer(owner)) for owner in daily28.PROJECTS),
            *((getattr(a, owner), daily29.importer(owner)) for owner in daily29.PROJECTS),
            *((getattr(a, owner), daily30.importer(owner)) for owner in daily30.PROJECTS),
            *((getattr(a, owner), daily31.importer(owner)) for owner in daily31.PROJECTS),
            *((getattr(a, owner), daily66.importer(owner)) for owner in daily66.PROJECTS),
            *((getattr(a, owner), daily67.importer(owner)) for owner in daily35.PROJECTS if owner not in daily36.PROJECTS),
            *((getattr(a, owner), daily36.importer(owner)) for owner in daily36.PROJECTS),
            *((getattr(a, owner), daily37.importer(owner)) for owner in daily37.PROJECTS),
            *((getattr(a, owner), daily38.importer(owner)) for owner in daily38.PROJECTS if owner != daily38.R),
            *((getattr(a, owner), daily39.importer(owner)) for owner in daily39.PROJECTS if owner != daily39.X),
            *((getattr(a, owner), (daily65 if owner == daily65.X else daily42).importer(owner)) for owner in daily42.PROJECTS),
            *((getattr(a, owner), daily67.importer(owner)) for owner in daily43.PROJECTS),
            *((getattr(a, owner), daily63.importer(owner)) for owner in daily44.PROJECTS),
            (getattr(a, daily47.OWNER), daily47.importer(daily47.OWNER)),
            (a.quantlab,daily47.importer(daily47.A)),
            (a.techrules, daily48.importer(daily48.A)),
            (a.trendlab, daily49.importer()),
            (a.crazyalgo, daily50.importer(daily50.A)),
            (a.wcclassic, daily52.importer(daily52.A)),
            (a.btweb, daily52.importer(daily52.B)),
            (a.tradebot, daily55.importer(daily55.A)),
            (a.nexus, daily55.importer(daily55.B)),
            (a.academy, daily55.importer(daily55.C)),
            (a.him, daily55.importer(daily55.D)),
            (a.dolinska, daily56.importer(daily56.A)),
            (a.emmadi, daily56.importer(daily56.B)),
            (a.raven, daily56.importer(daily56.C)),
            (a.liu, daily56.importer(daily56.D)),
            (a.tradelab, daily57.importer(daily57.A)),
            (a.quantvol, daily58.importer(daily58.A)),
            (a.niftycash, daily58.importer(daily58.B)),
            (a.qrdaily, daily59.importer(daily59.A)),
            (a.stockdaily, daily60.importer(daily60.A)),
            (a.swingoffline, daily61.importer(daily61.A)),
            (a.duckling, daily54.importer(daily54.A)),
            (a.ludoon, daily63.importer(daily47.Q)),
            (a.pine, import_pine_signals),
            (a.ampyfin, import_ampyfin),
            (a.viprasol, daily67.importer(daily67.V)),
            (a.vnpy, import_vnpy_signals),
            (a.ta4j, import_ta4j_signals),
            (a.fmz, import_fmz_signals),
            (a.archive, import_pine_archive),
            (a.gekko, import_gekko_signals),
            (a.quantstrat, import_quantstrat_signals),
            (a.ai, research.importer(research.AI)),
            (a.pts, research.importer(research.PTS)),
            *((getattr(a, owner), scale.importer(owner)) for owner in scale.PROJECTS),
            *((getattr(a, owner), users.importer(owner)) for owner in users.PROJECTS),
            *((getattr(a, owner), daily.importer(owner)) for owner in daily.PROJECTS),
        )
    )
    if total != len(rows) or total == 0:
        raise SystemExit("Unmapped published source")
