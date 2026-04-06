"""
Quick smoke test: verify date parsing works correctly across feed types.
Hits real feeds — requires network access.

Run with:
    .venv/bin/python test_date_parse.py
"""

import sys
import time
from datetime import datetime, timezone
from types import SimpleNamespace

sys.path.insert(0, ".")

from services.fetcher import _parse_entry, _is_within_window, _fetch_rss

PASS = "\033[92m✓\033[0m"
FAIL = "\033[91m✗\033[0m"


# ---------------------------------------------------------------------------
# Unit tests: _parse_entry with synthetic feedparser-style entries
# ---------------------------------------------------------------------------

def make_entry(**kwargs):
    """Build a SimpleNamespace that mimics a feedparser entry."""
    e = SimpleNamespace(**kwargs)
    # feedparser entries expose attributes, not just dict keys
    e.get = lambda k, default="": getattr(e, k, default)
    return e


def test_standard_rfc2822():
    """Standard RSS pubDate via feedparser published_parsed (time.struct_time)."""
    entry = make_entry(
        published_parsed=time.strptime("Tue, 01 Apr 2025 09:30:00 +0000", "%a, %d %b %Y %H:%M:%S %z"),
        link="https://example.com/article1",
        title="Test Article",
        summary="Some content",
    )
    result = _parse_entry(entry, "test")
    assert result["published_at"] is not None, "published_at should not be None"
    assert result["published_at"].tzinfo == timezone.utc, "should be UTC-aware"
    assert result["published_at"].year == 2025
    assert result["published_at"].month == 4
    assert result["published_at"].day == 1
    print(f"{PASS} standard RFC-2822 date: {result['published_at']}")


def test_no_date():
    """Entry with no published_parsed — should return None, not crash."""
    entry = make_entry(
        link="https://example.com/nodatearticle",
        title="No Date Article",
        summary="",
    )
    result = _parse_entry(entry, "test")
    assert result["published_at"] is None, "published_at should be None when no date"
    print(f"{PASS} missing date → None (no crash)")


def test_is_within_window_recent():
    now = datetime.now(timezone.utc)
    assert _is_within_window(now, days=7), "now should be within 7-day window"
    print(f"{PASS} recent date is within window")


def test_is_within_window_old():
    from datetime import timedelta
    old = datetime(2020, 1, 1, tzinfo=timezone.utc)
    assert not _is_within_window(old, days=7), "old date should be outside 7-day window"
    print(f"{PASS} old date (2020) is outside window")


def test_is_within_window_none():
    """None date should fail open (return True)."""
    assert _is_within_window(None, days=7), "None date should fail open"
    print(f"{PASS} None date fails open (included)")


def test_html_strip_in_content():
    """HTML in summary should be stripped."""
    entry = make_entry(
        published_parsed=time.gmtime(),
        link="https://example.com/html",
        title="HTML Test",
        summary="<p>Some <b>bold</b> text &amp; <a href='x'>link</a></p>",
    )
    result = _parse_entry(entry, "test")
    assert "<" not in result["content"], "HTML tags should be stripped"
    print(f"{PASS} HTML stripped from content: '{result['content'][:60]}'")


# ---------------------------------------------------------------------------
# Integration tests: hit real feeds and check dates parse
# ---------------------------------------------------------------------------

REAL_FEEDS = [
    ("arabianbusiness.com RSS",  "https://www.arabianbusiness.com/feed"),
    ("gulfbusiness.com RSS",     "https://gulfbusiness.com/feed/"),
    ("Google News (UAE invest)", "https://news.google.com/rss/search?q=UAE+investment+when:7d&hl=en-US&gl=US&ceid=US:en"),
    ("Reuters RSS",              "https://feeds.reuters.com/reuters/businessNews"),
]

