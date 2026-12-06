# RAG Video Analyzer

A full-stack RAG chatbot that ingests two videos (a YouTube video and an Instagram Reel), stores their content in a vector database, and lets you chat about them with streaming answers, source citations and conversation memory.

**Live demo:** https://rag-video-analyzer-tjzp.onrender.com
(Hosted on Render's free tier, so the first request can take about a minute while the server wakes up.)

## Features

- Paste a YouTube link and an Instagram Reel link
- Transcript and metadata ingestion (title, creator, views, likes, comments, engagement rate)
- Retrieval-augmented chat with source citations
- Token-by-token streaming answers
- Conversation memory within a session

## Stack

| Layer | Choice |
|---|---|
| Frontend | React |
| Backend | FastAPI (Python) |
| Chunking | LangChain `RecursiveCharacterTextSplitter` |
| Embeddings | ChromaDB default embedding function (runs locally, no API key) |
| Vector DB | ChromaDB (persistent) |
| LLM | `openai/gpt-oss-20b` via Groq |
| Transcripts and metadata | `youtube-transcript-api`, `yt-dlp` |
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
# put your GROQ_API_KEY in .env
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

- **Instagram:** only metadata (creator, caption, likes, comments, hashtags) is fetched. Transcripts are not generated, so chat answers about the Reel are limited to that metadata.
- **YouTube stats:** `yt-dlp` is often blocked on cloud servers, so on the hosted demo the title may show as "Unknown Title" and views/likes as 0. They work when run locally.
- **Storage:** on Render's free tier, stored data is wiped when the service restarts or sleeps, so videos need to be ingested again.
- **Scale:** ChromaDB is single-node. A managed vector DB (for example Qdrant) and a background job queue for ingestion would be the next steps for heavier use.