"""
LLM-assisted generation of feeds, keywords, and semantic filter terms.
"""

import json
import logging
import os
from typing import Literal

from openai import OpenAI
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/generate", tags=["generate"])
logger = logging.getLogger(__name__)

GENERATE_MODEL = os.getenv("GENERATE_MODEL", "gpt-5.2")


def _call_openai(system: str, user: str) -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
    response = client.chat.completions.create(
        model=GENERATE_MODEL,
        response_format={"type": "json_object"},
        max_completion_tokens=8096,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise ValueError(f"Model returned empty response — response may have been truncated (finish_reason={response.choices[0].finish_reason})")
    return text


class GenerateRequest(BaseModel):
    prompt: str
    type: Literal["feeds", "keywords", "semantic_filters"]


@router.post("/")
def generate(body: GenerateRequest):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=500, detail="OPENAI_API_KEY not set")

    if body.type == "feeds":
        system = (
            "You are helping configure a news intelligence feed system. "
            "Return valid JSON only — a single object with a 'results' key containing an array. "
            "Follow the user's instructions exactly. Do not add, remove, or change feed types unless explicitly told to."
        )
        user = f"""Convert the following into feed config objects exactly as described. Do not invent feeds or change types.

{body.prompt}

Each item must be a JSON object with:
- "name": short descriptive label (derive from the query text)
- "type": exactly the feed type the user specified
- "config": the appropriate config for that type:
  - rss → {{"url": "..."}}
  - google_news → {{"query": "...", "site": "domain.com (optional)"}}
  - tavily → {{"query": "...", "max_results": 10}}
  - nitter → {{"username": "..."}} for a user timeline, OR {{"search": "..."}} for a search query

Return ONLY what was asked for. If the user says "tavily queries", every result must have type "tavily". If the user says "nitter", every result must have type "nitter". Do not mix types unless explicitly asked.

Return: {{"results": [{{"name": "...", "type": "...", "config": {{...}}}}]}}"""

    elif body.type == "keywords":
        system = (
            "You are helping configure keyword filters for a news intelligence system. "
            "Return valid JSON only — a single object with a 'results' key containing an array of strings. "
            "Follow the user's instructions exactly. Do not add keywords beyond what was asked for, "
            "and do not change the meaning, scope, or focus of the request."
        )
        user = f"""Generate keyword filters exactly as described below. Do not expand the scope or add unrelated terms.

User instruction: {body.prompt}

Rules:
- Single words or short phrases (2-3 words max)
- Include obvious abbreviations and alternate spellings of terms the user mentioned (e.g. "UAE" if user said "United Arab Emirates")
- Do NOT add keywords for topics the user did not mention
- An article passes if its title+content contains ANY keyword (case-insensitive)

Return: {{"results": ["keyword1", "keyword2", ...]}}"""

    elif body.type == "semantic_filters":
        system = (
            "You are helping configure semantic similarity filters for a news intelligence system. "
            "Return valid JSON only — a single object with a 'results' key containing an array."
        )
        user = f"""The user wants to track: {body.prompt}

Generate 3-8 semantic search terms. Articles are embedded with OpenAI text-embedding-3-small and compared via cosine similarity. Passes if similarity to ANY term meets its threshold.
- threshold 0.60-0.72 for broad/conceptual terms
- threshold 0.73-0.85 for specific/narrow terms

Return: {{"results": [{{"term": "...", "threshold": 0.72}}]}}"""

    raw = ""
    try:
        raw = _call_openai(system, user)
        parsed = json.loads(raw)
        result = parsed.get("results", parsed)
        return {"type": body.type, "results": result}
    except json.JSONDecodeError as e:
        logger.error(f"Generate JSON parse failed: {e}\nRaw response: {raw}")
        raise HTTPException(status_code=500, detail=f"LLM returned invalid JSON: {e}\nRaw: {raw[:300]}")
    except Exception as e:
        logger.error(f"Generate failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
