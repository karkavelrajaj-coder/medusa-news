"""Semantic filtering, deduplication, and AI analysis for Medusa News."""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Any

from src.models import Article

POSITIVE_TERMS = (
    "récompensé",
    "récompense",
    "inauguration",
    "inauguré",
    "succès",
    "investissement",
    "investir",
    "soutien",
    "soutient",
    "hausse",
    "record",
    "labellisé",
    "fiers",
    "fier",
    "lancement",
    "modernisation",
    "valorisation",
    "partenariat",
    "attractivité",
    "progrès",
    "réussite",
    "award",
    "growth",
    "success",
    "launch",
    "innovation",
)

NEGATIVE_TERMS = (
    "polémique",
    "blocage",
    "bloquant",
    "critique",
    "baisse",
    "grève",
    "incendie",
    "plainte",
    "fraude",
    "opposition",
    "crise",
    "retard",
    "gabegie",
    "détruites",
    "détruit",
    "pillage",
    "perquisition",
    "écarté",
    "scandale",
    "menace",
    "fermeture",
    "difficultés",
    "strike",
    "crisis",
    "lawsuit",
    "scandal",
)

POLEMIC_TERMS = (
    "polémique",
    "scandale",
    "fraude",
    "perquisition",
    "plainte",
    "grève",
    "gabegie",
    "pillage",
)


def _normalize_text(text: str) -> str:
    """Lowercase and strip punctuation/extra spaces for similarity comparison."""
    cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _heuristic_sentiment(text_blob: str) -> tuple[str, bool]:
    """Classify Positif / Neutre / Négatif and polemic flag using FR/EN press terms."""
    lower = (text_blob or "").lower()
    pos_hits = sum(1 for term in POSITIVE_TERMS if term in lower)
    neg_hits = sum(1 for term in NEGATIVE_TERMS if term in lower)
    is_polemic = any(term in lower for term in POLEMIC_TERMS)

    if neg_hits > pos_hits:
        return "Négatif", is_polemic
    if pos_hits > neg_hits:
        return "Positif", is_polemic
    return "Neutre", is_polemic


def deduplicate_articles(
    articles: list[Article],
    title_threshold: float = 0.82,
) -> tuple[list[Article], int]:
    """Remove duplicate or syndicated articles, keeping the richest copy."""
    unique: list[Article] = []
    removed = 0

    for candidate in articles:
        cand_title = _normalize_text(candidate.title)
        cand_body = _normalize_text((candidate.full_text or candidate.summary_snippet)[:400])
        is_dup = False

        for idx, existing in enumerate(unique):
            ex_title = _normalize_text(existing.title)
            title_sim = SequenceMatcher(None, cand_title, ex_title).ratio()

            body_sim = 0.0
            if cand_body and existing.full_text:
                ex_body = _normalize_text(existing.full_text[:400])
                body_sim = SequenceMatcher(None, cand_body, ex_body).ratio()

            if title_sim >= title_threshold or body_sim >= 0.85:
                is_dup = True
                removed += 1
                existing_len = len(existing.full_text or existing.summary_snippet)
                cand_len = len(candidate.full_text or candidate.summary_snippet)
                if (existing.paywalled and not candidate.paywalled) or (cand_len > existing_len + 150):
                    unique[idx] = candidate
                break

        if not is_dup:
            unique.append(candidate)

    return unique, removed


def match_keywords(article: Article, keywords: list[str]) -> list[str]:
    """Return list of unique configured keywords found in title, snippet, or full text."""
    haystack = f"{article.title} {article.summary_snippet} {article.full_text}".lower()
    seen: set[str] = set()
    matched: list[str] = []
    for kw in keywords:
        low = kw.lower().strip()
        if not low or low in seen:
            continue
        words = [w for w in re.split(r"\s+", low) if len(w) >= 3]
        if low in haystack or (len(words) > 1 and all(w in haystack for w in words)):
            seen.add(low)
            matched.append(kw)
    return matched


