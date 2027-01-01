"""Ingest public Vodafone Egypt policy/support pages into a local snapshot.

Wasl Ops is an unofficial portfolio demo. It is not affiliated with, endorsed
by, or connected to Vodafone Egypt. This module fetches a small, curated list
of public pages from web.vodafone.com.eg (no login, no branding assets),
extracts their readable text, and stores it in ``backend/data/
vodafone_sources.json`` so the demo seed works offline.

Politeness rules enforced here:

* robots.txt is fetched and checked before any page is requested; a
  disallowed path is skipped, never retried around.
* Requests carry a User-Agent that identifies the portfolio demo, run one at
  a time with a delay between them, and follow redirects only on the same
  host.
* A page that blocks or errors is recorded as a failure and left alone; if a
  previous snapshot already holds that document, the older copy is kept.

Usage (from ``backend/``)::

    python -m app.ingest_vodafone           # fetch live, rewrite snapshot
    python -m app.ingest_vodafone --check   # validate the committed snapshot

``load_snapshot()`` is the read API for the seed: it returns the snapshot's
documents as a list of dicts without touching the network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

HOST = "web.vodafone.com.eg"
ROBOTS_URL = f"https://{HOST}/robots.txt"
USER_AGENT = (
    "WaslOpsPortfolioDemo/2.0 (unofficial portfolio demo, not affiliated with "
    "Vodafone; public policy pages only; contact via github.com/shadaneutron)"
)
SNAPSHOT_PATH = Path(__file__).resolve().parent.parent / "data" / "vodafone_sources.json"
MAX_CONTENT_CHARS = 60_000
MIN_CONTENT_CHARS = 120
REQUEST_TIMEOUT_SECONDS = 30.0
DEFAULT_DELAY_SECONDS = 1.0
MAX_REDIRECTS = 5

DISCLAIMER = (
    "Unofficial portfolio demo. Not affiliated with or endorsed by Vodafone Egypt. "
    "Texts are excerpts of public pages on web.vodafone.com.eg, kept with their "
    "source URLs for citation; always check the live page for current terms."
)


@dataclass(frozen=True)
class Source:
    """One curated public page. ``title`` is a fallback label; the snapshot
    prefers the page's own <title>. ``language`` describes the page body,
    which is not always the language in the URL (the Arabic e-shop URL, for
    example, serves its terms in English)."""

    slug: str
    title: str
    url: str
    language: str  # "ar" or "en", by dominant body text


# Every URL below was found through web search results for web.vodafone.com.eg;
# none are guessed. Arabic pages are preferred where Vodafone publishes them.
SOURCES: tuple[Source, ...] = (
    Source(
        "eshop-terms-conditions",
        "E-Shop Terms & Conditions",
        "https://web.vodafone.com.eg/ar/e-shop-terms-conditions",
        "en",  # Arabic URL, but the terms body (incl. returns/refunds) is English
    ),
    Source(
        "website-terms-conditions",
        "الشروط والأحكام (Website Terms & Conditions)",
        "https://web.vodafone.com.eg/ar/website-terms-conditions",
        "ar",
    ),
    Source(
        "call-us-ar",
        "اتصل بنا (Call Us)",
        "https://web.vodafone.com.eg/ar/call-us",
        "ar",
    ),
    Source(
        "call-us-en",
        "Call Us",
        "https://web.vodafone.com.eg/en/call-us",
        "en",
    ),
    Source(
        "vodafone-cash",
        "فودافون كاش (Vodafone Cash)",
        "https://web.vodafone.com.eg/ar/vodafone-cash",
        "ar",
    ),
    Source(
        "vodafone-cash-transfer-fees",
        "رسوم تحويل الاموال (Vodafone Cash Money Transfer Fees)",
        "https://web.vodafone.com.eg/ar/money-transfer-fees",
        "ar",
    ),
    Source(
        "home-dsl",
        "باقات Home DSL (Home DSL Bundles & Terms)",
        "https://web.vodafone.com.eg/ar/HomeDSLcatalog",
        "ar",
    ),
    Source(
        "vodafone-service-center",
        "مركز خدمة ڤودافون (Vodafone Service Center / Repair & Warranty)",
        "https://web.vodafone.com.eg/ar/vodafone-service-center",
        "ar",
    ),
    Source(
        "vodafone-flex",
        "فودافون فليكس (Vodafone Flex Bundles & Terms)",
        "https://web.vodafone.com.eg//ar/widget/vodafone-flex",
        "ar",
    ),
    Source(
        "roaming-management",
        "إدارة التجوال (Roaming Management)",
        "https://web.vodafone.com.eg/ar/roamingmanagement",
        "ar",
    ),
    Source(
        "amazon-terms",
        "Amazon T&C",
        "https://web.vodafone.com.eg/en/amazon-t-c",
        "en",
    ),
    Source(
        "google-terms",
        "Google (Google Play via Vodafone Terms)",
        "https://web.vodafone.com.eg/en/google",
        "en",
    ),
)

# ---------------------------------------------------------------------------
# HTML text extraction (stdlib only; no bs4/lxml in requirements)
# ---------------------------------------------------------------------------

_SKIP_TAGS = {
    "script", "style", "noscript", "svg", "iframe", "form", "select",
    "textarea", "button", "input", "img", "video", "audio", "canvas",
    "map", "header", "footer", "nav",
}
# Class/id fragments that mark site chrome rather than page content on this
# Liferay-based site (navigation, footer accordions, dialogs, banners...).
_SKIP_CLASS_HINTS = (
    "navigation", "footer", "cookie", "dialog", "modal", "breadcrumb",
    "social", "share", "sidebar", "skip-link", "portlet-title",
    "business-customer-banner", "language-selector", "search-box",
)
_HEADING_TAGS = {"h1": "#", "h2": "##", "h3": "###", "h4": "###", "h5": "###", "h6": "###"}
_BLOCK_TAGS = {
    "p", "li", "div", "section", "article", "blockquote", "dt", "dd",
    "tr", "table", "ul", "ol", "dl", "figure", "figcaption", "br", "hr",
}
_CELL_TAGS = {"td", "th"}
_BOILERPLATE_LINES = {
    "english", "عربي", "العربية", "menu", "القائمة", "search", "بحث",
    "login", "تسجيل الدخول", "home", "الرئيسية", "back", "رجوع",
    "learn more", "اعرف أكتر", "اعرف اكتر", "read more", "اقرأ المزيد",
    "subscribe", "اشترك", "buy now", "اشتري الآن",
    # Top bar and app-download banner that leak past the nav/footer skips.
    "أفراد شركات ڤودافون مصر تغطية الشبكة vodafone egypt foundation",
    "personal business ڤودافون مصر network coverage map vodafone egypt foundation",
    "حمّل تطبيق أنا ڤودافون دلوقتى",
}


class _TextExtractor(HTMLParser):
    """Collect readable lines, keeping headings as markdown-ish '# ' lines so
    the heading-aware chunker in app.services.documents can split on them."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.lines: list[str] = []
        self._parts: list[str] = []
        self._skip_depth = 0
        self._in_title = False
        self._title_done = False
        self._heading_prefix: str | None = None
        self._cells: list[str] = []
        self._in_cell = False

    # -- helpers ---------------------------------------------------------
    def _flush(self) -> None:
        text = _normalize_space(" ".join(self._parts))
        self._parts = []
        if not text:
            return
        if self._in_cell:
            self._cells.append(text)
            return
        if self._heading_prefix:
            self.lines.append(f"{self._heading_prefix} {text}")
        else:
            self.lines.append(text)

    def _flush_row(self) -> None:
        self._flush()
        if self._cells:
            self.lines.append(" | ".join(self._cells))
            self._cells = []

    # -- parser hooks ----------------------------------------------------
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title" and not self._skip_depth and not self._title_done:
            # Only the document <title>; SVG icons carry their own <title>
            # elements ("main_icn_Chevron_down" and friends).
            self._in_title = True
            return
        if self._skip_depth:
            if tag not in {"br", "hr", "img", "input"}:
                self._skip_depth += 1
            return
        attr_text = " ".join(value or "" for name, value in attrs if name in {"class", "id"}).lower()
        if tag in _SKIP_TAGS or any(hint in attr_text for hint in _SKIP_CLASS_HINTS):
            if tag not in {"br", "hr", "img", "input"}:
                self._skip_depth = 1
            return
        if tag in _HEADING_TAGS:
            self._flush()
            self._heading_prefix = _HEADING_TAGS[tag]
        elif tag in _CELL_TAGS:
            self._flush()
            self._in_cell = True
        elif tag in _BLOCK_TAGS:
            if tag == "tr":
                self._flush_row()
            else:
                self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._in_title:
            self._in_title = False
            self._title_done = True
            return
        if self._skip_depth:
            self._skip_depth -= 1
            return
        if tag in _HEADING_TAGS:
            self._flush()
            self._heading_prefix = None
        elif tag in _CELL_TAGS:
            self._flush()
            self._in_cell = False
        elif tag == "tr":
            self._flush_row()
        elif tag in _BLOCK_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        elif not self._skip_depth and data.strip():
            self._parts.append(data)

    def finish(self) -> tuple[str, list[str]]:
        self._flush_row()
        title = _normalize_space(re.sub(r"main_icn_\S+", " ", " ".join(self.title_parts)))
        return title, self.lines