def test_real_feed(label: str, url: str):
    print(f"\n  Fetching {label}...")
    articles = _fetch_rss(url, label, set(), days=30)  # 30-day window to catch more
    if not articles:
        print(f"  {FAIL} No articles returned (feed may be empty or unreachable)")
        return

    with_date = [a for a in articles if a["published_at"] is not None]
    without_date = [a for a in articles if a["published_at"] is None]

    print(f"  {PASS} {len(articles)} articles fetched: {len(with_date)} with date, {len(without_date)} without")

    if with_date:
        # Show range of dates
        dates = sorted(a["published_at"] for a in with_date)
        print(f"       oldest: {dates[0].isoformat()}")
        print(f"       newest: {dates[-1].isoformat()}")

        # Verify all parsed dates are timezone-aware
        naive = [a for a in with_date if a["published_at"].tzinfo is None]
        if naive:
            print(f"  {FAIL} {len(naive)} dates are timezone-naive (should be UTC-aware)")
        else:
            print(f"  {PASS} all dates are timezone-aware")

        # Verify none are in the future (>1 hour ahead)
        from datetime import timedelta
        now = datetime.now(timezone.utc)
        future = [a for a in with_date if a["published_at"] > now + timedelta(hours=1)]
        if future:
            print(f"  {FAIL} {len(future)} dates are in the future: {[a['published_at'].isoformat() for a in future]}")
        else:
            print(f"  {PASS} no dates in the future")

        # Show a sample
        sample = with_date[0]
        print(f"       sample: [{sample['published_at'].isoformat()}] {sample['title'][:60]}")
    else:
        print(f"  ⚠  no dates to validate (all articles missing pubDate)")


# ---------------------------------------------------------------------------
# Tavily date parsing (if API key available)
# ---------------------------------------------------------------------------

def test_tavily_dates():
    import os
    from dotenv import load_dotenv
    load_dotenv()
    key = os.getenv("TAVILY_API_KEY") or os.getenv("TAVILY_API_KEYS", "").split(",")[0].strip()
    if not key:
        print(f"\n  ⚠  TAVILY_API_KEY not set — skipping Tavily date test")
        return

    print(f"\n  Fetching Tavily (PIF investment acquisition stake)...")
    from services.fetcher import _fetch_tavily
    articles = _fetch_tavily("PIF investment acquisition stake", "tavily-test", 10, 30, set())

    if not articles:
        print(f"  {FAIL} No Tavily results returned")
        return

    with_date = [a for a in articles if a["published_at"] is not None]
    without_date = [a for a in articles if a["published_at"] is None]
    print(f"  {PASS} {len(articles)} articles: {len(with_date)} with date, {len(without_date)} without")

    if with_date:
        dates = sorted(a["published_at"] for a in with_date)
        print(f"       oldest: {dates[0].isoformat()}")
        print(f"       newest: {dates[-1].isoformat()}")
        naive = [a for a in with_date if a["published_at"].tzinfo is None]
        if naive:
            print(f"  {FAIL} {len(naive)} Tavily dates are timezone-naive")
        else:
            print(f"  {PASS} all Tavily dates are timezone-aware")


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 60)
    print("DATE PARSING UNIT TESTS")
    print("=" * 60)
    unit_tests = [
        test_standard_rfc2822,
        test_no_date,
        test_is_within_window_recent,
        test_is_within_window_old,
        test_is_within_window_none,
        test_html_strip_in_content,
    ]
    failed = 0
    for t in unit_tests:
        try:
            t()
        except AssertionError as e:
            print(f"{FAIL} {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"{FAIL} {t.__name__} crashed: {e}")
            failed += 1

    print(f"\n{'=' * 60}")
    print("INTEGRATION TESTS (live feeds)")
    print("=" * 60)
    for label, url in REAL_FEEDS:
        try:
            test_real_feed(label, url)
        except Exception as e:
            print(f"  {FAIL} {label} crashed: {e}")

    test_tavily_dates()

    print(f"\n{'=' * 60}")
    if failed:
        print(f"{FAIL} {failed} unit test(s) failed")
        sys.exit(1)
    else:
        print(f"{PASS} All unit tests passed")
