"""
Fetches articles from RSS, Google News RSS, Tavily, and Nitter feeds.
Adapted from legacy/collect.py + legacy/utils.py.
"""

import itertools
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
from urllib.parse import urlencode, quote

import feedparser

logger = logging.getLogger(__name__)

NITTER_URL = os.getenv("NITTER_URL", "").rstrip("/")
_TAVILY_TIMEOUT = 15  # seconds


# ---------------------------------------------------------------------------
# Tavily client with round-robin key rotation (from utils.py)
# ---------------------------------------------------------------------------

def _load_tavily_keys() -> List[str]:
    multi = os.getenv("TAVILY_API_KEYS", "")
    keys = [k.strip() for k in multi.split(",") if k.strip()]
    if not keys:
        single = os.getenv("TAVILY_API_KEY", "").strip()
        if single:
            keys = [single]
    return keys


_tavily_keys: Optional[List[str]] = None
_tavily_key_cycle = None


def _get_tavily_client():
    global _tavily_keys, _tavily_key_cycle
    from tavily import TavilyClient
    if _tavily_keys is None:
        _tavily_keys = _load_tavily_keys()
        if not _tavily_keys:
            raise EnvironmentError("No Tavily API key found. Set TAVILY_API_KEYS or TAVILY_API_KEY in .env")
        _tavily_key_cycle = itertools.cycle(_tavily_keys)
    return TavilyClient(api_key=next(_tavily_key_cycle))


# ---------------------------------------------------------------------------
# Shared helpers (from collect.py)
# ---------------------------------------------------------------------------

def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text).strip()


def _parse_entry(entry: dict, source_name: str) -> Dict:
    """Convert a feedparser entry into a standard article dict."""
    pub_date = None
    if getattr(entry, "published_parsed", None):
        try:
            pub_date = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
        except Exception:
            pass

    snippet = ""
    if getattr(entry, "summary", None):
        snippet = entry.summary
    elif getattr(entry, "description", None):
        snippet = entry.description

    return {
        "url": entry.get("link", "") or entry.get("id", ""),
        "title": entry.get("title", ""),
        "content": _strip_html(snippet)[:2000],
        "source": source_name,
        "published_at": pub_date,
    }


def _is_within_window(pub_date: Optional[datetime], days: int) -> bool:
    if not pub_date:
        return True  # fail open — include articles with no date
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    if pub_date.tzinfo is None:
        pub_date = pub_date.replace(tzinfo=timezone.utc)
    return pub_date >= cutoff


def _fetch_rss(url: str, source: str, existing_urls: set, days: int = 7) -> List[Dict]:
    try:
        feed = feedparser.parse(url)
    except Exception as e:
        logger.warning(f"Failed to fetch RSS {url}: {e}")
        return []

    articles = []
    for entry in feed.entries:
        link = entry.get("link", "") or entry.get("id", "")
        if not link or link in existing_urls:
            continue

        article = _parse_entry(entry, source)
        if not article["url"]:
            continue
        if not _is_within_window(article.get("published_at"), days):
            continue

        existing_urls.add(link)
        articles.append(article)

    articles.sort(
        key=lambda a: a["published_at"] or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    logger.info(f"  [{source}] {len(articles)} new articles from RSS")
    return articles


def _fetch_tavily(query: str, source: str, max_results: int, days: int, existing_urls: set, min_score: float = 0.85) -> List[Dict]:
    start_date = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

    def _search():
        client = _get_tavily_client()
        return client.search(
            query=query, topic="news", start_date=start_date, max_results=max_results
        )

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_search)
            response = future.result(timeout=_TAVILY_TIMEOUT)
    except FuturesTimeoutError:
        logger.warning(f"Tavily search timed out after {_TAVILY_TIMEOUT}s for '{query}'")
        return []
    except Exception as e:
        logger.warning(f"Tavily search failed for '{query}': {e}")
        return []

    articles = []
    for r in response.get("results", []):
        url = r.get("url", "")
        if not url or url in existing_urls:
            continue

        if r.get("score", 0.0) < min_score:
            continue

        pub_date = None
        if r.get("published_date"):
            try:
                pub_date = datetime.fromisoformat(
                    r["published_date"].replace("Z", "+00:00")
                )
            except Exception:
                pass

        existing_urls.add(url)
        articles.append({
            "url": url,
            "title": r.get("title", ""),
            "content": r.get("content", "")[:2000],
            "source": source,
            "published_at": pub_date,
        })

    logger.info(f"  [{source}] {len(articles)} new articles from Tavily")
    return articles


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def fetch_feed(feed_row: dict, existing_urls: set) -> List[Dict]:
    """
    Fetch articles from a single feed.

    feed_row: dict with keys: type, name, config (dict)
    existing_urls: set of URLs already seen — mutated in place for dedup.
    """
    feed_type = feed_row["type"]
    name = feed_row["name"]
    cfg = feed_row.get("config") or {}
    days = int(cfg.get("days", 7))

    if feed_type == "rss":
        url = cfg.get("url", "")
        if not url:
            logger.warning(f"RSS feed '{name}' has no url in config")
            return []
        return _fetch_rss(url, name, existing_urls, days)

    elif feed_type == "google_news":
        query = cfg.get("query", "")
        if not query:
            logger.warning(f"Google News feed '{name}' has no query in config")
            return []
        site = cfg.get("site", "").strip()
        q = f"site:{site} {query}" if site else query
        params = {
            "q": f"{q} when:{days}d",
            "hl": "en-US",
            "gl": "US",
            "ceid": "US:en",
        }
        url = f"https://news.google.com/rss/search?{urlencode(params)}"
        return _fetch_rss(url, name, existing_urls, days)

    elif feed_type == "tavily":
        query = cfg.get("query", "")
        max_results = int(cfg.get("max_results", 10))
        min_score = float(cfg.get("min_tavily_score", 0.85))
        if not query:
            logger.warning(f"Tavily feed '{name}' has no query in config")
            return []
        return _fetch_tavily(query, name, max_results, days, existing_urls, min_score)

    elif feed_type == "nitter":
        if not NITTER_URL:
            logger.warning(
                f"Nitter feed '{name}' configured but NITTER_URL env var is not set — skipping"
            )
            return []
        username = cfg.get("username", "")
        search = cfg.get("search", "")
        if username:
            url = f"{NITTER_URL}/{username}/rss"
        elif search:
            url = f"{NITTER_URL}/search/rss?q={quote(search)}"
        else:
            logger.warning(f"Nitter feed '{name}' has neither username nor search in config")
            return []
        return _fetch_rss(url, name, existing_urls, days)

    else:
        logger.warning(f"Unknown feed type '{feed_type}' for feed '{name}'")
        return []
