"""Block previously reviewed near duplicates before replay and again at publication."""

import json
from pathlib import Path

DECISIONS = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf8"))


def screen(row):
    repo = row.get("sourceUrl", "").partition("/blob/")[0].casefold()
    for decision in DECISIONS:
        if repo != decision["repository"].casefold() or row.get("path") != decision["path"]:
            continue
        name = decision["sourceClass"]
        # Legacy StocksX adapters prefix the original class with X.
        entry = row.get("entry", "").split("_")[-1]
        if row.get("sourceClass") != name and entry not in (name, "X" + name):
            continue
        status = (
            "reject" if row.get("sourceSha256") == decision["sourceSha256"] else "manual-review"
        )
        return f"{status}: {name} / {decision['comparison']} — {decision['reason']}"
    return None
