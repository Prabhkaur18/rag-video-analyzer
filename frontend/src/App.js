import React, { useState, useCallback, useEffect } from 'react';
import { v4 as uuidv4 } from 'uuid';
import URLInput from './components/URLInput';
import VideoCards from './components/VideoCards';
import ChatPanel from './components/ChatPanel';
import './App.css';

const SESSION_ID = uuidv4();

export default function App() {
  const [phase, setPhase] = useState('input');
  const [videoData, setVideoData] = useState({ a: null, b: null });
  const [urls, setUrls] = useState({ a: '', b: '', mode: 'yt-ig' });
  const [error, setError] = useState(null);
  const [loadingMsg, setLoadingMsg] = useState('');
  const [dark, setDark] = useState(false);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
  }, [dark]);

  const handleIngest = useCallback(async (urlA, urlB, mode = 'yt-ig') => {
    setPhase('loading');
    setError(null);
    setUrls({ a: urlA, b: urlB, mode });
    setLoadingMsg('Fetching transcripts and metadata...');
    try {
      const res = await fetch('https://rag-video-analyzer-7euf.onrender.com/ingest', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url_a: urlA, url_b: urlB, youtube_url: urlA, instagram_url: urlB, session_id: SESSION_ID })
      });
      if (!res.ok) {
        const err = await res.json();
        const detail = Array.isArray(err.detail)
          ? err.detail.map(d => d.msg || JSON.stringify(d)).join('; ')
          : err.detail;
        throw new Error(detail || 'Something went wrong');
      }
      const data = await res.json();
      setVideoData({ a: data.video_a, b: data.video_b });
      setLoadingMsg('Embedding into vector DB...');
      await new Promise(r => setTimeout(r, 600));
      setPhase('chat');
    } catch (e) {
      setError(e.message);
      setPhase('input');
    }
  }, []);

  const handleReset = useCallback(async () => {
    await fetch(`https://rag-video-analyzer-7euf.onrender.com/session/${SESSION_ID}`, { method: 'DELETE' });
    setPhase('input');
    setVideoData({ a: null, b: null });
    setError(null);
  }, []);

  const handleReload = useCallback(async (newA, newB, mode) => {
    await fetch(`https://rag-video-analyzer-7euf.onrender.com/session/${SESSION_ID}`, { method: 'DELETE' });
    await handleIngest(newA, newB, mode);
  }, [handleIngest]);

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <div className="logo">
            <img className="logo-icon" src={`${process.env.PUBLIC_URL}/logo.svg`} alt="" />
            video<span>rag</span>
          </div>
          <div className="header-meta">
            <span className="badge">LangChain</span>
            <span className="badge">ChromaDB</span>
            <span className="badge">Groq</span>
            {phase === 'chat' && (
              <button className="reset-btn" onClick={handleReset}>← start over</button>
            )}
            <button className="theme-toggle" onClick={() => setDark(d => !d)} title="Toggle theme">
              {dark ? '☀' : '☾'}
            </button>
          </div>
        </div>
      </header>

      <main className="app-main">
        {phase === 'input' && <URLInput onSubmit={handleIngest} error={error} initialA={urls.a} initialB={urls.b} initialMode={urls.mode} />}
        {phase === 'loading' && (
          <div className="loading-screen">
            <div className="loading-spinner" />
            <p className="loading-msg">{loadingMsg}</p>
            <p className="loading-sub">chunk → embed → store → ready</p>
          </div>
        )}
        {phase === 'chat' && videoData.a && videoData.b && (
          <div className="chat-layout">
            <VideoCards videoA={videoData.a} videoB={videoData.b} urls={urls} onReload={handleReload} />
            <ChatPanel sessionId={SESSION_ID} videoA={videoData.a} videoB={videoData.b} />
          </div>
        )}
      </main>
    </div>
  );
}
