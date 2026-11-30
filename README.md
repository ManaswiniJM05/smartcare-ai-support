# SmartCare – AI Customer Support Assistant

An AI-powered customer support application that answers customer questions using
company FAQs and a knowledge base, with escalation to human support staff.

## Features

- **Customer chatbot** – ask questions, continue conversations, thumbs up/down
  feedback, escalate to a human agent, start a new chat.
- **FAQ-based answering** – keyword/token matching retrieves the best FAQ or
  knowledge-base entry; a safe fallback message is shown when nothing matches.
- **Optional AI layer** – plug in the Gemini API (`AI_PROVIDER=gemini` +
  `GEMINI_API_KEY`) to generate answers grounded in retrieved context.
- **Admin panel** – login, dashboard with usage stats, FAQ CRUD, knowledge-base
  management, unanswered-question review, and customer feedback.
- **Support staff panel** – view escalated questions, send manual responses,
  mark issues resolved, and review past requests.
- **SQLite database** – `customer_support.db` stores users, FAQs, knowledge
  base, conversations, messages, feedback, and escalations.

## Tech stack

Python, Flask, SQLite, HTML/CSS/JavaScript, Bootstrap, pytest. Optional:
Google Gemini API.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
copy .env.example .env        # edit SECRET_KEY and AI settings
```

Run the app:

```bash
python app.py
```

Open http://localhost:5000

### Default logins (change before production)

| Role   | Username | Password  |
|--------|----------|-----------|
| Admin  | admin    | admin123  |
| Staff  | staff    | staff123  |

## Tests

```bash
pytest
```

## Enabling the AI (Stage 12)

1. Get a Gemini API key.
2. In `.env` set:
   ```
   AI_PROVIDER=gemini
   GEMINI_API_KEY=your-key
   ```
3. `pip install google-generativeai`
4. Restart the app. The chatbot now uses retrieved FAQ/KB context to generate
   answers, falling back to keyword matching if the API fails.

## Project structure

```
app.py               Flask application factory
config.py            Configuration (env-driven)
database.py          SQLite schema + seed data
routes/              customer, admin, support blueprints + auth helpers
services/            chatbot, faq_search, ai_service
static/              css, js
templates/           HTML pages
tests/               pytest suite
```
