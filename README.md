# AgriTech Optimizer | Livestock Health, Nutrition, and AI Research

AgriTech Optimizer is a livestock management dashboard with health diagnostics, nutrition planning, farm operations tracking, and AI-assisted advisory features.

## Core Stack

- Frontend: `index.html`, `app.js`, `style.css`
- Backend: FastAPI in `api/index.py`
- Local LLM: Ollama (`llama3.1:8b` by default)

## Local Setup

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Install and run Ollama, then pull the default model:
   ```bash
   ollama pull llama3.1:8b
   ```
3. Copy `.env.example` to `.env` and set values as needed.
4. Start the backend:
   ```bash
   uvicorn api.index:app --reload --port 8000
   ```
5. Open the app in your browser (served by FastAPI static mount through backend root).

## AI and Deep Research Features

The app supports a smart research-enhanced assistant:

- `analyst` mode triggers web-assisted research automatically.
- Trusted-first source ranking prioritizes high-quality domains.
- AI responses can include inline citation markers and a source list.

### API: Chat

`POST /api/ai/chat`

Request:
```json
{
  "message": "latest maize price outlook in west africa",
  "user_id": "farmer@example.com",
  "mode": "analyst",
  "history": []
}
```

Response shape:
```json
{
  "response": "...",
  "citations": [],
  "research_used": true,
  "warnings": []
}
```

### API: Research

`POST /api/research`

Request:
```json
{
  "query": "maize price trend in west africa",
  "email": "optional@example.com",
  "user_id": "farmer@example.com"
}
```

Returns:
- `short_summary`
- `markdown_report`
- `follow_up_questions`
- `citations`
- `warnings`

### API: Summarize

`POST /api/summarize`

Body:
```json
{ "text": "..." }
```

### API: Keypoints

`POST /api/keypoints`

Body:
```json
{ "text": "..." }
```

## Environment Variables

See `.env.example` for all supported settings.

Important groups:
- Google OAuth: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`
- Ollama: `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_DIAGNOSIS_MODEL`, `OLLAMA_REPORT_MODEL`, `OLLAMA_RESEARCH_MODEL`
- Research: `RESEARCH_WEB_ENABLED`, `RESEARCH_MAX_SOURCES`, `RESEARCH_TIMEOUT_SECONDS`
- Optional email reports: `EMAIL_USER`, `EMAIL_PASSWORD`

## Notes

- This tool provides decision support and educational guidance only.
- Always consult licensed veterinarians and local agricultural authorities for final medical and regulatory decisions.
