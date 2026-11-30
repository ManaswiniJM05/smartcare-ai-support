import difflib
import re

import database

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did",
    "i", "you", "we", "they", "me", "my", "your", "our", "their",
    "to", "of", "in", "on", "for", "and", "or", "how", "what", "when",
    "where", "who", "why", "can", "could", "would", "should", "please",
    "it", "this", "that", "with", "about", "get", "got",
}

# SMS/chat shortcuts and slang -> full words
SHORTCUTS = {
    # pronouns & contractions
    "u": "you", "ur": "your", "ya": "you", "yall": "you",
    "r": "are", "im": "am", "ive": "have", "id": "would",
    "dont": "do", "cant": "can", "wont": "will", "isnt": "is",
    "arent": "are", "didnt": "did", "doesnt": "does", "couldnt": "could",
    "wouldnt": "would", "shouldnt": "should", "wasnt": "was",
    "werent": "were", "hasnt": "has", "havent": "have", "hadnt": "had",
    "aint": "is", "lets": "let",
    # question words
    "hw": "how", "wat": "what", "wats": "what", "wen": "when",
    "ware": "where", "whare": "where", "y": "why",
    # politeness / fillers
    "sry": "sorry", "thnk": "thank", "thnks": "thanks", "thx": "thanks",
    "ty": "thank", "tx": "thanks", "plz": "please", "pls": "please",
    "k": "ok", "kk": "ok", "ok": "ok", "okay": "ok",
    # time
    "hrs": "hours", "hr": "hours", "mins": "minutes", "sec": "seconds",
    "tmw": "tomorrow", "tdy": "today", "nw": "now", "tn": "then",
    "thn": "then", "l8r": "later", "b4": "before", "asap": "asap",
    # common words
    "abt": "about", "info": "information", "svc": "service",
    "svcs": "services", "msg": "message", "num": "number",
    "addr": "address", "pwd": "password", "doc": "document",
    "docs": "documents", "pic": "picture", "photo": "photo",
    "loc": "location", "tel": "tell", "hv": "have", "hve": "have",
    "hav": "have", "wanna": "want", "gonna": "going", "gotta": "got",
    "bcoz": "because", "bcz": "because", "bc": "because", "coz": "because",
    "cuz": "because", "smth": "something", "any1": "anyone",
    "sum1": "someone", "sumthin": "something", "gud": "good",
    "gr8": "great", "tysm": "thanks",
    "thru": "through", "tho": "though", "dat": "that", "dis": "this",
    "dey": "they", "dem": "them", "ma": "my", "mi": "my",
    "b": "be", "m": "am", "ll": "will", "re": "are", "ve": "have",
    "w": "with", "o": "of", "n": "and",
}

# Common misspellings -> correct words
MISSPELLINGS = {
    "recieve": "receive", "recieved": "received", "seperate": "separate",
    "occured": "occurred", "neccessary": "necessary", "definately": "definitely",
    "accomodate": "accommodate", "embarass": "embarrass", "existance": "existence",
    "goverment": "government", "independant": "independent", "liason": "liaison",
    "millenium": "millennium", "noticable": "noticeable", "persistant": "persistent",
    "posession": "possession", "publically": "publicly", "recomend": "recommend",
    "refering": "referring", "remeber": "remember", "rythm": "rhythm",
    "sieze": "seize", "suprise": "surprise", "tommorow": "tomorrow",
    "truely": "truly", "usefull": "useful", "wierd": "weird",
    "writting": "writing", "cancelation": "cancellation",
    "canceled": "cancelled", "cancelling": "canceling",
    "refud": "refund", "refun": "refund", "refunds": "refund",
    "delievery": "delivery", "delivary": "delivery", "adress": "address",
    "adresss": "address", "wich": "which", "thier": "their",
    "beleive": "believe", "freind": "friend", "freinds": "friends",
}


def normalize_token(token):
    """Expand one raw token through the slang/misspelling maps."""
    if token in SHORTCUTS:
        return SHORTCUTS[token]
    if token in MISSPELLINGS:
        return MISSPELLINGS[token]
    # handle doubled-letter typos of common words, e.g. "pls" already covered;
    # try singular/plural swap
    if token.endswith("s") and token[:-1] in MISSPELLINGS:
        return MISSPELLINGS[token[:-1]]
    return token


def tokenize(text):
    """Lowercase, expand shortcuts/slang, drop stopwords."""
    tokens = []
    for raw in re.findall(r"[a-z0-9]+", text.lower()):
        for expanded in normalize_token(raw).split():
            if expanded not in STOPWORDS and len(expanded) > 1:
                tokens.append(expanded)
    return tokens


def _fuzzy_matches(query_set, field_set):
    """Query tokens with no exact hit but a near-identical field token."""
    fuzzy = set()
    for q in query_set:
        if q in field_set or len(q) < 4:
            continue
        for f in field_set:
            if len(f) >= 4 and difflib.SequenceMatcher(None, q, f).ratio() >= 0.82:
                fuzzy.add(q)
                break
    return fuzzy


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
        if not fset:
            continue
        exact = len(query_set & fset)
        fuzzy = len(_fuzzy_matches(query_set, fset))
        matched = min(len(query_set), exact + fuzzy)
        score += weight * matched / len(query_set)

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
