"use strict";
const input = document.getElementById("pin");
const msg = document.getElementById("message");
const btn = document.querySelector("button");
async function pair(pin) {
  if (btn.disabled) return;
  msg.hidden = true;
  try {
    if (!/^\d{8}$/.test(pin)) throw new Error("请输入 8 位数字。");
    btn.disabled = true;
    btn.textContent = "正在连接…";
    const response = await fetch("/pair", {method:"POST", cache:"no-store", redirect:"error",
      headers:{"Content-Type":"text/plain", "X-StockLab-Pair":"1"}, body:pin});
    if (response.status !== 204) throw new Error((await response.json()).error);
    location.reload();
  } catch (err) {
    msg.textContent = err instanceof TypeError ? "连接失败，请检查 Wi-Fi 和电脑上的服务。" : err.message;
    msg.hidden = false;
    btn.disabled = false;
    btn.textContent = "进入工作台";
    input.select();
  }
}
document.getElementById("pair").onsubmit = event => {
  event.preventDefault();
  pair(input.value.replace(/\s+/g, ""));
};
const qr = /^#pair=(\d{8})$/.exec(location.hash);
if (qr) {
  history.replaceState(null, "", location.pathname + location.search);
  pair(qr[1]);
}
