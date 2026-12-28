from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
INSIGHTS = ROOT / "insights"
PAGES = [
    INSIGHTS / "index.html",
    INSIGHTS / "custom-ai-engineering.html",
    INSIGHTS / "business-memory-rag.html",
    INSIGHTS / "secure-compliant-ai.html",
    INSIGHTS / "local-vs-cloud-ai.html",
    INSIGHTS / "stella-cordis-synth.html",
]


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.canonical: list[str] = []
        self.refresh: list[str] = []
        self.h1_count = 0
        self.ids: set[str] = set()
        self.schema: list[dict] = []
        self._schema_text: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if values.get("id"):
            self.ids.add(values["id"] or "")
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])
        if tag == "link" and values.get("rel") == "canonical":
            self.canonical.append(values.get("href") or "")
        if tag == "meta" and (values.get("http-equiv") or "").lower() == "refresh":
            self.refresh.append(values.get("content") or "")
        if tag == "h1":
            self.h1_count += 1
        if tag == "script" and values.get("type") == "application/ld+json":
            self._schema_text = []

    def handle_data(self, data: str) -> None:
        if self._schema_text is not None:
            self._schema_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._schema_text is not None:
            self.schema.append(json.loads("".join(self._schema_text)))
            self._schema_text = None


def test_editorial_pages_have_unique_canonicals_and_valid_local_links() -> None:
    canonicals: set[str] = set()
    for path in PAGES:
        parser = PageParser()
        parser.feed(path.read_text())
        assert parser.h1_count == 1, path
        assert len(parser.canonical) == 1, path
        canonical = parser.canonical[0]
        assert canonical.startswith("https://renaissancefieldlite.com/insights/"), path
        assert canonical not in canonicals, path
        canonicals.add(canonical)
        for href in parser.links:
            parsed = urlsplit(href)
            if parsed.scheme or href.startswith("#"):
                continue
            target = (path.parent / unquote(parsed.path)).resolve()
            if target.is_dir():
                target /= "index.html"
            assert target.is_file(), (path, href)
            if parsed.fragment:
                target_parser = PageParser()
                target_parser.feed(target.read_text())
                assert parsed.fragment in target_parser.ids, (path, href)


def test_articles_have_matching_schema_and_working_destinations() -> None:
    for path in PAGES[1:]:
        parser = PageParser()
        parser.feed(path.read_text())
        assert len(parser.schema) == 1, path
        assert parser.schema[0]["@type"] == "Article"
        assert parser.schema[0]["mainEntityOfPage"] == parser.canonical[0]
        if path.name != "stella-cordis-synth.html":
            assert "../enterprise.html#message-us" in parser.links
            assert any(link.startswith("../enterprise.html#") for link in parser.links)
        else:
            assert "../stella-cordis.html" in parser.links
    assert 'href="insights/"' in (ROOT / "enterprise.html").read_text()
    assert 'href="insights/stella-cordis-synth.html"' in (ROOT / "stella-cordis.html").read_text()
    hub = (INSIGHTS / "index.html").read_text()
    for path in PAGES[1:]:
        assert f'href="{path.name}"' in hub


