"""
Report generation via Claude.
Adapted from legacy/report.py — simplified for the new data model.
"""

import logging
import os
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

REPORT_MODEL = os.getenv("REPORT_MODEL", "claude-sonnet-4-5-20250514")
REPORT_BATCH_SIZE = 20  # articles per section batch


def _call_claude(prompt: str, max_tokens: int = 8192) -> str:
    from anthropic import Anthropic
    client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))
    response = client.messages.create(
        model=REPORT_MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


def _build_url_aliases(articles: List[Dict]):
    urls = list({a.get("url", "") for a in articles if a.get("url")})
    url_to_alias = {url: f"REF{i+1:03d}" for i, url in enumerate(urls)}
    alias_to_url = {v: k for k, v in url_to_alias.items()}
    return url_to_alias, alias_to_url


def _restore_urls(text: str, alias_to_url: Dict) -> str:
    for alias, url in alias_to_url.items():
        text = text.replace(alias, url)
    return text


def _format_article(a: Dict, url_to_alias: Dict) -> str:
    url = a.get("url", "")
    alias = url_to_alias.get(url, url)
    pub = a.get("published_at", "")
    if hasattr(pub, "isoformat"):
        pub = pub.isoformat()[:10]
    score = a.get("score")
    score_str = f"{score:.2f}" if score is not None else "N/A"
    reasoning = a.get("score_reasoning", "")
    content = a.get("content", "")[:800]
    return (
        f"**Title:** {a.get('title', '')}\n"
        f"**URL:** {alias}\n"
        f"**Date:** {pub}\n"
        f"**Score:** {score_str}" + (f" — {reasoning}" if reasoning else "") + "\n"
        f"**Content:** {content}"
    )


def _write_section_batch(
    articles: List[Dict], report_date: str, url_to_alias: Dict, alias_to_url: Dict
) -> str:
    entries = "\n\n---\n\n".join(_format_article(a, url_to_alias) for a in articles)
    prompt = f"""You are writing a section of an intelligence report for the period ending {report_date}.

Write each story as a bullet point:
- One or two sentences on what happened and who the key actors are.
- A "**Note:**" sentence on why it matters.
- End with inline source citation(s): ([Source Name](URL), DD Mon YYYY).
- If multiple articles cover the same event, consolidate into one bullet.
- Escape dollar signs as \\$ (e.g. \\$3bn).
- Output only the bullets, no section header or preamble.

Articles:
{entries}"""
    return _restore_urls(_call_claude(prompt, max_tokens=4096), alias_to_url)


def _write_summary(section_text: str, report_date: str, article_count: int) -> str:
    prompt = f"""You have read an intelligence report for the period ending {report_date} covering {article_count} articles.

Based on the content below, write exactly:
1. A markdown H1: "# Intelligence Report — {report_date}"
2. A "## Executive Summary" section with 3–5 bullet points covering the most significant developments.

Return ONLY the H1 and the Executive Summary — nothing else.

Report content:
{section_text[:6000]}"""
    return _call_claude(prompt, max_tokens=1024)


def _group_by_tags(articles: List[Dict]) -> Dict[str, List[Dict]]:
    """Group articles by their first assigned tag. Untagged go to 'General'."""
    groups: Dict[str, List[Dict]] = {}
    for a in articles:
        tags = a.get("article_tags") or []
        tag = tags[0] if tags else "General"
        groups.setdefault(tag, []).append(a)
    return groups


def generate_report(articles: List[Dict], days_back: int = 7) -> str:
    """
    Generate a markdown intelligence report from the provided articles.
    articles: list of dicts with keys title, url, content, score, score_reasoning,
              published_at, article_tags.
    """
    report_date = datetime.now(timezone.utc).date().isoformat()

    if not articles:
        return f"# Intelligence Report — {report_date}\n\nNo articles found for the selected {days_back}-day period."

    # Split by score: 4-5 = main, 3 = appendix, 1-2 = excluded
    main_articles = [a for a in articles if (a.get("score") or 0) >= 4]
    appendix_articles = [a for a in articles if (a.get("score") or 0) == 3]
    excluded = len(articles) - len(main_articles) - len(appendix_articles)

    logger.info(
        f"Reporter: {len(main_articles)} main (4-5), {len(appendix_articles)} appendix (3), "
        f"{excluded} excluded (1-2) — period ending {report_date}"
    )

    if not main_articles and not appendix_articles:
        return (
            f"# Intelligence Report — {report_date}\n\n"
            f"No articles scored 3 or above in the selected {days_back}-day period."
        )

    url_to_alias, alias_to_url = _build_url_aliases(main_articles + appendix_articles)

    # Detect whether tags are in use
    has_tags = any(a.get("article_tags") for a in main_articles + appendix_articles)

    # ---- Main sections (score 4-5) ----------------------------------------
    section_parts = []

    if has_tags:
        tag_groups = _group_by_tags(main_articles)
        # Preserve tag order: tagged groups first (sorted), then General last
        ordered_tags = sorted(t for t in tag_groups if t != "General")
        if "General" in tag_groups:
            ordered_tags.append("General")

        for tag in ordered_tags:
            group = sorted(tag_groups[tag], key=lambda a: a.get("score") or 0, reverse=True)
            tag_parts = []
            batches = [group[i : i + REPORT_BATCH_SIZE] for i in range(0, len(group), REPORT_BATCH_SIZE)]
            for i, batch in enumerate(batches):
                logger.info(f"Reporter: [{tag}] batch {i+1}/{len(batches)} ({len(batch)} articles)")
                try:
                    tag_parts.append(_write_section_batch(batch, report_date, url_to_alias, alias_to_url))
                except Exception as e:
                    logger.error(f"Report section [{tag}] batch {i+1} failed: {e}")
                    tag_parts.append(f"*Section generation failed: {e}*")
            section_parts.append(f"## {tag}\n\n" + "\n\n".join(tag_parts))
    else:
        sorted_main = sorted(main_articles, key=lambda a: a.get("score") or 0, reverse=True)
        batches = [sorted_main[i : i + REPORT_BATCH_SIZE] for i in range(0, len(sorted_main), REPORT_BATCH_SIZE)]
        for i, batch in enumerate(batches):
            logger.info(f"Reporter: main batch {i+1}/{len(batches)} ({len(batch)} articles)")
            try:
                section_parts.append(_write_section_batch(batch, report_date, url_to_alias, alias_to_url))
            except Exception as e:
                logger.error(f"Report section batch {i+1} failed: {e}")
                section_parts.append(f"*Section generation failed: {e}*")

    full_section = "\n\n".join(section_parts)

    try:
        header_and_summary = _write_summary(full_section, report_date, len(main_articles))
    except Exception as e:
        logger.error(f"Executive summary generation failed: {e}")
        header_and_summary = f"# Intelligence Report — {report_date}\n\n*Summary generation failed: {e}*"

    # ---- Deterministic appendix (score 3) — no AI call ---------------------
    appendix = ""
    if appendix_articles:
        if has_tags:
            appendix_groups = _group_by_tags(appendix_articles)
            ordered_app_tags = sorted(t for t in appendix_groups if t != "General")
            if "General" in appendix_groups:
                ordered_app_tags.append("General")

            appendix_lines = ["## Appendix — Moderate Signals (Score 3)", ""]
            for tag in ordered_app_tags:
                appendix_lines.append(f"### {tag}", )
                appendix_lines.append("")
                for a in sorted(appendix_groups[tag], key=lambda x: x.get("published_at") or "", reverse=True):
                    appendix_lines.append(_appendix_line(a))
                appendix_lines.append("")
        else:
            appendix_lines = ["## Appendix — Moderate Signals (Score 3)", ""]
            for a in sorted(appendix_articles, key=lambda x: x.get("published_at") or "", reverse=True):
                appendix_lines.append(_appendix_line(a))
        appendix = "\n".join(appendix_lines)

    parts = [header_and_summary]
    if full_section:
        if has_tags:
            parts.append(f"## Intelligence Briefing\n\n{full_section}")
        else:
            parts.append(f"## Intelligence Briefing\n\n{full_section}")
    if appendix:
        parts.append(appendix)

    report_md = "\n\n".join(parts)
    logger.info("Reporter: report generation complete")
    return report_md


def _appendix_line(a: Dict) -> str:
    url = a.get("url", "")
    title = a.get("title", "Untitled")
    pub = a.get("published_at", "")
    if hasattr(pub, "isoformat"):
        pub = pub.isoformat()[:10]
    reasoning = a.get("score_reasoning", "")
    link = f"[{title}]({url})" if url else title
    date_str = f" ({pub})" if pub else ""
    return f"- {link}{date_str}" + (f" — {reasoning}" if reasoning else "")
