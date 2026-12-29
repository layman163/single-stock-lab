"""Export only reviewed, dimensionless aggregate metrics from a verified experiment."""

import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from .archive import load_json, verify_archive
from .artifacts import write_rows
from .research import SCENARIOS
from .rules import RULES

COUNTS = (
    "accounts",
    "profitable",
    "losing",
    "flat",
    "no_fills",
    "ahead",
    "behind",
    "tied",
    "smaller_dd",
    "both",
    "with_open_loss",
)
RATIOS = (
    "median_ret",
    "median_excess",
    "median_dd",
    "median_dd_improvement",
    "worst_ret",
    "worst_dd",
)


def export_statistics(directory, out):
    """Write a local review copy. Do not carry symbols, source labels or run identifiers."""
    root, destination = Path(directory), Path(out)
    if destination.exists():
        raise FileExistsError("choose a fresh directory for the export")
    verify_archive(root)
    summary = load_json(root / "summary.json")
    aliases = {}
    public = []
    for row in summary["statistics"]:
        rule = row["rule"]
        if rule not in RULES:
            rule = aliases.setdefault(rule, f"signal_{len(aliases)+1}")
        if (
            row["sample"] not in ("main", "development", "holdout")
            or row["scenario"] not in SCENARIOS
        ):
            raise ValueError("unsupported labels in experiment statistics")
        item = dict(sample=row["sample"], scenario=row["scenario"], rule=rule)
        for field in ("months", *COUNTS):
            if type(row[field]) is not int or row[field] < 0:
                raise ValueError(f"invalid count in {field}")
            item[field] = row[field]
        for field in RATIOS:
            if type(row[field]) not in (int, float) or not math.isfinite(row[field]):
                raise ValueError(f"invalid ratio in {field}")
            item[field] = row[field]
        public.append(item)
    result = dict(
        schema="stocklab.statistics.v1", synthetic=summary["demo"] is True, statistics=public
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "statistics"
        stage.mkdir()
        write_rows(stage / "statistics.csv", list(public[0]), (item.values() for item in public))
        (stage / "statistics.json").write_text(
            json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        if destination.exists():
            raise FileExistsError("choose a fresh directory for the export")
        stage.rename(destination)
    return dict(schema=result["schema"], rows=len(public), custom_aliases=len(aliases))