def _normalize_space(text: str) -> str:
    text = re.sub(r"[\u200b\u200e\u200f\ufeff]", "", text)
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _clean_lines(lines: list[str]) -> list[str]:
    """Drop boilerplate/short/repeated lines; keep headings and fee-like rows."""
    counts = Counter(line for line in lines if not line.startswith("#"))
    cleaned: list[str] = []
    for line in lines:
        if "main_icn_" in line or "__PRESENT" in line:
            continue
        # Some terms pages mark sections as bold numbered lines, not headings.
        if re.fullmatch(r"\d{1,2}\.\s+\S.{2,90}", line) and not line.endswith("."):
            line = f"### {line}"
        if line.startswith("#"):
            text = line.lstrip("# ").strip()
            if len(text) < 3 or text.lower() in _BOILERPLATE_LINES:
                continue
        else:
            if len(line) < 4 or line.lower() in _BOILERPLATE_LINES:
                continue
            if not re.search(r"[0-9A-Za-z\u0600-\u06FF]", line):
                continue
            # Site chrome repeats verbatim across sections; real policy text
            # rarely repeats a short line four or more times.
            if counts[line] >= 4 and len(line) < 80:
                continue
        if cleaned and cleaned[-1] == line:
            continue
        if (
            line.startswith("#")
            and cleaned
            and cleaned[-1].startswith("#")
            and cleaned[-1].lstrip("# ").strip() == line.lstrip("# ").strip()
        ):
            continue
        cleaned.append(line)
    return cleaned


