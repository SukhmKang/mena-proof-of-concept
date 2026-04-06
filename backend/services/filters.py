"""
Keyword and semantic filtering.
Adapted from legacy/filter.py pre-filter logic.
"""

import logging
import os
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)


def apply_keyword_filter(
    articles: List[Dict], keywords: List[str]
) -> Tuple[List[Dict], List[Dict]]:
    """
    Disjunctive keyword filter: passes if the article text contains ANY keyword.
    Returns (passed, failed).
    """
    if not keywords:
        return articles, []

    kw_lower = [k.lower() for k in keywords if k.strip()]
    passed, failed = [], []
    for a in articles:
        text = (a.get("title", "") + " " + a.get("content", "")[:500]).lower()
        if any(kw in text for kw in kw_lower):
            passed.append(a)
        else:
            failed.append(a)

    logger.info(
        f"Keyword filter: {len(passed)} passed, {len(failed)} failed "
        f"({len(keywords)} keywords)"
    )
    return passed, failed


def apply_semantic_filter(
    articles: List[Dict], semantic_filters: List[Dict]
) -> Tuple[List[Dict], List[Dict]]:
    """
    Semantic filter using OpenAI text-embedding-3-small.
    semantic_filters: list of {term: str, threshold: float}
    Disjunctive: passes if cosine similarity to ANY term >= its threshold.
    Returns (passed, failed).
    """
    if not semantic_filters:
        return articles, []

    try:
        import numpy as np
        from openai import OpenAI

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))

        article_texts = [
            (a.get("title", "") + " " + a.get("content", "")[:500])[:2000]
            for a in articles
        ]
        filter_terms = [sf["term"] for sf in semantic_filters]
        filter_thresholds = [float(sf["threshold"]) for sf in semantic_filters]

        all_texts = article_texts + filter_terms

        # Embed in batches of 100
        all_embeddings = []
        for i in range(0, len(all_texts), 100):
            resp = client.embeddings.create(
                model="text-embedding-3-small",
                input=all_texts[i : i + 100],
            )
            all_embeddings.extend([e.embedding for e in resp.data])

        n = len(articles)
        article_emb = np.array(all_embeddings[:n], dtype=np.float32)
        term_emb = np.array(all_embeddings[n:], dtype=np.float32)

        # Normalise for cosine similarity
        article_emb /= np.linalg.norm(article_emb, axis=1, keepdims=True) + 1e-9
        term_emb /= np.linalg.norm(term_emb, axis=1, keepdims=True) + 1e-9

        # similarities[i, j] = cosine sim of article i to term j
        similarities = article_emb @ term_emb.T  # [n_articles, n_terms]

        passed, failed = [], []
        for i, article in enumerate(articles):
            passes = any(
                similarities[i, j] >= filter_thresholds[j]
                for j in range(len(filter_terms))
            )
            (passed if passes else failed).append(article)

        logger.info(
            f"Semantic filter: {len(passed)} passed, {len(failed)} failed "
            f"({len(filter_terms)} terms)"
        )
        return passed, failed

    except Exception as e:
        logger.error(f"Semantic filtering failed: {e} — passing all articles through")
        return articles, []
