# Sourced by the Finder launchers from the checkout root.
# Use the checkout's interpreter so the isolated daily worker sees the same package.
prepare_stocklab() {
    local mode="$1" py candidate target=.
    if [[ ! -x .venv/bin/python ]]; then
        for candidate in python3 python3.{14,13,12,11} \
            /opt/homebrew/bin/python3 /usr/local/bin/python3 \
            /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
            "$HOME"/.local/share/uv/python/cpython-*/bin/python3(N); do
            if "$candidate" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
                py="$candidate"
                break
            fi
        done
        if [[ -z "$py" ]]; then
            print -u2 '请安装 Python 3.11 或更高版本，再重新启动。'
            return 1
        fi
        "$py" -m venv .venv || return 1
    fi
    py=.venv/bin/python
    if ! "$py" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
        print -u2 '.venv 中的 Python 版本过低，请用 Python 3.11 或更高版本创建环境。'
        return 1
    fi
    if "$py" -I - "$mode" 2>/dev/null <<'PY'
import pathlib, sys, stocklab
from importlib.metadata import version
if not pathlib.Path(stocklab.__file__).resolve().samefile('stocklab/__init__.py'):
    sys.exit(1)
if version('single-stock-lab') != stocklab.__version__:
    sys.exit(1)
if sys.argv[1] == 'web':
    import duckdb, exchange_calendars, pandas_market_calendars
PY
    then
        return 0
    fi
    [[ "$mode" == web ]] && target='.[web]'
    print '正在为本地环境安装项目和所需依赖。'
    "$py" -m pip install -e "$target"
}
