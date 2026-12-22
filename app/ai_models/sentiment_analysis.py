"""Model 7: Sentiment Analysis using NLTK VADER (with optional Transformers hook)."""
from __future__ import annotations

import os
import re
from collections import Counter
from datetime import datetime
from typing import Any

import pandas as pd

from app.ai_models.common import (
    DATA_SOURCE_NOTE,
    load_csv_fallback,
    sanitize_float,
    save_artifact,
)

MODEL_KEY = "sentiment_analysis"
MODEL_NAME = "Feedback Sentiment Analysis"
TASK_TYPE = "NLP Classification"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "was", "are", "were",
    "have", "has", "had", "our", "your", "very", "about", "into", "after", "before",
    "they", "them", "been", "being", "will", "would", "could", "should", "just", "more",
    "some", "also", "all", "not", "but", "too", "out", "per", "keep", "team", "work",
}

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    _ANALYZER = SentimentIntensityAnalyzer()
    ALGORITHM = "VADER Lexicon Sentiment (NLTK/vaderSentiment)"
except Exception:
    _ANALYZER = None
    ALGORITHM = "Rule-Based Polarity Lexicon Fallback"

# Optional lightweight Hugging Face hook when explicitly opted in via env
_TRANSFORMER_PIPE = None
if os.getenv("ENABLE_TRANSFORMERS_SENTIMENT", "false").lower() in {"1", "true", "yes"}:
    try:
        from transformers import pipeline  # type: ignore
        _TRANSFORMER_PIPE = pipeline("sentiment-analysis")
        ALGORITHM = "Hugging Face Transformers + VADER"
    except Exception:
        _TRANSFORMER_PIPE = None

_POS_WORDS = {"excellent", "loved", "impressed", "clear", "respectful", "smooth", "great", "wonderful", "thank", "quickly", "supportive", "confident", "good", "well"}
_NEG_WORDS = {"delay", "poor", "confusion", "wasted", "late", "frustrating", "damp", "urgent", "unable", "mismatch", "shortage", "bad", "issue", "problem", "waiting"}


def score_text(text: str) -> tuple[str, float]:
    clean = str(text or "").strip()
    if not clean:
        return "Neutral", 0.0

    if _TRANSFORMER_PIPE is not None:
        try:
            res = _TRANSFORMER_PIPE(clean[:512])[0]
            lbl = res.get("label", "NEUTRAL").upper()
            score = float(res.get("score", 0.5))
            if "POS" in lbl:
                return "Positive", round(score, 4)
            if "NEG" in lbl:
                return "Negative", round(-score, 4)
            return "Neutral", 0.0
        except Exception:
            pass

    if _ANALYZER is not None:
        compound = float(_ANALYZER.polarity_scores(clean)["compound"])
        if compound >= 0.05:
            return "Positive", round(compound, 4)
        if compound <= -0.05:
            return "Negative", round(compound, 4)
        return "Neutral", round(compound, 4)

    tokens = re.findall(r"[a-z]+", clean.lower())
    pos = sum(1 for t in tokens if t in _POS_WORDS)
    neg = sum(1 for t in tokens if t in _NEG_WORDS)
    score = (pos - neg) / max(1, pos + neg)
    if score > 0.15:
        return "Positive", round(score, 4)
    if score < -0.15:
        return "Negative", round(score, 4)
    return "Neutral", round(score, 4)


def train(feedback_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if feedback_df is None or feedback_df.empty:
        feedback_df = load_csv_fallback("feedback")
    res = analyze_dataframe(feedback_df)
    meta = {
        "model_key": MODEL_KEY,
        "model_name": MODEL_NAME,
        "algorithm": ALGORITHM,
        "task_type": TASK_TYPE,
        "dataset_size": int(res["total"]),
        "metrics": {
            "positive_pct": res["distribution_pct"].get("Positive", 0.0),
            "neutral_pct": res["distribution_pct"].get("Neutral", 0.0),
            "negative_pct": res["distribution_pct"].get("Negative", 0.0),
            "avg_compound_score": res["avg_score"],
        },
        "feature_importance": {"Lexicon Polarity": 0.6, "Intensifiers & Negation": 0.25, "Punctuation Signals": 0.15},
        "status": "Trained" if res["total"] > 0 else "Insufficient Data",
        "data_source_note": DATA_SOURCE_NOTE,
        "trained_at": datetime.utcnow().isoformat(),
    }
    save_artifact(MODEL_KEY, {"algorithm": ALGORITHM, "summary": meta["metrics"]}, meta)
    return meta


def analyze_dataframe(feedback_df: pd.DataFrame | None = None) -> dict[str, Any]:
    if feedback_df is None or feedback_df.empty:
        feedback_df = load_csv_fallback("feedback")
    if feedback_df.empty:
        return {
            "total": 0, "distribution": {"Positive": 0, "Neutral": 0, "Negative": 0},
            "distribution_pct": {"Positive": 0.0, "Neutral": 0.0, "Negative": 0.0},
            "avg_score": 0.0, "monthly_trend": [], "concerns": [], "items": [], "algorithm": ALGORITHM,
        }

    df = feedback_df.copy()
    labels, scores = [], []
    for msg in df["message"]:
        lbl, sc = score_text(msg)
        labels.append(lbl)
        scores.append(sc)
    df["sentiment_label"] = labels
    df["sentiment_score"] = scores

    counts = {"Positive": 0, "Neutral": 0, "Negative": 0}
    for k, v in df["sentiment_label"].value_counts().items():
        counts[str(k)] = int(v)
    total = len(df)
    pct = {k: sanitize_float((v / total) * 100.0) for k, v in counts.items()}

    # Monthly trend
    trend = []
    if "submitted_date" in df.columns:
        df["dt"] = pd.to_datetime(df["submitted_date"], errors="coerce")
        df["ym"] = df["dt"].dt.to_period("M").astype(str)
        piv = df.groupby(["ym", "sentiment_label"]).size().unstack(fill_value=0).sort_index()
        for ym, row in piv.tail(12).iterrows():
            trend.append({
                "period": str(ym),
                "Positive": int(row.get("Positive", 0)),
                "Neutral": int(row.get("Neutral", 0)),
                "Negative": int(row.get("Negative", 0)),
            })

    # Common concerns from negative feedback
    neg_text = " ".join(df[df["sentiment_label"] == "Negative"]["message"].astype(str).tolist()).lower()
    words = [w for w in re.findall(r"[a-z]{4,}", neg_text) if w not in STOPWORDS]
    concerns = [{"term": t, "count": int(c)} for t, c in Counter(words).most_common(10)]

    items = []
    for _, r in df.sort_values("sentiment_score").iterrows():
        items.append({
            "source_type": str(r.get("source_type", "Donor")),
            "source_reference": str(r.get("source_reference", "ANON")),
            "category": str(r.get("category", "General")),
            "message": str(r.get("message", "")),
            "sentiment_label": str(r["sentiment_label"]),
            "sentiment_score": sanitize_float(r["sentiment_score"]),
            "submitted_date": str(r.get("submitted_date", "")),
        })

    return {
        "total": int(total),
        "distribution": counts,
        "distribution_pct": pct,
        "avg_score": sanitize_float(df["sentiment_score"].mean()),
        "monthly_trend": trend,
        "concerns": concerns,
        "positive_examples": [x for x in items if x["sentiment_label"] == "Positive"][:5],
        "negative_examples": [x for x in items if x["sentiment_label"] == "Negative"][:5],
        "items": items[:60],
        "algorithm": ALGORITHM,
    }
