import os
import re
import asyncio
import httpx
from youtube_transcript_api import YouTubeTranscriptApi
import chromadb
from chromadb.utils import embedding_functions
from langchain_text_splitters import RecursiveCharacterTextSplitter

CHROMA_PATH = "./chroma_store"

def get_collection(session_id: str):
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    ef = embedding_functions.DefaultEmbeddingFunction()
    return client.get_or_create_collection(
        name=f"session_{session_id}",
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"}
    )

def extract_youtube_id(url: str) -> str:
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11})",
        r"youtu\.be\/([0-9A-Za-z_-]{11})"
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    raise ValueError(f"Could not extract YouTube ID from: {url}")

async def fetch_thumbnail_data_url(thumb_url: str) -> str:
    if not thumb_url:
        return ""
    try:
        import base64
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            r = await client.get(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and r.content:
                ctype = r.headers.get("content-type", "image/jpeg").split(";")[0]
                return f"data:{ctype};base64,{base64.b64encode(r.content).decode()}"
    except Exception as e:
        print(f"Thumbnail fetch error: {e}")
    return ""

def parse_iso_duration(d: str) -> int:
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    days, h, mi, sec = (int(x) if x else 0 for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + sec

async def fetch_youtube_api(video_id: str) -> dict:
    """Official YouTube Data API v3 - works from cloud servers where yt-dlp gets blocked."""
    key = os.environ.get("YOUTUBE_API_KEY", "")
    if not key:
        return {}
    base = "https://www.googleapis.com/youtube/v3"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f"{base}/videos", params={
                "part": "snippet,statistics,contentDetails", "id": video_id, "key": key})
            items = r.json().get("items", [])
            if not items:
                return {}
            v = items[0]
            sn, st = v.get("snippet", {}), v.get("statistics", {})
            out = {
                "title": sn.get("title"),
                "creator": sn.get("channelTitle"),
                "description": sn.get("description", ""),
                "upload_date": (sn.get("publishedAt", "")[:10].replace("-", "")) or "N/A",
                "views": int(st.get("viewCount", 0)),
                "likes": int(st.get("likeCount", 0)),
                "comments": int(st.get("commentCount", 0)),
                "duration": parse_iso_duration(v.get("contentDetails", {}).get("duration", "")),
                "hashtags": [f"#{t}" for t in sn.get("tags", [])[:10]],
            }
            thumbs = sn.get("thumbnails", {})
            for size in ("maxres", "standard", "high", "medium", "default"):
                if size in thumbs:
                    out["thumbnail"] = thumbs[size]["url"]
                    break
            ch = await client.get(f"{base}/channels", params={
                "part": "statistics", "id": sn.get("channelId", ""), "key": key})
            ch_items = ch.json().get("items", [])
            if ch_items and not ch_items[0]["statistics"].get("hiddenSubscriberCount"):
                out["follower_count"] = int(ch_items[0]["statistics"].get("subscriberCount", 0))
            return out
    except Exception as e:
        print(f"YouTube API error: {e}")
        return {}

async def fetch_youtube_metadata(video_id: str) -> dict:
    title = "Unknown Title"
    author = "Unknown Creator"
    views = 0
    likes = 0
    comments = 0
    upload_date = "N/A"
    duration = 0
    follower_count = "N/A"
    description = ""
    thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

    # Try yt-dlp for full stats (views, likes, comments)
    try:
        import subprocess, json as _json
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", f"https://www.youtube.com/watch?v={video_id}"],
            capture_output=True, text=True, timeout=45
        )
        if result.returncode == 0 and result.stdout.strip():
            info = _json.loads(result.stdout.strip().split('\n')[0])
            title = info.get("title", title)
            author = info.get("uploader", info.get("channel", author))
            views = info.get("view_count") or 0
            likes = info.get("like_count") or 0
            comments = info.get("comment_count") or 0
            upload_date = info.get("upload_date", "N/A")
            duration = info.get("duration") or 0
            follower_count = info.get("channel_follower_count") or "N/A"
            description = info.get("description") or ""
            thumbnail = info.get("thumbnail") or thumbnail
        else:
            print(f"yt-dlp YouTube failed: {result.stderr[-300:]}")
    except Exception as e:
        print(f"yt-dlp YouTube error: {e}")

    # yt-dlp is often blocked on cloud hosts - use the official API when a key is set
    if views == 0:
        api = await fetch_youtube_api(video_id)
        if api:
            title = api.get("title") or title
            author = api.get("creator") or author
            description = api.get("description") or description
            upload_date = api.get("upload_date") or upload_date
            views = api.get("views") or views
            likes = api.get("likes") or likes
            comments = api.get("comments") or comments
            duration = api.get("duration") or duration
            follower_count = api.get("follower_count") or follower_count
            thumbnail = api.get("thumbnail") or thumbnail
            api_tags = api.get("hashtags", [])
        else:
            api_tags = []
    else:
        api_tags = []

    # Last resort for title/creator
    if title == "Unknown Title":
        try:
            oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(oembed_url)
                data = r.json()
                title = data.get("title", title)
                author = data.get("author_name", author)
        except Exception:
            pass

    # Get transcript
    def _get(t, key, default=0):
        return t.get(key, default) if isinstance(t, dict) else getattr(t, key, default)

    try:
        transcript_list = list(YouTubeTranscriptApi().fetch(video_id))
        transcript = " ".join(str(_get(t, "text", "")) for t in transcript_list)
        if duration == 0 and transcript_list:
            last = transcript_list[-1]
            duration = int(_get(last, "start") + _get(last, "duration"))
    except Exception as e:
        # Often blocked on cloud hosts - don't embed the error text, use the description instead
        print(f"YouTube transcript unavailable: {str(e)[:200]}")
        transcript = f"[Description]: {description}" if description else "[No transcript available]"

    engagement_rate = round((likes + comments) / views * 100, 4) if views > 0 else 0.0

    return {
        "platform": "youtube",
        "video_id_internal": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": title,
        "creator": author,
        "follower_count": follower_count,
        "thumbnail": thumbnail,
        "description": description[:500],
        "views": views,
        "likes": likes,
        "comments": comments,
        "engagement_rate": engagement_rate,
        "hashtags": list(dict.fromkeys(re.findall(r"#\w+", description) + api_tags))[:10],
        "upload_date": upload_date,
        "duration": duration,
        "transcript": transcript,
        "note": "Stats via yt-dlp."
    }

