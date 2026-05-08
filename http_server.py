"""HTTP 中转服务 — 浏览器扩展 ↔ MCP 之间的桥梁.

职责：
1. /clip   (POST) - 接收扩展抓取的 HTML，暂存到 clip_queue
2. /clip   (GET)  - MCP 工具读取最近暂存的 clip
3. /collect(POST) - 直接调用 MCP 逻辑处理（兼容模式）

扩展只负责抓取 HTML，分类和写入由 MCP collect_content 工具决定。
启动方式: uv run python http_server.py
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

from aiohttp import web
from aiohttp.web import Request, Response

# 确保项目 src 在 path 中
sys.path.insert(0, str(Path(__file__).parent / "src"))

from mind.config.setting import load_config

# ── Clip 队列存放在 Obsidian 知识库目录下 ──

_config = load_config()
CLIP_QUEUE_DIR = Path(_config.wiki_path) / "raw" / ".clip_queue"
CLIP_QUEUE_DIR.mkdir(parents=True, exist_ok=True)


async def handle_clip_post(request: Request) -> Response:
    """接收扩展抓取的 HTML，暂存等待 MCP 处理."""
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return _json_response({"ok": False, "message": "无效的 JSON"}, 400)

    url = data.get("url", "")
    html = data.get("html", "")
    title = data.get("title", "")

    if not url or not html:
        return _json_response({"ok": False, "message": "缺少 url 或 html"}, 400)

    # 保存到 clip_queue 目录
    ts = int(time.time())
    clip_data = {
        "url": url,
        "title": title,
        "html": html,
        "clipped_at": ts,
    }

    clip_file = CLIP_QUEUE_DIR / f"clip_{ts}.json"
    clip_file.write_text(json.dumps(clip_data, ensure_ascii=False), encoding="utf-8")

    # 同时更新 latest 指针
    latest_file = CLIP_QUEUE_DIR / "latest.json"
    latest_file.write_text(json.dumps(clip_data, ensure_ascii=False), encoding="utf-8")

    size_kb = len(html) / 1024
    return _json_response({
        "ok": True,
        "message": f"已暂存: {title} ({size_kb:.0f} KB)",
        "clip_id": f"clip_{ts}",
    })


async def handle_clip_get(request: Request) -> Response:
    """获取最近暂存的 clip（供 MCP 工具调用）."""
    latest_file = CLIP_QUEUE_DIR / "latest.json"

    if not latest_file.exists():
        return _json_response({"ok": False, "message": "队列为空，没有待处理的页面"}, 404)

    clip_data = json.loads(latest_file.read_text(encoding="utf-8"))

    return _json_response({
        "ok": True,
        "url": clip_data["url"],
        "title": clip_data["title"],
        "html": clip_data["html"],
        "clipped_at": clip_data["clipped_at"],
    })


async def handle_clip_delete(request: Request) -> Response:
    """清除已处理的 clip."""
    latest_file = CLIP_QUEUE_DIR / "latest.json"
    if latest_file.exists():
        latest_file.unlink()
    return _json_response({"ok": True, "message": "已清除"})


async def handle_clip_list(request: Request) -> Response:
    """列出所有暂存的 clips."""
    clips = []
    for f in sorted(CLIP_QUEUE_DIR.glob("clip_*.json"), reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            clips.append({
                "id": f.stem,
                "url": data["url"],
                "title": data["title"],
                "clipped_at": data["clipped_at"],
                "size_kb": len(data["html"]) / 1024,
            })
        except Exception:
            continue

    return _json_response({"ok": True, "clips": clips[:20]})


async def handle_collect(request: Request) -> Response:
    """兼容模式：直接处理收集（复用 MCP 逻辑）."""
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return _json_response({"ok": False, "message": "无效的 JSON"}, 400)

    url = data.get("url", "")
    html = data.get("html", "")
    domain = data.get("domain") or None
    download_images = data.get("download_images", True)

    if not url or not html:
        return _json_response({"ok": False, "message": "缺少 url 或 html"}, 400)

    try:
        from datetime import datetime

        from mind.config.setting import load_config
        from mind.extractors import ImageHandler, WebExtractor
        from mind.extractors.sites import WechatExtractor, ZhihuExtractor
        from mind.mcp.tools_content import _select_extractor, _build_frontmatter, _safe_filename

        config = load_config()
        raw_dir = config.raw_dir

        extractor = _select_extractor(url)
        extracted = await extractor.extract(url, html)

        final_domain = domain if domain and config.domain_exists(domain) else "_inbox"

        image_infos: list[dict[str, str]] = []
        processed_content = extracted.content

        if download_images and extracted.images:
            assets_dir = raw_dir / final_domain / "assets"
            image_handler = ImageHandler(assets_dir=assets_dir)
            processed_content, image_infos = await image_handler.process_content(
                extracted.content, source_url=url
            )

        now = datetime.now()
        frontmatter = _build_frontmatter(
            title=extracted.title,
            url=url,
            author=extracted.author,
            published=extracted.publish_date,
            clipped=now.strftime("%Y-%m-%d"),
            domain=final_domain if final_domain != "_inbox" else "",
            site_type=extracted.site_type,
            word_count=extracted.word_count,
        )

        full_content = f"{frontmatter}\n\n# {extracted.title}\n\n{processed_content}"

        articles_dir = raw_dir / final_domain / "articles"
        articles_dir.mkdir(parents=True, exist_ok=True)

        safe_title = _safe_filename(extracted.title, max_len=50)
        filename = f"{safe_title}_{now.strftime('%Y%m%d')}.md"
        filepath = articles_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(full_content)

        image_msg = f" | 图片: {len(image_infos)} 张" if image_infos else ""
        return _json_response({
            "ok": True,
            "message": f"✅ 已收集: {extracted.title}\n域: {final_domain} | 字数: {extracted.word_count}{image_msg}",
            "file": str(filepath),
        })

    except Exception as e:
        return _json_response({"ok": False, "message": f"收集失败: {type(e).__name__}: {e}"}, 500)


async def handle_health(request: Request) -> Response:
    """健康检查."""
    return _json_response({"ok": True, "service": "llm-wiki-clipper"})


# ── 辅助 ──


def _json_response(data: dict, status: int = 200) -> Response:
    return Response(
        text=json.dumps(data, ensure_ascii=False),
        content_type="application/json",
        status=status,
    )


def create_app() -> web.Application:
    """创建 aiohttp 应用."""
    app = web.Application(client_max_size=50 * 1024 * 1024)  # 50MB

    @web.middleware
    async def cors_middleware(request: Request, handler):
        if request.method == "OPTIONS":
            response = Response(status=204)
        else:
            response = await handler(request)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return response

    app.middlewares.append(cors_middleware)

    # Clip 队列端点
    app.router.add_post("/clip", handle_clip_post)
    app.router.add_get("/clip", handle_clip_get)
    app.router.add_delete("/clip", handle_clip_delete)
    app.router.add_get("/clips", handle_clip_list)

    # 兼容模式（直接处理）
    app.router.add_post("/collect", handle_collect)

    # 通用
    app.router.add_get("/health", handle_health)
    app.router.add_options("/{path:.*}", handle_health)  # CORS preflight

    return app


def main():
    """启动 HTTP 中转服务."""
    import argparse

    parser = argparse.ArgumentParser(description="LLM Wiki Clipper - HTTP Bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=19200)
    args = parser.parse_args()

    app = create_app()
    print(f"🔗 LLM Wiki Clipper - HTTP Bridge")
    print(f"   地址: http://{args.host}:{args.port}")
    print(f"   端点:")
    print(f"     POST /clip    - 扩展暂存 HTML")
    print(f"     GET  /clip    - MCP 读取最新 clip")
    print(f"     GET  /clips   - 列出所有 clips")
    print(f"     POST /collect - 直接处理（兼容）")
    print()
    web.run_app(app, host=args.host, port=args.port, print=None)


if __name__ == "__main__":
    main()
