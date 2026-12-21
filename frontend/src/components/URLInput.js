import React, { useState } from 'react';
import './URLInput.css';

const PLATFORMS = {
  youtube: {
    name: 'YouTube',
    label: 'YouTube URL',
    placeholder: 'https://www.youtube.com/watch?v=...',
    test: u => /(youtube\.com|youtu\.be)/i.test(u),
  },
  instagram: {
    name: 'Instagram',
    label: 'Instagram Reel URL',
    placeholder: 'https://www.instagram.com/reel/...',
    test: u => /instagram\.com/i.test(u),
  },
};

const MODES = {
  'yt-ig': { label: 'YouTube vs Instagram', a: 'youtube', b: 'instagram' },
  'yt-yt': { label: 'YouTube vs YouTube', a: 'youtube', b: 'youtube' },
  'ig-ig': { label: 'Instagram vs Instagram', a: 'instagram', b: 'instagram' },
};

const SUBTITLES = {
  'yt-ig': 'Drop a YouTube and an Instagram Reel URL.',
  'yt-yt': 'Drop two YouTube URLs.',
  'ig-ig': 'Drop two Instagram Reel URLs.',
};

export default function URLInput({ onSubmit, error, initialA = '', initialB = '', initialMode = 'yt-ig' }) {
  const [mode, setMode] = useState(MODES[initialMode] ? initialMode : 'yt-ig');
  const [a, setA] = useState(initialA);
  const [b, setB] = useState(initialB);
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState(null);

  const pa = PLATFORMS[MODES[mode].a];
  const pb = PLATFORMS[MODES[mode].b];

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!a.trim() || !b.trim()) return;
    if (!pa.test(a)) return setLocalError(`Video A should be a ${pa.name} link.`);
    if (!pb.test(b)) return setLocalError(`Video B should be a ${pb.name} link.`);
    setLocalError(null);
    setSubmitting(true);
    await onSubmit(a.trim(), b.trim(), mode);
    setSubmitting(false);
  };

  const switchMode = (m) => {
    setMode(m);
    setLocalError(null);
  };

  const shownError = localError || error;

  return (
    <div className="url-input-page">
      <div className="url-hero">
        <div className="hero-pill">RAG-powered · Free · Open source</div>
        <h1 className="hero-title">Compare any two videos.<br /><span>Ask anything about them.</span></h1>
        <p className="hero-sub">
          {SUBTITLES[mode]} We fetch transcripts, compute engagement
          metrics, embed everything into a vector DB, and let you chat with the data in real time.
        </p>
      </div>

      <form className="url-form" onSubmit={handleSubmit}>
        <div className="mode-toggle" role="tablist" aria-label="Comparison type">
          {Object.entries(MODES).map(([key, m]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={mode === key}
              className={`mode-option ${mode === key ? 'active' : ''}`}
              onClick={() => switchMode(key)}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="url-field">
          <label className="url-label">
            <span className="label-badge label-a">A</span>
            {pa.label}
          </label>
          <input
            className="url-input"
            type="url"
            placeholder={pa.placeholder}
            value={a}
            onChange={e => setA(e.target.value)}
            required
          />
        </div>

        <div className="url-vs">
          <div className="vs-line" />
          <span className="vs-text">VS</span>
          <div className="vs-line" />
        </div>

        <div className="url-field">
          <label className="url-label">
            <span className="label-badge label-b">B</span>
            {pb.label}
          </label>
          <input
            className="url-input"
            type="url"
            placeholder={pb.placeholder}
            value={b}
            onChange={e => setB(e.target.value)}
            required
          />
        </div>

        {shownError && <div className="url-error">⚠ {shownError}</div>}

        <button className="submit-btn" type="submit" disabled={submitting || !a || !b}>
          {submitting ? (
            <span className="btn-loading"><span className="btn-spinner" /> Analyzing...</span>
          ) : (
            'Analyze videos →'
          )}
        </button>
      </form>

      <div className="feature-grid">
        {[
          { icon: '⬡', label: 'Transcript RAG', desc: 'Chunked & embedded in ChromaDB with cosine similarity search' },
          { icon: '⟳', label: 'Streaming chat', desc: 'Token-by-token responses via Groq (gpt-oss-20b)' },
          { icon: '◈', label: 'Source citations', desc: 'Every answer cites the exact video and chunk' },
          { icon: '◎', label: 'Conversation memory', desc: 'Full chat history kept in context across turns' },
        ].map(f => (
          <div key={f.label} className="feature-card">
            <span className="feature-icon">{f.icon}</span>
            <span className="feature-label">{f.label}</span>
            <span className="feature-desc">{f.desc}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
