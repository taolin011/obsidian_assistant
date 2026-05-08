// LLM Wiki Clipper - 只负责抓取 HTML，交给 MCP 处理

document.addEventListener("DOMContentLoaded", async () => {
  const clipBtn = document.getElementById("clipBtn");
  const clipSendBtn = document.getElementById("clipSendBtn");
  const statusDiv = document.getElementById("status");
  const pageTitleEl = document.getElementById("pageTitle");
  const pageUrlEl = document.getElementById("pageUrl");

  // 显示当前页面信息
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab) {
    pageTitleEl.textContent = tab.title || "未知页面";
    pageUrlEl.textContent = tab.url || "";
  }

  // 抓取并暂存到本地（写入 clip_queue 文件）
  clipBtn.addEventListener("click", () => handleClip("store"));

  // 抓取并直接发送给 MCP HTTP 端点
  clipSendBtn.addEventListener("click", () => handleClip("send"));

  async function handleClip(mode) {
    clipBtn.disabled = true;
    clipSendBtn.disabled = true;
    showStatus("loading", "正在抓取页面 HTML...");

    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

      if (!tab?.id) {
        showStatus("error", "无法获取当前标签页");
        return;
      }

      // 注入脚本获取完整 HTML
      const results = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: () => ({
          html: document.documentElement.outerHTML,
          url: window.location.href,
          title: document.title,
        }),
      });

      if (!results?.[0]?.result) {
        showStatus("error", "无法提取页面（受保护页面）");
        return;
      }

      const { html, url, title } = results[0].result;
      const sizeKB = (html.length / 1024).toFixed(0);

      if (mode === "store") {
        // 模式1：暂存到本地 HTTP 端点的 /clip 接口（仅存储，不处理）
        showStatus("loading", `暂存中... (${sizeKB} KB)`);

        const resp = await fetch("http://127.0.0.1:19200/clip", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, html, title }),
        });

        if (!resp.ok) throw new Error(`服务返回 ${resp.status}`);
        const result = await resp.json();

        showStatus("success",
          `✅ 已暂存 (${sizeKB} KB)\n` +
          `在 IDE 中说「收集最近抓取的页面」即可`
        );

      } else {
        // 模式2：直接发送给 MCP HTTP 端点处理
        showStatus("loading", `发送到 MCP Server... (${sizeKB} KB)`);

        const resp = await fetch("http://127.0.0.1:19200/collect", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, html, download_images: true }),
        });

        if (!resp.ok) throw new Error(`服务返回 ${resp.status}`);
        const result = await resp.json();
        showStatus("success", result.message || `✅ 已收集: ${title}`);
      }

    } catch (err) {
      if (err.message.includes("Failed to fetch") || err.message.includes("NetworkError")) {
        showStatus("error",
          "无法连接本地服务\n请先启动: uv run python http_server.py"
        );
      } else {
        showStatus("error", `❌ ${err.message}`);
      }
    } finally {
      clipBtn.disabled = false;
      clipSendBtn.disabled = false;
    }
  }

  function showStatus(type, message) {
    statusDiv.className = `status ${type}`;
    statusDiv.textContent = message;
  }
});
