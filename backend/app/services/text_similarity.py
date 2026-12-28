"""Lightweight zero-cost multilingual (English & Telugu) tokenization and TF-IDF similarity utilities."""

from collections import Counter
import math
import re

# Match ASCII alphanumeric tokens (>=2 chars) OR Telugu Unicode syllable runs (U+0C00..U+0C7F, >=2 chars).
_TOKEN_RE = re.compile(r"[\u0C00-\u0C7F]{2,}|[a-z0-9]{2,}")

# High-frequency English & Telugu generic words excluded from similarity & keyword explanations.
STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "near",
        "there",
        "here",
        "have",
        "has",
        "been",
        "into",
        "very",
        "please",
        "issue",
        "problem",
        "complaint",
        "area",
        "near",
        "opposite",
        "beside",
        "since",
        "days",
        "not",
        "are",
        "was",
        "మరియు",
        "దగ్గర",
        "వద్ద",
        "లో",
        "సమస్య",
        "ఫిర్యాదు",
        "ఇక్కడ",
        "చాలా",
        "ఉంది",
        "లేదు",
        "కావాలి",
        "రోజులు",
        "ప్రాంతం",
    }
)


def tokenize_multilingual(text: str | None) -> list[str]:
    """Extract normalized meaningful English and Telugu tokens plus basic English stem hints."""
    if not text:
        return []
    raw_tokens = _TOKEN_RE.findall(text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        if tok in STOPWORDS:
            continue
        tokens.append(tok)
        # Lightweight plural/gerund normalization on longer ASCII words so inflections align cleanly.
        if tok.isascii() and tok.isalpha() and len(tok) >= 5:
            if tok.endswith("ing") and len(tok) >= 6:
                stem = tok[:-3]
                if stem not in STOPWORDS:
                    tokens.append(stem)
            elif tok.endswith("es") and len(tok) >= 5:
                stem = tok[:-2]
                if stem not in STOPWORDS:
                    tokens.append(stem)
            elif tok.endswith("s") and not tok.endswith("ss"):
                stem = tok[:-1]
                if stem not in STOPWORDS:
                    tokens.append(stem)
    return tokens


def compute_tfidf_cosine_similarities(
    query_text: str | None,
    candidate_texts: list[str],
) -> list[tuple[float, list[str]]]:
    """Compute bounded TF-IDF cosine similarity (0.0..1.0) and shared matched terms for each candidate.

    Uses zero external dependencies suitable for 512 MB free-tier containers.
    """
    if not candidate_texts:
        return []

    query_tokens = tokenize_multilingual(query_text)
    if not query_tokens:
        return [(0.0, []) for _ in candidate_texts]

    doc_tokens_list = [tokenize_multilingual(doc) for doc in candidate_texts]
    corpus = [query_tokens, *doc_tokens_list]
    n_docs = len(corpus)

    df: Counter[str] = Counter()
    for doc_tokens in corpus:
        df.update(set(doc_tokens))

    idf = {
        term: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
        for term, freq in df.items()
    }

    def _tfidf_vec(tokens: list[str]) -> dict[str, float]:
        if not tokens:
            return {}
        tf = Counter(tokens)
        total = float(len(tokens))
        return {
            term: (0.5 + 0.5 * (count / total)) * idf.get(term, 1.0)
            for term, count in tf.items()
        }

    q_vec = _tfidf_vec(query_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
    if q_norm <= 0.0:
        return [(0.0, []) for _ in candidate_texts]

    results: list[tuple[float, list[str]]] = []
    q_term_set = set(query_tokens)
    for doc_tokens in doc_tokens_list:
        if not doc_tokens:
            results.append((0.0, []))
            continue
        d_vec = _tfidf_vec(doc_tokens)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
        if d_norm <= 0.0:
            results.append((0.0, []))
            continue
        dot = sum(weight * d_vec.get(term, 0.0) for term, weight in q_vec.items())
        cosine = max(0.0, min(1.0, dot / (q_norm * d_norm)))
        overlap = sorted(q_term_set & set(doc_tokens))[:5]
        results.append((round(cosine, 2), overlap))
    return results
