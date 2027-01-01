"""Explicit offline exports. Stream unordered pairs without writing a pair matrix to disk."""

import csv
import gzip
from contextlib import ExitStack
from itertools import combinations

NAMES = (
    "all-pairs.csv.gz",
    "duplicate-candidates.csv",
    "duplicate-groups.csv",
    "strategy-nearest-neighbor.csv",
)
FIELDS = ("mean_corr", "min_corr", "amplitude", "jaccard", "metric")
SCALES = (0.05, 0.05, 0.5, 0.10, 0.5, 0.5) * 2


def safe(x):
    if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + x
    return x


class Writer:
    def __init__(self, root, summaries):
        self.root = root
        self.rows = summaries

    def info(self, uid):
        return [safe(uid), safe(self.rows[uid].get("title")), safe(self.rows[uid].get("basis"))]

    def write(self, result, ids, active=None, covered=None, values=None, valid=None, multi=None):
        index = {uid: i for i, uid in enumerate(ids)}
        nearest = {}
        counts = 0
        with ExitStack() as stack:

            def stream(name):
                opener = gzip.open if name.endswith(".gz") else open
                opts = {"compresslevel": 3} if opener == gzip.open else {}
                file = stack.enter_context(
                    opener(
                        self.root / (name + ".tmp"), "wt", encoding="utf-8-sig", newline="", **opts
                    )
                )
                return csv.writer(file).writerow

            pairs, candidates, groups, neighbors = map(stream, NAMES)
            prefix = ["uid", "title", "basis"]
            pair_fields = prefix + ["other_" + k for k in prefix]
            metrics = [*FIELDS, "multi_12", "candidate_v3", "passes_with_multi_12"]
            columns = pair_fields + [
                "same_basis",
                "common_active",
                "comparable",
                "reason",
                *metrics,
            ]
            pairs(columns)
            candidates(columns)
            groups(["group", *prefix])
            neighbors([*pair_fields, "reason", "common_active", "mean_of_five", *metrics])
            for left, right in combinations(sorted(self.rows), 2):
                a, b = self.rows[left], self.rows[right]
                same = bool(a.get("basis") and a["basis"] == b.get("basis"))
                i, j = index.get(left), index.get(right)
                common = (
                    int(active[i, j])
                    if active is not None and i is not None and j is not None
                    else None
                )
                reason = ""
                if not a.get("eligible") or not b.get("eligible"):
                    reason = "未同时取得评分资格"
                elif i is None or j is None:
                    reason = "缺少记账口径"
                elif not same:
                    reason = "记账口径不同"
                elif not (covered[i] and covered[j]):
                    reason = "十股轨迹不完整"
                elif common < 8:
                    reason = "共同有效股票不足八只"
                row = (
                    self.info(left)
                    + self.info(right)
                    + [int(same), common, int(not reason), reason]
                )
                if reason:
                    pairs(row + [None] * len(metrics))
                    continue
                counts += 1
                stats = [float(values[k][i, j]) for k in FIELDS]
                similar = multi(i, j)
                candidate = int(valid[i, j])
                alternate = (
                    None
                    if similar is None
                    else int(
                        all(
                            v >= result["thresholds"][k]
                            for k, v in zip(FIELDS, stats[:-1] + [similar], strict=True)
                        )
                    )
                )
                details = [*stats, similar, candidate, alternate]
                pairs(row + details)
                if candidate:
                    candidates(row + details)
                score = sum(stats) / len(stats)
                for first, second in ((left, right), (right, left)):
                    if first not in nearest or score > nearest[first][0]:
                        nearest[first] = (score, second, common, details)
            if counts != result["comparable"]:
                raise ValueError("配对统计不一致")
            for uid in sorted(self.rows):
                if uid not in nearest:
                    neighbors(
                        self.info(uid)
                        + [None] * 3
                        + ["无足够同口径可比证据"]
                        + [None] * (len(metrics) + 2)
                    )
                else:
                    score, other, common, details = nearest[uid]
                    neighbors(self.info(uid) + self.info(other) + ["", common, score] + details)
            for number, group in enumerate(result["groups"], 1):
                for uid in group:
                    groups([number, *self.info(uid)])
        for name in NAMES:
            (self.root / (name + ".tmp")).replace(self.root / name)