def test_sitemap_lists_only_local_canonical_pages() -> None:
    tree = ElementTree.parse(ROOT / "sitemap.xml")
    locs = [node.text for node in tree.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert len(locs) == len(set(locs))
    assert "https://renaissancefieldlite.com/" in locs
    assert "https://renaissancefieldlite.com/index.html" not in locs
    for url in locs:
        parsed = urlsplit(url or "")
        assert parsed.scheme == "https" and parsed.netloc == "renaissancefieldlite.com"
        path = ROOT / parsed.path.lstrip("/")
        if path.is_dir():
            path /= "index.html"
        assert path.is_file(), url
    for page in PAGES:
        parser = PageParser()
        parser.feed(page.read_text())
        assert parser.canonical[0] in locs

    # Classify every local HTML page so the sitemap covers the whole intended
    # public site, not just the new Insights pages.
    excluded = {
        "calendar/index.html",  # deliberate noindex forwarding page
        "google3cc18f801bf011fe.html",  # Search Console ownership file
        "insightshub/index.html",  # noindex alias to the canonical hub
        "stella-cordis-download.html",  # deliberate noindex download page
        "trismegistus-amd-act-iii.html",  # canonical redirect to ACT II
        "trismegistus-hermes-contest-landing/live.html",  # redirect to the demo section
    }
    for page in ROOT.rglob("*.html"):
        relative = page.relative_to(ROOT).as_posix()
        route = "/" + relative
        if route == "/index.html":
            route = "/"
        elif route.endswith("/index.html"):
            route = route[: -len("index.html")]
        url = "https://renaissancefieldlite.com" + route
        assert (url in locs) == (relative not in excluded), relative


def test_homepage_canonical_and_internal_links_prefer_root() -> None:
    home = "https://renaissancefieldlite.com/"
    for path in ROOT.rglob("*.html"):
        page = PageParser()
        page.feed(path.read_text())
        if path == ROOT / "index.html":
            assert page.canonical == [home]
            assert not page.refresh
        base = urljoin(home, path.relative_to(ROOT).as_posix())
        for href in page.links:
            if href.startswith("#"):
                continue
            target = urlsplit(urljoin(base, href))
            if target.netloc == "renaissancefieldlite.com":
                assert target.path != "/index.html", (path, href)


def test_legacy_hermes_route_opens_the_existing_demo() -> None:
    folder = ROOT / "trismegistus-hermes-contest-landing"
    alias = PageParser()
    alias.feed((folder / "live.html").read_text())
    destination = PageParser()
    destination.feed((folder / "index.html").read_text())
    assert alias.canonical == ["https://renaissancefieldlite.com/trismegistus-hermes-contest-landing/"]
    assert alias.refresh == ["0; url=./#contest-media"]
    assert alias.links == ["./#contest-media"]
    assert "contest-media" in destination.ids


def test_copy_avoids_unverified_claims_and_preserves_live_form() -> None:
    copy = " ".join(page.read_text().lower() for page in PAGES)
    assert "rfl is certified" not in copy
    assert "guaranteed compliant" not in copy
    assert "guaranteed savings" not in copy
    assert "guaranteed ranking" not in copy
    enterprise = (ROOT / "enterprise.html").read_text()
    assert '<button type="submit">Send private inquiry</button>' in enterprise
    assert 'data-inquiry-endpoint="https://rfl-site-inquiry.uncle-sams-treasures-storefront.workers.dev/v1/inquiries"' in enterprise


def test_stella_article_names_ai_assisted_engineering_without_confusing_the_instrument() -> None:
    article = (INSIGHTS / "stella-cordis-synth.html").read_text()
    hub = (INSIGHTS / "index.html").read_text()
    assert "How an AI-native company engineered a lush synth using AI" in article
    assert "AI assisted the engineering process; musicians play and shape the sound in the plugin." in article
    assert 'href="../enterprise.html#services"' in article
    assert "How an AI-native engineering company used AI to build a lush, chord-first polyphonic synth." in hub


def test_short_insightshub_url_points_to_one_canonical_hub() -> None:
    alias = (ROOT / "insightshub" / "index.html").read_text()
    assert 'content="0; url=https://renaissancefieldlite.com/insights/"' in alias
    assert 'href="https://renaissancefieldlite.com/insights/"' in alias
    assert 'name="robots" content="noindex,follow"' in alias
    sitemap = (ROOT / "sitemap.xml").read_text()
    assert "https://renaissancefieldlite.com/insights/" in sitemap
    assert "https://renaissancefieldlite.com/insightshub/" not in sitemap


def test_robots_file_advertises_sitemap_without_new_bot_policy() -> None:
    assert (ROOT / "robots.txt").read_text() == "Sitemap: https://renaissancefieldlite.com/sitemap.xml\n"
