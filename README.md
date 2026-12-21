# RAG Video Analyzer

A full-stack RAG chatbot that ingests any two videos (YouTube vs Instagram, YouTube vs YouTube, or Instagram vs Instagram), stores their content in a vector database, and lets you chat about them with streaming answers, source citations and conversation memory.

**Live demo:** https://rag-video-analyzer-tjzp.onrender.com
(Hosted on Render's free tier, so the first request can take about a minute while the server wakes up.)

![Start screen with the three comparison modes](docs/home.jpg)

![Two videos compared side by side](docs/compare.jpg)

![RAG chat answering with a table and cited sources](docs/chat.jpg)

## Features

- Three comparison modes: YouTube vs Instagram, YouTube vs YouTube, Instagram vs Instagram
- Video cards with thumbnail and full details: creator, followers, upload date, duration, views, likes, comments, engagement rate, caption and hashtags
- Transcript and metadata ingestion, with Whisper speech-to-text for Instagram reels
- Retrieval-augmented chat with source citations
- Token-by-token streaming answers
- Conversation memory within a session
- Markdown-rendered answers (tables, lists, bold)
- Light and dark theme

## Stack

| Layer | Choice |
|---|---|
| Frontend | React |
| Backend | FastAPI (Python) |
| Chunking | LangChain `RecursiveCharacterTextSplitter` |
| Embeddings | ChromaDB default embedding function (runs locally, no API key) |
| Vector DB | ChromaDB (persistent) |
| LLM | `openai/gpt-oss-20b` via Groq |
| Speech-to-text | Whisper (`whisper-large-v3-turbo`) via Groq, for Instagram reels |
| Transcripts and metadata | YouTube Data API v3, Apify Instagram scraper, `youtube-transcript-api`, `yt-dlp` (fallback) |
| Hosting | Render (backend web service, frontend static site) |

## How it works

```
User -> React frontend
          | POST /ingest
       FastAPI backend
          | fetch transcript + metadata
       youtube-transcript-api / yt-dlp
          | chunk (size 500, overlap 80)
       LangChain RecursiveCharacterTextSplitter
          | embed + store
       ChromaDB
          | /chat: retrieve top 6 chunks by similarity
       Groq (gpt-oss-20b), streamed
          |
       Tokens + source citations -> frontend
```

## Engagement rate

```
ER = (likes + comments) / views x 100
```

## Run locally

Backend:

```bash
cd backend
cp .env.example .env
# put your keys in .env:
#   GROQ_API_KEY     - required (free at console.groq.com)
#   YOUTUBE_API_KEY  - optional, full YouTube stats (free, Google Cloud)
#   APIFY_TOKEN      - optional, full Instagram stats (free plan, apify.com)
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm start
```

Open http://localhost:3000

## Limitations

- **Instagram:** reels are transcribed with Groq Whisper (files up to 24 MB). Reels with no speech fall back to the caption.
- **YouTube transcripts:** YouTube blocks caption downloads from cloud hosts, so on the hosted demo the chat uses each YouTube video's title, stats and description. Full transcripts work when the backend runs locally.
- **Without API keys:** stats fall back to `yt-dlp`, which is often blocked on cloud servers, so some fields show N/A.
- **Storage:** on Render's free tier, stored data is wiped when the service restarts or sleeps, so videos need to be ingested again.
- **Scale:** ChromaDB is single-node. A managed vector DB (for example Qdrant) and a background job queue for ingestion would be the next steps for heavier use.