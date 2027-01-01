"""Offline only. A board contains one validated immutable selection and one accounting version."""

import math

THRESHOLDS = {
    "mean_corr": 0.98,
    "min_corr": 0.90,
    "amplitude": 0.95,
    "jaccard": 0.90,
    "metric": 0.90,
}


def complete_links(ids, edges):
    """Stable greedy clique cover. A-B and B-C never imply A-C."""
    groups = []
    for uid in sorted(ids):
        for group in groups:
            if all((other, uid) in edges for other in group):
                group.append(uid)
                break
        else:
            groups.append([uid])
    return [group for group in groups if len(group) > 1]


def selection_risk(blocks):
    """Descriptive CSCV-style rank reversal. Not a formal p-value or independent folds."""
    from itertools import combinations

    import numpy as np

    result = {
        "records": len(blocks),
        "splits": 0,
        "value": None,
        "definition": "8个相邻区块，四块选平均收益最高者，其余四块低于中位数的比例。重叠组合非独立，非显著性概率。",
    }
    if len(blocks) < 20 or blocks.shape[1] != 8:
        return dict(result, reason="至少20条同口径有效策略和1008个共同收益区间")
    losses = []
    for train in combinations(range(8), 4):
        scores = blocks[:, train].mean(axis=1)
        test = blocks[:, sorted(set(range(8)) - set(train))].mean(axis=1)
        if np.ptp(scores) < 1e-12 or np.ptp(test) < 1e-12:
            continue
        top = np.isclose(scores, scores.max(), rtol=0, atol=1e-12)
        losses.append(float((test[top] < np.median(test)).mean()))
    result["splits"] = len(losses)
    if len(losses) != 70:
        return dict(result, reason="分块表现退化")
    return dict(result, value=sum(losses) / 70)


def compare(symbols, summaries, read, dates, *, writer=None):
    """Bound RAM to one symbol plus pair accumulators. read(uid,symbol) never replays."""
    import numpy as np

    if len(set(symbols)) != 10 or len(symbols) != 10:
        raise ValueError("行为比较需要同一冻结板的十只不同股票")
    ids = sorted(k for k, s in summaries.items() if s.get("eligible") and s.get("basis"))
    n = len(ids)
    result = {
        "records": len(summaries),
        "possible": math.comb(len(summaries), 2),
        "eligible": n,
        "comparable": 0,
        "candidates": [],
        "groups": [],
        "thresholds": THRESHOLDS,
    }
    if n < 2:
        if writer:
            writer.write(result, ids)
        return result
    if writer:
        from pair_export import SCALES

        extra_dist = np.zeros((n, n))
        complete = np.ones(n, dtype=bool)
    basis = np.array([summaries[k]["basis"] for k in ids])
    valid = np.triu(basis[:, None] == basis[None, :], 1)
    active = np.zeros((n, n), dtype=np.uint8)
    sums = np.zeros((n, n))
    minimum = np.ones((n, n))
    amp = np.zeros_like(sums)
    jac = np.zeros_like(sums)
    metrics = np.zeros_like(sums)
    common_dates = sorted(set.intersection(*(set(dates[s]) for s in symbols)))
    blocks = np.zeros((n, 8 if len(common_dates) >= 1009 else 0))
    covered = np.ones(n, dtype=bool)
    live_count = np.zeros(n)
    for symbol in symbols:
        labels = dates[symbol]
        if len(labels) < 60 or sorted(set(labels)) != labels:
            raise ValueError("日期不完整")
        if blocks.shape[1]:
            idx = {d: i for i, d in enumerate(labels)}
            boundaries = [idx[common_dates[(len(common_dates) - 1) * j // 8]] for j in range(9)]
        returns = np.zeros((n, len(labels) - 1))
        flags = np.zeros((n, 2 * len(labels)), dtype=np.float32)
        stats = np.zeros((n, 4))
        if writer:
            extra = np.zeros((n, len(SCALES)))
        for i, uid in enumerate(ids):
            item = read(uid, symbol)
            if not item:
                covered[i] = False
                valid[i, :] = valid[:, i] = False
                continue
            eq = np.asarray(item["equity"], dtype=float)
            if (
                item["dates"] != labels
                or eq.shape != (len(labels),)
                or not np.isfinite(eq).all()
                or min(eq) <= 0
            ):
                raise ValueError("轨迹日期或权益不一致")
            if blocks.shape[1]:
                levels = eq[boundaries]
                blocks[i] += np.diff(levels) / levels[:-1] / 10
            returns[i] = np.diff(eq) / eq[:-1]
            for day, q in item["fills"]:
                if not 0 <= day < len(labels) or not q or not math.isfinite(q):
                    raise ValueError("成交无效")
                flags[i, day * 2 + int(q > 0)] = 1
            stats[i] = item["metrics"]
            if writer:
                vector = item.get("multi") or []
                if len(vector) != len(SCALES) or not all(
                    type(x) in (int, float) and math.isfinite(x) for x in vector
                ):
                    complete[i] = False
                else:
                    extra[i] = vector
        if writer:
            for x, scale in zip(extra.T, SCALES, strict=True):
                extra_dist += abs(x[:, None] - x) / scale
        if not np.isfinite(stats).all():
            raise ValueError("指标缺失")
        returns -= returns.mean(axis=1, keepdims=True)
        norm = np.linalg.norm(returns, axis=1)
        trades = flags.sum(axis=1)
        live = (trades > 0) & (norm > 1e-12)
        live_count += live
        both = live[:, None] & live[None, :]
        # Cash/cash contributes no evidence. A one-sided or degenerate trading path cannot pass.
        active += both
        normalized = returns / np.where(live, norm, 1)[:, None]
        corr = np.clip(normalized @ normalized.T, -1, 1)
        sums += np.where(both, corr, 0)
        minimum = np.minimum(
            minimum, np.where(both, corr, np.where((trades[:, None] + trades) > 0, 0, 1))
        )
        amp += np.where(
            both, np.minimum.outer(norm, norm) / np.maximum(np.maximum.outer(norm, norm), 1e-12), 0
        )
        common = flags @ flags.T
        jac += np.where(both, common / np.maximum(trades[:, None] + trades - common, 1), 0)
        for x in stats.T:
            dist = abs(x[:, None] - x) / np.maximum(abs(x[:, None]) + abs(x), 1e-12)
            metrics += np.where(both, 1 - dist, 0) / 4
    result["common_sessions"] = len(common_dates)
    result["selection_risk"] = {
        str(key): selection_risk(blocks[covered & (basis == key) & (live_count >= 8)])
        for key in set(basis)
    }
    valid &= active >= 8
    result["comparable"] = int(valid.sum())
    denominator = np.maximum(active, 1)
    values = {
        "mean_corr": sums / denominator,
        "min_corr": minimum,
        "amplitude": amp / denominator,
        "jaccard": jac / denominator,
        "metric": metrics / denominator,
    }
    for key, matrix in values.items():
        valid &= matrix >= THRESHOLDS[key]
    edges = set()
    for i, j in zip(*np.nonzero(valid)):
        pair = (ids[i], ids[j])
        edges.add(pair)
        result["candidates"].append(
            dict(
                pair=pair,
                active=int(active[i, j]),
                **{k: float(m[i, j]) for k, m in values.items()},
            )
        )
    result["groups"] = complete_links(ids, edges)
    if writer:

        def multi(i, j):
            if not complete[i] or not complete[j]:
                return None
            return float(1 / (1 + extra_dist[i, j] / (len(SCALES) * len(symbols))))

        writer.write(result, ids, active, covered, values, valid, multi)
    return result
