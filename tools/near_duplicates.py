"""Block previously reviewed near duplicates before replay and again at publication."""

import json
from pathlib import Path

DECISIONS = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf8"))


def screen(row):
    repo = row.get("sourceUrl", "").partition("/blob/")[0].casefold()
    for decision in DECISIONS:
        if repo != decision["repository"].casefold() or row.get("path") != decision["path"]:
            continue
        field = "sourceFunction" if "sourceFunction" in decision else "sourceClass"
        name = decision[field]
        # Legacy StocksX adapters prefix the original class with X.
        entry = row.get("entry", "")
        legacy = field == "sourceClass" and entry.split("_")[-1] in (name, "X" + name)
        if (
            not legacy
            and row.get(field) != name
            and entry != name
            and entry not in decision.get("entries", ())
        ):
            continue
        status = (
            "reject" if row.get("sourceSha256") == decision["sourceSha256"] else "manual-review"
        )
        return f"{status}: {name} / {decision['comparison']} — {decision['reason']}"
    return None