def extract_text(html: str) -> tuple[str, str]:
    """Return (page_title, extracted_text) from raw HTML."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    title, lines = parser.finish()
    content = "\n\n".join(_clean_lines(lines))
    if len(content) > MAX_CONTENT_CHARS:
        cut = content.rfind("\n\n", 0, MAX_CONTENT_CHARS)
        content = content[: cut if cut > 0 else MAX_CONTENT_CHARS].rstrip()
    return title, content


# ---------------------------------------------------------------------------
# Fetching (robots-aware, same-host redirects, polite)
# ---------------------------------------------------------------------------


def _make_client() -> httpx.Client:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ar,en;q=0.8"}
    try:
        return httpx.Client(headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
    except httpx.InvalidURL:
        # Some environments export a malformed NO_PROXY (bare IPv6) that
        # httpx cannot parse. Fall back to the explicit proxy settings.
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        # trust_env=False also drops SSL_CERT_FILE; pass it back explicitly
        # so proxied environments with a custom CA still verify.
        verify = os.environ.get("SSL_CERT_FILE") or True
        return httpx.Client(
            headers=headers,
            timeout=REQUEST_TIMEOUT_SECONDS,
            proxy=proxy,
            verify=verify,
            trust_env=False,
        )


def _get_same_host(client: httpx.Client, url: str) -> httpx.Response:
    """GET with manual redirects, refusing to leave web.vodafone.com.eg.

    Manual handling also avoids a proxy quirk where httpx auto-redirects on
    this host drop the connection (seen with /robots.txt -> /ar/robots.txt).
    """
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        response = client.get(current, follow_redirects=False)
        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("location", "")
            target = urljoin(current, location)
            if urlparse(target).netloc != HOST:
                raise ValueError(f"redirect leaves {HOST}: {target}")
            current = target
            continue
        return response
    raise ValueError(f"too many redirects for {url}")


def _load_robots(client: httpx.Client) -> RobotFileParser:
    """Fetch and parse robots.txt. A 4xx means no restrictions (per RFC 9309);
    a network failure raises, so we never scrape without knowing the rules."""
    response = _get_same_host(client, ROBOTS_URL)
    parser = RobotFileParser()
    parser.set_url(ROBOTS_URL)
    if response.status_code == 200:
        parser.parse(response.text.splitlines())
    elif 400 <= response.status_code < 500:
        parser.parse([])  # no robots rules published
    else:
        raise RuntimeError(f"robots.txt returned HTTP {response.status_code}")
    return parser


def fetch_source(
    client: httpx.Client, robots: RobotFileParser, source: Source
) -> dict[str, Any]:
    """Fetch one source and build its snapshot document dict."""
    if not robots.can_fetch(USER_AGENT, source.url):
        raise PermissionError(f"robots.txt disallows {source.url}")
    response = _get_same_host(client, source.url)
    if response.status_code != 200:
        raise RuntimeError(f"HTTP {response.status_code} for {source.url}")
    content_type = response.headers.get("content-type", "")
    if "html" not in content_type:
        raise RuntimeError(f"unexpected content-type {content_type!r} for {source.url}")

    page_title, content = extract_text(response.text)
    if len(content) < MIN_CONTENT_CHARS:
        raise RuntimeError(
            f"extracted text too short ({len(content)} chars) for {source.url}; "
            "page may be script-rendered or blocked"
        )
    return {
        "slug": source.slug,
        "title": page_title or source.title,
        "source_url": source.url,
        "final_url": str(response.url),
        "language": source.language,
        "fetched_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "content": content,
        "char_count": len(content),
    }


def fetch_all(delay_seconds: float = DEFAULT_DELAY_SECONDS) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Fetch every source politely. Returns (documents, failures); a failed
    page is recorded and skipped, never worked around."""
    documents: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    with _make_client() as client:
        robots = _load_robots(client)
        for index, source in enumerate(SOURCES):
            if index:
                time.sleep(delay_seconds)
            try:
                document = fetch_source(client, robots, source)
            except Exception as exc:  # noqa: BLE001 - record and move on
                failures.append(
                    {"slug": source.slug, "source_url": source.url, "error": f"{type(exc).__name__}: {exc}"}
                )
                print(f"FAIL {source.slug}: {exc}", file=sys.stderr)
            else:
                documents.append(document)
                print(f"ok   {source.slug}: {document['char_count']} chars ({document['language']})")
    return documents, failures