MAX_AUDIO_BYTES = 24 * 1024 * 1024  # Groq free tier accepts files up to 25 MB

async def transcribe_video_url(video_url: str) -> str:
    """Download a short video and transcribe its speech with Groq Whisper (free tier)."""
    key = os.environ.get("GROQ_API_KEY", "")
    if not video_url or not key:
        return ""
    try:
        data = bytearray()
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            async with client.stream("GET", video_url, headers={"User-Agent": "Mozilla/5.0"}) as r:
                if r.status_code != 200:
                    print(f"Video download failed: HTTP {r.status_code}")
                    return ""
                async for chunk in r.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > MAX_AUDIO_BYTES:
                        print("Video too large to transcribe")
                        return ""
        from groq import AsyncGroq
        groq = AsyncGroq(api_key=key)
        result = await groq.audio.transcriptions.create(
            file=("reel.mp4", bytes(data)),
            model="whisper-large-v3-turbo",
            response_format="json",
        )
        text = result if isinstance(result, str) else getattr(result, "text", "")
        return (text or "").strip()
    except Exception as e:
        print(f"Transcription error: {e}")
        return ""

def build_reel_transcript(spoken: str, caption: str) -> str:
    parts = []
    if spoken:
        parts.append(f"[Spoken transcript]: {spoken}")
    if caption:
        parts.append(f"[Caption]: {caption}")
    return "\n\n".join(parts)

APIFY_ACTOR = "apify~instagram-scraper"

async def run_apify(client: httpx.AsyncClient, token: str, payload: dict) -> list:
    r = await client.post(
        f"https://api.apify.com/v2/acts/{APIFY_ACTOR}/run-sync-get-dataset-items",
        params={"token": token},
        json=payload,
    )
    if r.status_code >= 400:
        print(f"Apify error {r.status_code}: {r.text[:300]}")
        return []
    data = r.json()
    return data if isinstance(data, list) else []

async def fetch_instagram_apify(url: str) -> dict:
    """Full reel stats (views, duration, followers) via Apify's free-tier Instagram scraper."""
    token = os.environ.get("APIFY_TOKEN", "")
    if not token:
        return {}
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            items = await run_apify(client, token, {
                "directUrls": [url], "resultsType": "posts", "resultsLimit": 1})
            if not items or items[0].get("error"):
                return {}
            post = items[0]
            username = post.get("ownerUsername", "")
            out = {
                "creator": post.get("ownerFullName") or username or "N/A",
                "username": username,
                "views": int(post.get("videoPlayCount") or post.get("videoViewCount") or 0),
                "likes": max(int(post.get("likesCount") or 0), 0),
                "comments": int(post.get("commentsCount") or 0),
                "duration": round(float(post.get("videoDuration") or 0)),
                "description": post.get("caption") or "",
                "hashtags": [f"#{h.lstrip('#')}" for h in (post.get("hashtags") or [])][:10],
                "thumbnail_url": post.get("displayUrl") or "",
                "video_url": post.get("videoUrl") or "",
            }
            ts = post.get("timestamp") or ""
            out["upload_date"] = ts[:10].replace("-", "") if ts else "N/A"

            if username:
                profile = await run_apify(client, token, {
                    "directUrls": [f"https://www.instagram.com/{username}/"],
                    "resultsType": "details", "resultsLimit": 1})
                if profile and profile[0].get("followersCount") is not None:
                    out["follower_count"] = int(profile[0]["followersCount"])
            return out
    except Exception as e:
        print(f"Apify fetch error: {e}")
        return {}

