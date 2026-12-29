"""Resolve comparable windows before opening any output directory."""

from .market import iso, windows


def intervals(cfg, studies, benchmark, rules):
    periods = cfg.get("periods")
    if periods is None:
        periods = [
            [
                max(s.bars[0].day for s in studies.values()),
                min(s.bars[-1].day for s in studies.values()),
            ]
        ]
    if not isinstance(periods, list) or not periods:
        raise ValueError("periods must be a nonempty list of date pairs")
    warmup = cfg.get("warmup_sessions", 0)
    if type(warmup) is not int or warmup < 0:
        raise ValueError("warmup_sessions must be a nonnegative integer")
    months = cfg.get("rolling_months")
    if months is not None and (type(months) is not int or months < 1):
        raise ValueError("rolling_months must be a positive integer")
    split = cfg.get("holdout_from")
    if split is not None:
        split = iso(str(split))

    index_days = {b.day: i for i, b in enumerate(benchmark)}
    calendars = {name: {b.day: i for i, b in enumerate(s.bars)} for name, s in studies.items()}
    ranges, primary, rolling = [], [], {}
    for pair in periods:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("expected distinct [start, end] pairs")
        start, end = map(str, pair)
        if [start, end] in ranges:
            raise ValueError("duplicate period")
        if split and start < split < end:
            raise ValueError("a period crosses holdout_from, split it at the boundary")
        sample = ("development" if start < split else "holdout") if split else "main"
        ranges.append([start, end])
        primary.append(dict(start=start, end=end, sample=sample, months=0))
        expected = None
        for symbol, study in studies.items():
            days = calendars[symbol]
            if start not in days or end not in days or start >= end:
                raise ValueError(f"{symbol}: invalid session dates {start} .. {end}")
            if days[start] < warmup:
                raise ValueError(
                    f"{symbol}: {days[start]} prior sessions, need {warmup} for warmup"
                )
            if "market" in rules:
                if any(start <= d <= end for d in days.keys() - index_days.keys()):
                    raise ValueError(f"{symbol}: benchmark missing a session")
                if index_days[start] < warmup:
                    raise ValueError("benchmark: insufficient warmup sessions")
            if months:
                pairs = list(windows(study.bars, months, start, end))
                if not pairs:
                    raise ValueError(
                        f"{symbol}: no complete {months}-month window in {start} .. {end}"
                    )
                if expected is not None and pairs != expected:
                    raise ValueError(f"{symbol}: rolling dates differ between symbols")
                expected = pairs
        for left, right in expected or ():
            rolling[left, right] = dict(start=left, end=right, sample=sample, months=months)
    if split and not (
        any(start == split for start, _ in ranges) and any(end <= split for _, end in ranges)
    ):
        raise ValueError("holdout_from must start a holdout period after a development period")
    return dict(
        periods=ranges,
        holdout_from=split,
        warmup_sessions=warmup,
        rolling_months=months,
        intervals=primary + list(rolling.values()),
    )