# ---------------------------------------------------------------------------
# Snapshot read/write
# ---------------------------------------------------------------------------

DOCUMENT_KEYS = {
    "slug", "title", "source_url", "final_url", "language",
    "fetched_at", "content_hash", "content", "char_count",
}


def load_snapshot(path: Path = SNAPSHOT_PATH) -> list[dict[str, Any]]:
    """Return the snapshot documents for the seed. No network access.

    Each dict has keys: slug, title, source_url, final_url, language
    ("ar"/"en"), fetched_at (ISO 8601 UTC), content_hash (sha256 hex of
    content), content (extracted text with '# ' heading lines), char_count.
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    documents = payload["documents"] if isinstance(payload, dict) else payload
    return list(documents)


def write_snapshot(
    documents: list[dict[str, Any]],
    failures: list[dict[str, str]],
    path: Path = SNAPSHOT_PATH,
) -> None:
    payload = {
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "disclaimer": DISCLAIMER,
        "source_count": len(documents),
        "documents": documents,
        "failures": failures,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def refresh(path: Path = SNAPSHOT_PATH, delay_seconds: float = DEFAULT_DELAY_SECONDS) -> int:
    """Fetch live and rewrite the snapshot, keeping the previous copy of any
    document whose refresh fails so a bad run cannot shrink the knowledge base."""
    documents, failures = fetch_all(delay_seconds=delay_seconds)
    if failures and path.exists():
        try:
            previous = {doc["slug"]: doc for doc in load_snapshot(path)}
        except (OSError, ValueError, KeyError):
            previous = {}
        fetched_slugs = {doc["slug"] for doc in documents}
        for failure in failures:
            old = previous.get(failure["slug"])
            if old and failure["slug"] not in fetched_slugs:
                documents.append(old)
                print(f"keep previous {failure['slug']} (refresh failed)", file=sys.stderr)
    order = {source.slug: index for index, source in enumerate(SOURCES)}
    documents.sort(key=lambda doc: order.get(doc["slug"], len(order)))
    write_snapshot(documents, failures, path)
    print(f"wrote {path} ({len(documents)} documents, {len(failures)} failures)")
    return 1 if failures else 0


def check_snapshot(path: Path = SNAPSHOT_PATH) -> int:
    """Validate the committed snapshot offline; print a one-line summary each."""
    if not path.exists():
        print(f"snapshot missing: {path}", file=sys.stderr)
        return 1
    try:
        documents = load_snapshot(path)
    except (OSError, ValueError, KeyError) as exc:
        print(f"snapshot unreadable: {exc}", file=sys.stderr)
        return 1

    problems: list[str] = []
    slugs: set[str] = set()
    for doc in documents:
        slug = doc.get("slug", "<missing slug>")
        if set(doc) != DOCUMENT_KEYS:
            problems.append(f"{slug}: keys {sorted(doc)} != {sorted(DOCUMENT_KEYS)}")
        if slug in slugs:
            problems.append(f"{slug}: duplicate slug")
        slugs.add(slug)
        if urlparse(doc.get("source_url", "")).netloc != HOST:
            problems.append(f"{slug}: source_url is not on {HOST}")
        content = doc.get("content", "")
        if len(content) < MIN_CONTENT_CHARS:
            problems.append(f"{slug}: content too short ({len(content)} chars)")
        if doc.get("char_count") != len(content):
            problems.append(f"{slug}: char_count does not match content length")
        if doc.get("content_hash") != hashlib.sha256(content.encode("utf-8")).hexdigest():
            problems.append(f"{slug}: content_hash does not match content")
        print(
            f"{slug}: {doc.get('language')} {doc.get('char_count')} chars "
            f"fetched {doc.get('fetched_at')} {doc.get('source_url')}"
        )
    missing = {source.slug for source in SOURCES} - slugs
    if missing:
        problems.append(f"missing sources: {sorted(missing)}")
    for problem in problems:
        print(f"problem: {problem}", file=sys.stderr)
    print(f"{len(documents)} documents, {len(problems)} problems")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="validate the snapshot offline, no fetching")
    parser.add_argument("--output", type=Path, default=SNAPSHOT_PATH, help="snapshot path")
    parser.add_argument(
        "--delay", type=float, default=DEFAULT_DELAY_SECONDS,
        help="seconds to wait between page requests",
    )
    args = parser.parse_args(argv)
    if args.check:
        return check_snapshot(args.output)
    return refresh(args.output, delay_seconds=args.delay)


if __name__ == "__main__":
    raise SystemExit(main())
