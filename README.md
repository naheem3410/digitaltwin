# Digital Twin

A chat page where visitors talk to an AI version of me, by text or voice. It answers from my CV, shows my free meeting slots and sends me visitor messages by email.

Live: https://naheem-twin.duckdns.org

## Stack

* Frontend: Next.js (static export) and Tailwind
* Backend: FastAPI, with OpenAI `gpt-4o-mini`, `gpt-transcribe` and `text-embedding-3-small`
* Redis: vector search, conversation history and rate limits
* Cal.com for availability and Mailgun for email

## Run locally

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.js.

### 1. Start Redis

```bash
docker run -d --name twin-redis -p 6379:6379 redis:8 redis-server --appendonly yes
```

### 2. Add your settings

Create `backend/.env`:

```
OPENAI_API_KEY=
MAILGUN_API_KEY=
MAILGUN_DOMAIN=
MAILGUN_FROM_EMAIL=
MAILGUN_RECIPIENT=
CAL_SLOT_URL=
CAL_API_KEY=
CAL_USERNAME=
CAL_API_VERSION=
```

Then add these files, which are not stored in git:

* `backend/data/style.txt`: how the twin should talk
* `backend/data/knowledge/`: your CV as one or more PDFs

### 3. Start the backend

```bash
cd backend
uv sync
uv run python server.py
```

### 4. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

## Updating the CV

The CV is indexed at startup only when no index exists. After changing the PDFs, remove the index and restart the backend:

```bash
docker exec twin-redis redis-cli FT.DROPINDEX cv_chunks DD
```

## Tests

```bash
cd backend && uv run pytest
cd frontend && npm test
```

## Limits

Per visitor: 10 messages a minute and 50 a day. All visitors together: 500 a day.
