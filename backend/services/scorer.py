"""
LLM batch scoring via Claude.
Adapted from legacy/filter.py _score_batch / _build_scoring_prompt.
"""

import json
import logging
import os
import re
from typing import Dict, List

logger = logging.getLogger(__name__)

SCORING_MODEL = os.getenv("SCORING_MODEL", "claude-sonnet-4-5-20250514")


def _build_url_aliases(articles: List[Dict]):
    url_to_alias = {a["url"]: f"REF{i+1:03d}" for i, a in enumerate(articles)}
    alias_to_url = {v: k for k, v in url_to_alias.items()}
    return url_to_alias, alias_to_url


def _score_batch(
    batch: List[Dict], llm_prompt: str, client, tags: List[str] = []
) -> List[Dict]:
    """Score one batch of articles via a single Claude call."""
    url_to_alias, alias_to_url = _build_url_aliases(batch)

    articles_payload = json.dumps(
        [
            {
                "url": url_to_alias.get(a["url"], a["url"]),
                "title": a.get("title", ""),
                "snippet": a.get("content", "")[:300],
            }
            for a in batch
        ],
        indent=2,
    )

    tag_instruction = ""
    tag_format = ""
    if tags:
        tag_list = ", ".join(f'"{t}"' for t in tags)
        tag_instruction = (
            f"\n\nFor articles scoring 3 or above, also assign one or more tags from this list: [{tag_list}]. "
            "Only use tags from the provided list. Assign the tag(s) that best describe the article's topic."
        )
        tag_format = ', "tags": ["Tag1"]'

    prompt = f"""{llm_prompt}{tag_instruction}

Return ONLY a valid JSON array — no explanation, no markdown — one object per article in the same order:
[{{"url": "...", "score": 4, "reasoning": "one sentence max"{tag_format}}}]

Score must be an integer from 1 to 5. For articles scoring 1 or 2, omit the tags field or use an empty array.

Articles:
{articles_payload}"""

    response = client.messages.create(
        model=SCORING_MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    text = response.content[0].text.strip()
    # Strip markdown fences if present
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()

    results = json.loads(text)

    # Map alias URLs back to real URLs
    score_map = {
        alias_to_url.get(r["url"], r["url"]): r
        for r in results
        if isinstance(r, dict) and "url" in r
    }

    for article in batch:
        scored = score_map.get(article["url"], {})
        raw_score = scored.get("score")
        if raw_score is not None:
            try:
                article["score"] = float(int(round(float(raw_score))))  # clamp to integer 1-5
                article["score"] = max(1.0, min(5.0, article["score"]))
            except (TypeError, ValueError):
                article["score"] = None
        else:
            article["score"] = None
        article["score_reasoning"] = scored.get("reasoning", "")
        article["passed_llm"] = article["score"] is not None
        # Only keep tags for articles scoring 3+
        raw_tags = scored.get("tags", [])
        if isinstance(raw_tags, list) and (article["score"] or 0) >= 3:
            article["article_tags"] = [t for t in raw_tags if t in tags] if tags else raw_tags
        else:
            article["article_tags"] = []

    return batch


def score_articles(
    articles: List[Dict], llm_prompt: str, batch_size: int = 10, tags: List[str] = []
) -> List[Dict]:
    """
    Score all articles in batches using the configured LLM prompt.
    Mutates articles in place, adding score, score_reasoning, passed_llm.
    """
    if not articles:
        return articles

    if not llm_prompt.strip():
        logger.info("Scorer: no LLM prompt configured — skipping scoring")
        for a in articles:
            a.setdefault("score", None)
            a.setdefault("score_reasoning", "")
            a.setdefault("passed_llm", None)
            a.setdefault("article_tags", [])
        return articles

    from anthropic import Anthropic
    client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

    batches = [articles[i : i + batch_size] for i in range(0, len(articles), batch_size)]
    all_scored = []

    for i, batch in enumerate(batches):
        logger.info(f"Scorer: batch {i+1}/{len(batches)} ({len(batch)} articles)")
        try:
            all_scored.extend(_score_batch(batch, llm_prompt, client, tags=tags))
        except Exception as e:
            logger.error(f"Scoring batch {i+1} failed: {e}")
            for a in batch:
                a["score"] = None
                a["score_reasoning"] = f"Scoring error: {e}"
                a["passed_llm"] = None
                a["article_tags"] = []
            all_scored.extend(batch)

    logger.info(f"Scorer: {len(all_scored)} articles scored")
    return all_scored
