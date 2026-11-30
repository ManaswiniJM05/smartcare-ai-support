import re

import database

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did",
    "i", "you", "we", "they", "me", "my", "your", "our", "their",
    "to", "of", "in", "on", "for", "and", "or", "how", "what", "when",
    "where", "who", "why", "can", "could", "would", "should", "please",
    "it", "this", "that", "with", "about", "get", "got",
}


def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def _keyword_score(query_tokens, question, answer, keywords):
    """Score how well a query matches a FAQ/KB entry (0.0 - 1.0)."""
    query_set = set(query_tokens)
    if not query_set:
        return 0.0

    fields = [tokenize(question), tokenize(answer), tokenize(keywords or "")]
    field_sets = [set(f) for f in fields]

    # Weighted: question 3x, keywords 2x, answer 1x
    weights = [3.0, 1.0, 2.0]
    score = 0.0
    for fset, weight in zip(field_sets, weights):
        if fset:
            score += weight * len(query_set & fset) / len(query_set)

    max_score = sum(weights)
    return score / max_score if max_score else 0.0


def search_faqs(query, threshold=0.35, limit=3):
    """Return FAQs ranked by relevance above the threshold."""
    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    conn = database.get_connection()
    rows = conn.execute(
        "SELECT id, question, answer, category, keywords FROM faqs WHERE is_active = 1"
    ).fetchall()
    conn.close()

    results = []
    for row in rows:
        score = _keyword_score(query_tokens, row["question"], row["answer"], row["keywords"])
        if score >= threshold:
            results.append((score, dict(row)))

    results.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in results[:limit]]


def search_knowledge_base(query, threshold=0.30, limit=2):
    """Search the knowledge base for relevant company info."""
    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    conn = database.get_connection()
    rows = conn.execute(
        "SELECT id, title, content, category FROM knowledge_base"
    ).fetchall()
    conn.close()

    results = []
    for row in rows:
        score = _keyword_score(query_tokens, row["title"], row["content"], "")
        if score >= threshold:
            results.append((score, dict(row)))

    results.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in results[:limit]]