async def fetch_instagram_metadata(url: str) -> dict:
    shortcode = None
    m = re.search(r"(?:reel|p)\/([A-Za-z0-9_-]+)", url)
    if m:
        shortcode = m.group(1)

    meta = {
        "platform": "instagram",
        "shortcode": shortcode or "unknown",
        "url": url,
        "title": f"Instagram Reel ({shortcode or 'unknown'})",
        "creator": "N/A",
        "follower_count": "N/A",
        "thumbnail": "",
        "description": "",
        "views": 0,
        "likes": 0,
        "comments": 0,
        "engagement_rate": 0.0,
        "hashtags": [],
        "upload_date": "N/A",
        "duration": 0,
        "transcript": "[No transcript available]",
        "note": "Instagram API requires app review. yt-dlp + Whisper handles transcripts at scale."
    }

    # Preferred source: Apify (full stats). Falls back to yt-dlp below if unavailable.
    apify = await fetch_instagram_apify(url)
    if apify:
        username = apify.get("username") or ""
        meta.update({
            "title": f"Video by {username}" if username else meta["title"],
            "creator": apify["creator"],
            "follower_count": apify.get("follower_count", "N/A"),
            "views": apify["views"],
            "likes": apify["likes"],
            "comments": apify["comments"],
            "duration": apify["duration"],
            "upload_date": apify["upload_date"],
            "description": apify["description"][:500],
            "hashtags": apify["hashtags"],
            "note": "Stats via Apify Instagram scraper.",
        })
        spoken, thumb = await asyncio.gather(
            transcribe_video_url(apify["video_url"]),
            fetch_thumbnail_data_url(apify["thumbnail_url"]),
        )
        transcript = build_reel_transcript(spoken, apify["description"])
        if transcript:
            meta["transcript"] = transcript
        meta["has_spoken_transcript"] = bool(spoken)
        meta["thumbnail"] = thumb
        return meta

    try:
        import subprocess, json as _json
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", url],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0 and result.stdout.strip():
            info = _json.loads(result.stdout.strip().split('\n')[0])
            meta["title"] = info.get("title", meta["title"])
            meta["creator"] = info.get("uploader", info.get("channel", "N/A"))
            meta["views"] = info.get("view_count") or 0
            meta["likes"] = info.get("like_count") or 0
            meta["comments"] = info.get("comment_count") or 0
            meta["duration"] = info.get("duration") or 0
            meta["upload_date"] = info.get("upload_date", "N/A")
            tags = info.get("tags", [])
            meta["hashtags"] = [f"#{t}" for t in tags[:10]]
            desc = info.get("description", "")
            meta["hashtags"] += re.findall(r"#\w+", desc)[:10]
            meta["hashtags"] = list(set(meta["hashtags"]))[:10]
            if meta["views"] > 0 and (meta["likes"] + meta["comments"]) > 0:
                meta["engagement_rate"] = round((meta["likes"] + meta["comments"]) / meta["views"] * 100, 4)
            if desc:
                meta["description"] = desc[:500]
            spoken = await transcribe_video_url(info.get("url", ""))
            transcript = build_reel_transcript(spoken, desc)
            if transcript:
                meta["transcript"] = transcript
            meta["has_spoken_transcript"] = bool(spoken)
            meta["follower_count"] = info.get("channel_follower_count") or "N/A"
            meta["thumbnail"] = await fetch_thumbnail_data_url(info.get("thumbnail", ""))
    except Exception as e:
        meta["note"] += f" | yt-dlp error: {str(e)}"

    return meta

def compute_engagement(meta: dict) -> dict:
    views = meta.get("views", 0) or 0
    likes = meta.get("likes", 0) or 0
    comments = meta.get("comments", 0) or 0
    if views > 0:
        meta["engagement_rate"] = round((likes + comments) / views * 100, 4)
    else:
        meta["engagement_rate"] = 0.0
    return meta

def chunk_and_embed(transcript: str, metadata: dict, video_label: str, collection):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=80,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    chunks = splitter.split_text(transcript)
    if not chunks:
        chunks = [transcript or "[No transcript available]"]

    ids = [f"{video_label}_chunk_{i}" for i in range(len(chunks))]
    metas = [{
        "video_label": video_label,
        "platform": metadata.get("platform", "unknown"),
        "creator": str(metadata.get("creator", "N/A")),
        "chunk_index": i,
        "total_chunks": len(chunks),
        "engagement_rate": str(metadata.get("engagement_rate", 0)),
        "views": str(metadata.get("views", 0)),
        "likes": str(metadata.get("likes", 0)),
        "comments": str(metadata.get("comments", 0)),
    } for i in range(len(chunks))]

    batch_size = 50
    for i in range(0, len(chunks), batch_size):
        collection.upsert(
            documents=chunks[i:i+batch_size],
            ids=ids[i:i+batch_size],
            metadatas=metas[i:i+batch_size]
        )
    return len(chunks)

async def ingest_video(url: str, video_id: str, platform: str, session_id: str = None) -> dict:
    if platform == "youtube":
        yt_id = extract_youtube_id(url)
        meta = await fetch_youtube_metadata(yt_id)
    else:
        meta = await fetch_instagram_metadata(url)

    meta = compute_engagement(meta)
    meta["label"] = video_id
    meta["_transcript_for_embed"] = meta.get("transcript", "")
    return meta
