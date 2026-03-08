"""提取器单元测试 - 测试网页内容抓取与提取是否正常."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from mind.extractors.models import ExtractedContent
from mind.extractors.sites.web import WebExtractor
from mind.extractors.sites.wechat import WechatExtractor
from mind.extractors.sites.zhihu import ZhihuExtractor
from mind.extractors.sites.base import BaseExtractor


# ── 辅助函数 ──


async def fetch_html(url: str) -> str:
    """用 httpx 抓取网页 HTML."""
    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=20.0,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        },
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.text


# ── 提取器路由测试 ──


class TestExtractorRouting:
    """测试 URL 到提取器的路由选择."""

    def test_wechat_can_handle(self):
        assert WechatExtractor.can_handle("https://mp.weixin.qq.com/s/fbi-fvIlNm5e0ZsM3zBVMA?clicktime=1772962972&enterid=1772962972&scene=126&sessionid=1772962958&subscene=227")

    def test_zhihu_can_handle(self):
        assert ZhihuExtractor.can_handle("https://zhuanlan.zhihu.com/p/2008623961890636955")
        assert ZhihuExtractor.can_handle("https://zhuanlan.zhihu.com/p/2008623961890636955")

    def test_web_is_fallback(self):
        # WebExtractor.supported_domains 为空，can_handle 对任何 URL 返回 False
        # 它作为 fallback 使用，不通过 can_handle 选择
        assert not WebExtractor.can_handle("https://www.news.cn/politics/20260305/f4d6045629b0496487335d2727bcd139/c.html")

    def test_wechat_not_match_other(self):
        assert not WechatExtractor.can_handle("https://www.news.cn/some-article")

    def test_zhihu_not_match_other(self):
        assert not ZhihuExtractor.can_handle("https://www.news.cn/some-article")


# ── WebExtractor 基础测试（使用模拟 HTML）──


class TestWebExtractorBasic:
    """使用构造的 HTML 测试 WebExtractor 的基本提取逻辑."""

    SAMPLE_HTML = """
    <html>
    <head>
        <title>测试文章标题</title>
        <meta property="og:title" content="OG 测试标题" />
        <meta name="author" content="张三" />
        <meta property="article:published_time" content="2026-03-01" />
        <meta property="og:site_name" content="测试站点" />
        <meta property="og:image" content="https://example.com/cover.jpg" />
    </head>
    <body>
        <article>
            <h1>测试文章标题</h1>
            <p>这是第一段内容，包含一些中文文字用于测试字数统计功能。</p>
            <p>这是第二段内容，确保提取器能正确处理多段落文本。</p>
            <p>人工智能正在改变我们的生活方式。</p>
        </article>
    </body>
    </html>
    """

    @pytest.fixture
    def extractor(self):
        return WebExtractor()

    @pytest.mark.asyncio
    async def test_extract_title(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        # og:title 优先
        assert "测试" in result.title

    @pytest.mark.asyncio
    async def test_extract_author(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        assert result.author == "张三"

    @pytest.mark.asyncio
    async def test_extract_date(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        assert "2026-03-01" in result.publish_date

    @pytest.mark.asyncio
    async def test_extract_content_not_empty(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        assert len(result.content) > 0

    @pytest.mark.asyncio
    async def test_word_count(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        assert result.word_count > 0

    @pytest.mark.asyncio
    async def test_site_name(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        assert result.site_name == "测试站点"

    @pytest.mark.asyncio
    async def test_cover_image(self, extractor):
        result = await extractor.extract("https://example.com/test", self.SAMPLE_HTML)
        assert result.cover_image == "https://example.com/cover.jpg"

    @pytest.mark.asyncio
    async def test_site_type_detection(self, extractor):
        result = await extractor.extract("https://mp.weixin.qq.com/s/abc", self.SAMPLE_HTML)
        assert result.site_type == "wechat"

        result2 = await extractor.extract("https://www.zhihu.com/question/1", self.SAMPLE_HTML)
        assert result2.site_type == "zhihu"

        result3 = await extractor.extract("https://www.news.cn/test", self.SAMPLE_HTML)
        assert result3.site_type == "articles"


# ── 真实网页抓取测试 ──


class TestRealWebExtraction:
    """测试真实网页的抓取和提取（需要网络）."""

    NEWS_URL = "https://www.news.cn/politics/20260305/f4d6045629b0496487335d2727bcd139/c.html"

    @pytest.mark.asyncio
    async def test_fetch_xinhua_news(self):
        """测试能否成功抓取新华网页面."""
        html = await fetch_html(self.NEWS_URL)
        assert len(html) > 1000
        assert "<title" in html

    @pytest.mark.asyncio
    async def test_extract_xinhua_news(self):
        """测试 WebExtractor 提取新华网文章."""
        html = await fetch_html(self.NEWS_URL)
        extractor = WebExtractor()
        result = await extractor.extract(self.NEWS_URL, html)

        # 标题不为空
        assert result.title, "标题不应为空"
        assert len(result.title) > 5, f"标题太短: {result.title}"

        # 正文不为空且有足够内容
        assert result.content, "正文不应为空"
        assert len(result.content) > 100, f"正文太短，只有 {len(result.content)} 字符"

        # URL 正确
        assert result.url == self.NEWS_URL

        # 站点类型应为 articles（新华网不在特殊站点列表中）
        assert result.site_type == "articles"

        # 字数统计正常
        assert result.word_count > 0

        # 提取器名称
        assert result.extractor_name == "web"

    @pytest.mark.asyncio
    async def test_extracted_content_has_keywords(self):
        """测试提取的内容包含关键信息."""
        html = await fetch_html(self.NEWS_URL)
        extractor = WebExtractor()
        result = await extractor.extract(self.NEWS_URL, html)

        # 标题或内容中应包含关键词
        full_text = result.title + result.content
        has_keyword = any(
            kw in full_text for kw in ["五年规划", "十五五", "规划纲要", "经济", "社会发展"]
        )
        assert has_keyword, f"内容中未找到预期关键词，标题: {result.title}"

    @pytest.mark.asyncio
    async def test_extracted_content_model(self):
        """测试 ExtractedContent 数据模型完整性."""
        html = await fetch_html(self.NEWS_URL)
        extractor = WebExtractor()
        result = await extractor.extract(self.NEWS_URL, html)

        # 测试 to_dict
        d = result.to_dict()
        assert isinstance(d, dict)
        assert "title" in d
        assert "content" in d
        assert "url" in d
        assert "word_count" in d
        assert d["url"] == self.NEWS_URL

        # images 应该是列表
        assert isinstance(d["images"], list)


# ── WechatExtractor 模拟测试 ──


class TestWechatExtractorBasic:
    """使用模拟 HTML 测试 WechatExtractor."""

    SAMPLE_WECHAT_HTML = """
    <html>
    <head>
        <meta property="og:title" content="微信文章标题" />
        <meta property="og:image" content="https://mmbiz.qpic.cn/cover.jpg" />
    </head>
    <body>
        <h1 id="activity-name">微信测试文章</h1>
        <a id="js_name">测试公众号</a>
        <span class="rich_media_meta_text">作者A</span>
        <em id="publish_time">2026-03-05</em>
        <div id="js_content">
            <p>这是一段微信公众号文章内容。</p>
            <p>包含多个段落用于测试。</p>
            <img data-src="https://mmbiz.qpic.cn/img1.jpg" alt="图片1" />
        </div>
    </body>
    </html>
    """

    @pytest.fixture
    def extractor(self):
        return WechatExtractor()

    @pytest.mark.asyncio
    async def test_extract_title(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert result.title == "微信测试文章"

    @pytest.mark.asyncio
    async def test_extract_account_name(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert result.site_name == "测试公众号"

    @pytest.mark.asyncio
    async def test_extract_author(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert result.author == "作者A"

    @pytest.mark.asyncio
    async def test_extract_date(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert result.publish_date == "2026-03-05"

    @pytest.mark.asyncio
    async def test_extract_content(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert "微信公众号文章内容" in result.content

    @pytest.mark.asyncio
    async def test_extract_images(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert len(result.images) >= 1
        assert "mmbiz.qpic.cn" in result.images[0].original_url

    @pytest.mark.asyncio
    async def test_site_type(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert result.site_type == "wechat"

    @pytest.mark.asyncio
    async def test_cover_image(self, extractor):
        result = await extractor.extract(
            "https://mp.weixin.qq.com/s/test", self.SAMPLE_WECHAT_HTML
        )
        assert result.cover_image == "https://mmbiz.qpic.cn/cover.jpg"


# ── ZhihuExtractor 模拟测试 ──


class TestZhihuExtractorBasic:
    """使用模拟 HTML 测试 ZhihuExtractor."""

    SAMPLE_ZHUANLAN_HTML = """
    <html>
    <body>
        <h1 class="Post-Title">知乎专栏测试文章</h1>
        <a class="UserLink-link">知乎作者</a>
        <div class="ContentItem-time">发布于 2026-03-01</div>
        <div class="Post-RichText">
            <p>这是知乎专栏文章的正文内容。</p>
            <h2>子标题</h2>
            <p>第二段内容。</p>
        </div>
    </body>
    </html>
    """

    SAMPLE_ANSWER_HTML = """
    <html>
    <body>
        <h1 class="QuestionHeader-title">这是一个知乎问题？</h1>
        <a class="UserLink-link">回答者</a>
        <div class="RichContent-inner">
            <p>这是知乎回答的内容。</p>
            <p>回答包含多个段落。</p>
        </div>
    </body>
    </html>
    """

    @pytest.fixture
    def extractor(self):
        return ZhihuExtractor()

    @pytest.mark.asyncio
    async def test_extract_zhuanlan_title(self, extractor):
        result = await extractor.extract(
            "https://zhuanlan.zhihu.com/p/123", self.SAMPLE_ZHUANLAN_HTML
        )
        assert result.title == "知乎专栏测试文章"

    @pytest.mark.asyncio
    async def test_extract_zhuanlan_author(self, extractor):
        result = await extractor.extract(
            "https://zhuanlan.zhihu.com/p/123", self.SAMPLE_ZHUANLAN_HTML
        )
        assert result.author == "知乎作者"

    @pytest.mark.asyncio
    async def test_extract_zhuanlan_date(self, extractor):
        result = await extractor.extract(
            "https://zhuanlan.zhihu.com/p/123", self.SAMPLE_ZHUANLAN_HTML
        )
        assert result.publish_date == "2026-03-01"

    @pytest.mark.asyncio
    async def test_extract_zhuanlan_content(self, extractor):
        result = await extractor.extract(
            "https://zhuanlan.zhihu.com/p/123", self.SAMPLE_ZHUANLAN_HTML
        )
        assert "专栏文章的正文" in result.content
        assert "## 子标题" in result.content

    @pytest.mark.asyncio
    async def test_extract_answer(self, extractor):
        result = await extractor.extract(
            "https://www.zhihu.com/question/123/answer/456", self.SAMPLE_ANSWER_HTML
        )
        assert result.title == "这是一个知乎问题？"
        assert result.author == "回答者"
        assert "知乎回答的内容" in result.content

    @pytest.mark.asyncio
    async def test_site_type(self, extractor):
        result = await extractor.extract(
            "https://zhuanlan.zhihu.com/p/123", self.SAMPLE_ZHUANLAN_HTML
        )
        assert result.site_type == "zhihu"
        assert result.site_name == "知乎专栏"
