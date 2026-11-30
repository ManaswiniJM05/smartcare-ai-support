import services.faq_search as faq_search


def test_search_faqs_exact(client):
    results = faq_search.search_faqs("How can I cancel my order?")
    assert results
    assert "cancel" in results[0]["question"].lower()


def test_search_faqs_paraphrase(client):
    results = faq_search.search_faqs("working hours of support team")
    assert results
    assert "hours" in results[0]["question"].lower() or "hours" in results[0]["answer"].lower()


def test_search_faqs_no_match(client):
    results = faq_search.search_faqs("xyzzy blorp quantum nonsense")
    assert results == []


def test_search_knowledge_base(client):
    results = faq_search.search_knowledge_base("shipping policy delivery")
    assert any("ship" in r["title"].lower() or "ship" in r["content"].lower()
               for r in results)


def test_empty_query(client):
    assert faq_search.search_faqs("") == []
    assert faq_search.search_faqs("   ") == []
