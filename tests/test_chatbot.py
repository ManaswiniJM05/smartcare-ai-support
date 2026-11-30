def test_home_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"SmartCare" in resp.data


def test_chat_page(client):
    resp = client.get("/chat")
    assert resp.status_code == 200
    assert b"chatBox" in resp.data


def test_known_faq_question(client):
    resp = client.post("/api/chat", json={"question": "What are your working hours?"})
    data = resp.get_json()
    assert data["answered"] is True
    assert "9:00 AM" in data["answer"]
    assert data["message_id"]


def test_faq_paraphrase(client):
    resp = client.post("/api/chat", json={"question": "working hours please"})
    data = resp.get_json()
    assert data["answered"] is True


def test_unknown_question_fallback(client):
    resp = client.post("/api/chat", json={"question": "xyzzy quantum blorp nonsense"})
    data = resp.get_json()
    assert data["answered"] is False
    assert "couldn't find" in data["answer"]


def test_empty_message(client):
    resp = client.post("/api/chat", json={"question": "   "})
    data = resp.get_json()
    assert data["answered"] is False
    assert "Please type" in data["answer"]


def test_long_message_truncated(client):
    resp = client.post("/api/chat", json={"question": "a" * 5000})
    assert resp.status_code == 200


def test_conversation_history_persists(client):
    client.post("/api/chat", json={"question": "How do I track my order?"})
    resp = client.get("/chat")
    assert b"track" in resp.data.lower()


def test_feedback(client):
    r = client.post("/api/chat", json={"question": "What services do you provide?"})
    msg_id = r.get_json()["message_id"]
    resp = client.post("/api/feedback", json={"message_id": msg_id, "rating": 1, "comment": "great"})
    assert resp.status_code == 200
    resp = client.post("/api/feedback", json={"message_id": msg_id, "rating": 5})
    assert resp.status_code == 400


def test_escalation(client):
    resp = client.post("/api/escalate", json={"question": "I need a human"})
    assert resp.get_json()["ok"] is True
    resp = client.post("/api/escalate", json={"question": ""})
    assert resp.status_code == 400


def test_new_chat(client):
    client.post("/api/chat", json={"question": "hello there"})
    resp = client.post("/api/new_chat")
    assert resp.get_json()["ok"] is True


# ---------- Shortcut / slang / typo handling ----------

def test_greeting(client):
    for q in ["hi", "hello", "hey", "hii"]:
        data = client.post("/api/chat", json={"question": q}).get_json()
        assert data["answered"] is True
        assert "help" in data["answer"].lower()


def test_shortcut_working_hours(client):
    data = client.post("/api/chat", json={"question": "hw r ur working hrs?"}).get_json()
    assert data["answered"] is True
    assert "9:00 AM" in data["answer"]


def test_shortcut_refund(client):
    data = client.post("/api/chat", json={"question": "how do i get refund plz"}).get_json()
    assert data["answered"] is True
    assert "refund" in data["answer"].lower()


def test_slang_name_question(client):
    data = client.post("/api/chat", json={"question": "ur name?"}).get_json()
    assert data["answered"] is True
    assert "SmartCare" in data["answer"]


def test_slang_are_you_robot(client):
    data = client.post("/api/chat", json={"question": "r u a robot?"}).get_json()
    assert data["answered"] is True
    assert "AI" in data["answer"]


def test_thanks_smalltalk(client):
    data = client.post("/api/chat", json={"question": "thnk u"}).get_json()
    assert data["answered"] is True
    assert "welcome" in data["answer"].lower()


def test_apology_smalltalk(client):
    data = client.post("/api/chat", json={"question": "sry"}).get_json()
    assert data["answered"] is True
    assert "worries" in data["answer"].lower()


def test_typo_refund(client):
    data = client.post("/api/chat", json={"question": "how to get refud"}).get_json()
    assert data["answered"] is True


def test_typo_cancel(client):
    data = client.post("/api/chat", json={"question": "how can i cancelation my order"}).get_json()
    assert data["answered"] is True
