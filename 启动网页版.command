#!/bin/zsh -f
cd -- "${0:A:h}" || exit 1

lab_url='http://127.0.0.1:8765/'

stocklab_ready() {
    local app_id
    app_id=$(/usr/bin/curl -q --silent --fail --noproxy '*' --max-time 1 "${lab_url}api/health" |
        /usr/bin/plutil -extract app raw -o - - 2>/dev/null)
    [[ "$app_id" == 'single-stock-lab' ]]
}

open_stocklab() {
    /usr/bin/open "$lab_url" || print -u2 "请在浏览器中打开 $lab_url"
}

if stocklab_ready; then
    print "网页版已在运行，正在打开 $lab_url"
    open_stocklab
    exit 0
fi

source tools/prepare_local.zsh || exit 1
prepare_stocklab web || exit 1
print "正在启动 Single Stock Lab 网页版  $lab_url"
print "使用期间请保留此窗口。按 Control + C 停止本地服务。"

# 只在后台等待网页就绪。下方的 exec 让服务本身留在终端前台。
server_pid=$$
(
    for attempt in {1..60}; do
        /bin/sleep 0.2
        kill -0 "$server_pid" 2>/dev/null || exit 0
        if stocklab_ready; then
            open_stocklab
            exit 0
        fi
    done
    print -u2 "本地服务尚未就绪，请查看此窗口的启动信息。"
) &
exec .venv/bin/python -I tools/web/server.py --port 8765