def _heuristic_analyze(article: Article, client_cfg: dict[str, Any]) -> Article:
    """Zero-API fallback for relevance scoring, sectioning, sentiment, and summarization."""
    keywords = client_cfg.get("keywords", [])
    sections = client_cfg.get("sections", ["Actualités"])
    excludes = client_cfg.get("exclude_patterns", [])

    matched = match_keywords(article, keywords)
    article.matched_keywords = matched

    text_blob = (article.full_text or article.summary_snippet or "").strip()
    lower_blob = f"{article.title} {text_blob}".lower()

    excluded = any(pat.lower() in lower_blob for pat in excludes) if excludes else False

    if matched:
        score = min(1.0, 0.45 + 0.15 * len(matched))
    else:
        score = 0.25

    if excluded:
        score = min(score, 0.2)

    article.relevance_score = round(score, 2)
    article.is_selected = score >= 0.40

    best_section = sections[0] if sections else "Général"
    best_hits = 0
    for sec in sections:
        sec_words = [w for w in _normalize_text(sec).split() if len(w) > 3]
        hits = sum(1 for w in sec_words if w in lower_blob)
        if hits > best_hits:
            best_hits = hits
            best_section = sec
    article.section = best_section

    if text_blob:
        sentences = re.split(r"(?<=[.!?])\s+", text_blob)
        summary = " ".join(sentences[:3]).strip()
        article.ai_summary = summary[:420] + ("..." if len(summary) > 420 else "")
    else:
        article.ai_summary = article.title

    sentiment, is_polemic = _heuristic_sentiment(f"{article.title} {text_blob[:1200]}")
    article.sentiment = sentiment
    article.is_polemic = is_polemic
    return article


def _build_batch_llm_prompt(batch: list[Article], client_cfg: dict[str, Any]) -> str:
    """Build structured JSON-array analysis prompt for a batch of articles."""
    sections = client_cfg.get("sections", [])
    keywords = client_cfg.get("keywords", [])
    excludes = client_cfg.get("exclude_patterns", [])
    lang_label = "French" if client_cfg.get("language", "fr") == "fr" else "English"

    items_payload = [
        {
            "id": art.id,
            "title": art.title,
            "source": art.source,
            "published": art.published_at,
            "content": (art.full_text or art.summary_snippet or art.title)[:1800],
        }
        for art in batch
    ]

    return f"""You are a senior media-monitoring analyst for "{client_cfg.get('name', 'Client')}".
Analyze the following {len(batch)} articles and return ONLY a valid JSON array (no markdown fences, no commentary).
Each element in the array MUST correspond to an input article and contain these exact keys:
- "id": string (exact matching id from input)
- "relevance_score": float between 0.0 and 1.0 (1.0 = directly about the client/target topics; <0.4 = off-topic or excluded)
- "section": string, MUST be one of {json.dumps(sections, ensure_ascii=False)}
- "sentiment": string, MUST be one of ["Positif", "Neutre", "Négatif"]
- "is_polemic": boolean (true if controversy, scandal, strike, or polemic requiring human review)
- "cluster_topic": short 2-4 word topic label to group related articles
- "ai_summary": concise 3-4 line factual summary written in {lang_label}

Target keywords: {json.dumps(keywords, ensure_ascii=False)}
Exclude rules: {json.dumps(excludes, ensure_ascii=False)}

Articles:
{json.dumps(items_payload, ensure_ascii=False)}
"""


