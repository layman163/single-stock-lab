"""AAPL SIP defaults, selected separately by frame using 2022–2025 only.

See tools/compare_intraday.py for the grid and out-of-sample procedure.
All time windows below count bars. Weights are percentages.
"""


def _member(rule, *, weight=None, **params):
    m = dict(rule=rule, params=params)
    if weight is not None:
        m["weight"] = weight
    return m


INTRADAY_CLASSICS = {
    "1Min": {
        "combo5": dict(
            name="双均线与MACD", method="any",
            members=[
                _member("cross", fast=120, slow=390),
                _member("macd", fast=24, slow=52, signal=18),
            ],
        ),
        "combo6": dict(
            name="底仓与通道突破", method="weighted",
            members=[
                _member("hold", allocation=100, weight=90),
                _member("ma200", period=390, weight=5),
                _member("channel", entry=250, exit=120, weight=5),
            ],
        ),
        "combo7": dict(
            name="均线或RSI(2)", method="any",
            members=[
                _member("ma200", period=250),
                _member("rsi", period=2, buy=30, sell=98),
            ],
        ),
        "combo8": dict(
            name="趋势与超跌", method="any",
            members=[
                _member("band", period=80, multiplier=2),
                _member("rsi", period=14, buy=30, sell=80),
                _member("ma200", period=200),
            ],
        ),
        "combo9": dict(
            name="量价趋势三选二", method="vote", threshold=2,
            members=[
                _member("ma200", period=390),
                _member("adx", period=28, threshold=25),
                _member("cmf", period=120, threshold=5),
            ],
        ),
        "combo10": dict(
            name="九成底仓加趋势", method="weighted",
            members=[
                _member("hold", allocation=100, weight=90),
                _member("ma200", period=390, weight=10),
            ],
        ),
    },
    "5Min": {
        "combo5": dict(
            name="双均线与MACD", method="any",
            members=[
                _member("cross", fast=120, slow=390),
                _member("macd", fast=96, slow=208, signal=72),
            ],
        ),
        "combo6": dict(
            name="底仓与通道突破", method="weighted",
            members=[
                _member("hold", allocation=100, weight=70),
                _member("ma200", period=250, weight=10),
                _member("channel", entry=120, exit=60, weight=20),
            ],
        ),
        "combo7": dict(
            name="均线或RSI(2)", method="any",
            members=[
                _member("ma200", period=60),
                _member("rsi", period=2, buy=30, sell=98),
            ],
        ),
        "combo8": dict(
            name="趋势与超跌", method="any",
            members=[
                _member("band", period=80, multiplier=2),
                _member("rsi", period=14, buy=30, sell=80),
                _member("ma200", period=200),
            ],
        ),
        "combo9": dict(
            name="量价趋势三选二", method="vote", threshold=2,
            members=[
                _member("ma200", period=250),
                _member("adx", period=56, threshold=20),
                _member("cmf", period=120, threshold=5),
            ],
        ),
        "combo10": dict(
            name="九成底仓加趋势", method="weighted",
            members=[
                _member("hold", allocation=100, weight=90),
                _member("ma200", period=200, weight=10),
            ],
        ),
    },
    "15Min": {
        "combo5": dict(
            name="双均线与MACD", method="any",
            members=[
                _member("cross", fast=80, slow=250),
                _member("macd", fast=48, slow=104, signal=36),
            ],
        ),
        "combo6": dict(
            name="底仓与通道突破", method="weighted",
            members=[
                _member("hold", allocation=100, weight=70),
                _member("ma200", period=250, weight=10),
                _member("channel", entry=390, exit=195, weight=20),
            ],
        ),
        "combo7": dict(
            name="均线或RSI(2)", method="any",
            members=[
                _member("ma200", period=30),
                _member("rsi", period=2, buy=30, sell=98),
            ],
        ),
        "combo8": dict(
            name="趋势与超跌", method="any",
            members=[
                _member("band", period=80, multiplier=2),
                _member("rsi", period=14, buy=30, sell=80),
                _member("ma200", period=60),
            ],
        ),
        "combo9": dict(
            name="量价趋势三选二", method="vote", threshold=2,
            members=[
                _member("ma200", period=60),
                _member("adx", period=14, threshold=20),
                _member("cmf", period=60, threshold=0),
            ],
        ),
        "combo10": dict(
            name="五成底仓加趋势", method="weighted",
            members=[
                _member("hold", allocation=100, weight=50),
                _member("ma200", period=60, weight=50),
            ],
        ),
    },
    "30Min": {
        "combo5": dict(
            name="双均线与MACD", method="any",
            members=[
                _member("cross", fast=30, slow=120),
                _member("macd", fast=24, slow=52, signal=18),
            ],
        ),
        "combo6": dict(
            name="底仓与通道突破", method="weighted",
            members=[
                _member("hold", allocation=100, weight=70),
                _member("ma200", period=120, weight=10),
                _member("channel", entry=390, exit=195, weight=20),
            ],
        ),
        "combo7": dict(
            name="均线或RSI(2)", method="any",
            members=[
                _member("ma200", period=30),
                _member("rsi", period=2, buy=30, sell=98),
            ],
        ),
        "combo8": dict(
            name="趋势与超跌", method="any",
            members=[
                _member("band", period=40, multiplier=2.5),
                _member("rsi", period=14, buy=30, sell=80),
                _member("ma200", period=60),
            ],
        ),
        "combo9": dict(
            name="量价趋势三选二", method="vote", threshold=2,
            members=[
                _member("ma200", period=500),
                _member("adx", period=14, threshold=30),
                _member("cmf", period=60, threshold=0),
            ],
        ),
        "combo10": dict(
            name="五成底仓加趋势", method="weighted",
            members=[
                _member("hold", allocation=100, weight=50),
                _member("ma200", period=30, weight=50),
            ],
        ),
    },
    "1Hour": {
        "combo5": dict(
            name="双均线与MACD", method="any",
            members=[
                _member("cross", fast=20, slow=60),
                _member("macd", fast=12, slow=26, signal=9),
            ],
        ),
        "combo6": dict(
            name="底仓与通道突破", method="weighted",
            members=[
                _member("hold", allocation=100, weight=70),
                _member("ma200", period=60, weight=10),
                _member("channel", entry=250, exit=120, weight=20),
            ],
        ),
        "combo7": dict(
            name="均线或RSI(2)", method="any",
            members=[
                _member("ma200", period=60),
                _member("rsi", period=2, buy=30, sell=98),
            ],
        ),
        "combo8": dict(
            name="趋势与超跌", method="any",
            members=[
                _member("band", period=80, multiplier=2),
                _member("rsi", period=14, buy=30, sell=80),
                _member("ma200", period=120),
            ],
        ),
        "combo9": dict(
            name="量价趋势三选二", method="vote", threshold=2,
            members=[
                _member("ma200", period=500),
                _member("adx", period=56, threshold=20),
                _member("cmf", period=120, threshold=5),
            ],
        ),
        "combo10": dict(
            name="六成底仓加趋势", method="weighted",
            members=[
                _member("hold", allocation=100, weight=60),
                _member("ma200", period=120, weight=40),
            ],
        ),
    },
}
