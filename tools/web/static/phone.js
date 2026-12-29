"use strict";
const control = document.getElementById("control");
const statusText = document.getElementById("status");
async function act(cmd, message) {
  if (!window.confirm(message)) return;
  try {
    const result = await fetch("/phone/" + cmd, {method:"POST", redirect:"error",
      headers:{"X-StockLab-Control":control.dataset.control}});
    if (!result.ok) throw new Error("操作失败");
    if (cmd === "rotate") return location.reload();
    control.hidden = true;
    document.getElementById("stopped").hidden = false;
  } catch {
    statusText.textContent = "操作失败。请检查服务是否仍在运行，然后刷新配对页。";
    statusText.hidden = false;
  }
}
document.getElementById("rotate").onclick = () => act("rotate", "更换配对码后，所有手机都需要重新扫码。继续吗？");
document.getElementById("stop").onclick = () => act("stop", "停止服务会中断手机访问和行情监控。确认停止吗？");