def _parse_llm_json_list(raw_text: str) -> list[dict[str, Any]]:
    """Extract a JSON array from LLM response text safely."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, list) else [parsed]
    except Exception:
        match = re.search(r"\[.*\]", cleaned, flags=re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, list) else [parsed]
        raise


def _call_gemini(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> str:
    """Call Google Gemini API using google-genai SDK."""
    from google import genai

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(model=model, contents=prompt)
    return response.text or ""


def _call_groq(prompt: str, api_key: str, model: str = "llama-3.3-70b-versatile") -> str:
    """Call Groq API using groq SDK."""
    from groq import Groq

    client = Groq(api_key=api_key)
    chat = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    return chat.choices[0].message.content or ""


def analyze_articles(
    articles: list[Article],
    client_cfg: dict[str, Any],
    provider: str = "heuristic",
    api_key: str = "",
    min_relevance: float = 0.40,
    batch_size: int = 6,
) -> tuple[list[Article], dict[str, Any]]:
    """Deduplicate, score, classify, and summarize articles (batched LLM + safe heuristic fallback)."""
    deduped, removed_dups = deduplicate_articles(articles)
    sections = client_cfg.get("sections", ["Actualités"])
    keywords = client_cfg.get("keywords", [])

    for art in deduped:
        art.matched_keywords = match_keywords(art, keywords)

    analyzed: list[Article] = []
    ai_errors = 0

    if provider in ("gemini", "groq") and api_key:
        for i in range(0, len(deduped), batch_size):
            batch = deduped[i : i + batch_size]
            try:
                prompt = _build_batch_llm_prompt(batch, client_cfg)
                raw = _call_gemini(prompt, api_key) if provider == "gemini" else _call_groq(prompt, api_key)
                results = _parse_llm_json_list(raw)
                by_id = {str(item.get("id", "")): item for item in results if isinstance(item, dict)}

                for art in batch:
                    data = by_id.get(art.id)
                    if not data:
                        analyzed.append(_heuristic_analyze(art, client_cfg))
                        continue
                    art.relevance_score = round(float(data.get("relevance_score", 0.5)), 2)
                    sec = data.get("section", "")
                    art.section = sec if sec in sections else (sections[0] if sections else "Général")
                    sent = data.get("sentiment", "Neutre")
                    art.sentiment = sent if sent in ("Positif", "Neutre", "Négatif") else "Neutre"
                    art.is_polemic = bool(data.get("is_polemic", False))
                    art.cluster_id = str(data.get("cluster_topic", "")).strip()
                    art.ai_summary = str(data.get("ai_summary", "")).strip() or art.summary_snippet
                    art.is_selected = art.relevance_score >= min_relevance
                    analyzed.append(art)
            except Exception:
                ai_errors += 1
                for art in batch:
                    analyzed.append(_heuristic_analyze(art, client_cfg))
    else:
        for art in deduped:
            analyzed.append(_heuristic_analyze(art, client_cfg))

    section_rank = {sec: i for i, sec in enumerate(sections)}
    analyzed.sort(
        key=lambda a: (
            not a.is_selected,
            section_rank.get(a.section, 999),
            a.cluster_id or "zzz",
            -a.relevance_score,
        )
    )

    stats = {
        "input_count": len(articles),
        "duplicates_removed": removed_dups,
        "after_dedup": len(deduped),
        "selected_count": sum(1 for a in analyzed if a.is_selected),
        "polemic_count": sum(1 for a in analyzed if a.is_polemic),
        "ai_errors": ai_errors,
    }
    return analyzed, stats


def generate_editorial_summary(
    articles: list[Article],
    client_cfg: dict[str, Any],
    provider: str = "heuristic",
    api_key: str = "",
) -> str:
    """Generate a short editorial intro summarizing the selected articles."""
    selected = [a for a in articles if a.is_selected]
    lang = client_cfg.get("language", "fr")

    if not selected:
        return (
            "Aucun article pertinent sélectionné pour cette édition."
            if lang == "fr"
            else "No relevant articles selected for this edition."
        )

    if provider in ("gemini", "groq") and api_key:
        try:
            headlines = "\n".join(f"- [{a.section}] {a.title} ({a.source})" for a in selected[:15])
            lang_label = "French" if lang == "fr" else "English"
            prompt = (
                f"Write a crisp 3-sentence editorial introduction in {lang_label} for the "
                f'"{client_cfg.get("name")}" press digest based on these headlines:\n{headlines}'
            )
            raw = _call_gemini(prompt, api_key) if provider == "gemini" else _call_groq(prompt, api_key)
            if raw.strip():
                return raw.strip()
        except Exception:
            pass

    if lang == "fr":
        return (
            f"Cette édition rassemble {len(selected)} article(s) sélectionné(s) pour "
            f"{client_cfg.get('name')}, couvrant les principales actualités et retombées médias de la période."
        )
    return (
        f"This edition brings together {len(selected)} selected article(s) for "
        f"{client_cfg.get('name')}, highlighting key news and media coverage for this period."
    )
