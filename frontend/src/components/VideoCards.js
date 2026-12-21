import React, { useState } from 'react';
import './VideoCards.css';

function StatPill({ label, value, highlight }) {
  return (
    <div className={`stat-pill ${highlight ? 'stat-pill--highlight' : ''}`}>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  );
}

function DetailRow({ label, value }) {
  return (
    <div className="detail-row">
      <span className="detail-label">{label}</span>
      <span className="detail-value">{value}</span>
    </div>
  );
}

function VideoCard({ meta, label }) {
  const [thumbFailed, setThumbFailed] = useState(false);
  const views = Number(meta?.views || 0);
  const likes = Number(meta?.likes || 0);
  const comments = Number(meta?.comments || 0);
  const er = Number(meta?.engagement_rate || 0);
  const duration = Number(meta?.duration || 0);

  const fmt = (n) => n >= 1000000000
    ? (n / 1000000000).toFixed(1) + 'B'
    : n >= 1000000
    ? (n / 1000000).toFixed(1) + 'M'
    : n >= 1000 ? (n / 1000).toFixed(1) + 'K' : String(n);
  const full = (n) => n > 0 ? n.toLocaleString('en-IN') : 'N/A';
  const fmtDur = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`;
  const fmtDate = (d) => {
    if (!d || d === 'N/A' || !/^\d{8}$/.test(d)) return 'N/A';
    const date = new Date(`${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`);
    return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
  };
  const followers = meta?.follower_count && meta.follower_count !== 'N/A'
    ? fmt(Number(meta.follower_count)) : 'N/A';

  // YouTube thumbnail can always be built from the video ID
  const thumb = meta?.thumbnail
    || (meta?.platform === 'youtube' && meta?.video_id_internal
      ? `https://i.ytimg.com/vi/${meta.video_id_internal}/hqdefault.jpg` : '');
  const platformName = meta?.platform === 'youtube' ? 'YouTube'
    : meta?.platform === 'instagram' ? 'Instagram' : (meta?.platform || 'platform');

  return (
    <div className="video-card">
      <div className="card-header">
        <div className={`card-label ${label === "B" ? "card-label-b" : ""}`}>{label}</div>
        <div className="card-platform">{meta?.platform?.toUpperCase() || '?'}</div>
      </div>

      <a className="card-thumb" href={meta?.url} target="_blank" rel="noreferrer" title={`Open on ${platformName}`}>
        {thumb && !thumbFailed ? (
          <img src={thumb} alt={meta?.title || `Video ${label}`} referrerPolicy="no-referrer" onError={() => setThumbFailed(true)} />
        ) : (
          <div className="card-thumb-placeholder">No thumbnail available</div>
        )}
        {thumb && !thumbFailed && <span className="thumb-play">▶</span>}
        {duration > 0 && <span className="thumb-duration">{fmtDur(duration)}</span>}
      </a>

      <div className="card-title">{meta?.title || 'Untitled'}</div>
      <div className="card-creator">by {meta?.creator || 'Unknown'}</div>

      <div className="card-stats">
        <StatPill label="Views" value={views > 0 ? fmt(views) : 'N/A'} />
        <StatPill label="Likes" value={likes > 0 ? fmt(likes) : 'N/A'} />
        <StatPill label="Comments" value={comments > 0 ? fmt(comments) : 'N/A'} />
        <StatPill label="ER%" value={er > 0 ? er.toFixed(3) + '%' : 'N/A'} highlight={er > 0} />
      </div>

      <div className="card-details">
        <DetailRow label="Platform" value={platformName} />
        <DetailRow label="Creator" value={meta?.creator || 'N/A'} />
        <DetailRow label="Followers" value={followers} />
        <DetailRow label="Uploaded" value={fmtDate(meta?.upload_date)} />
        <DetailRow label="Duration" value={duration > 0 ? fmtDur(duration) : 'N/A'} />
        <DetailRow label="Views" value={full(views)} />
        <DetailRow label="Likes" value={full(likes)} />
        <DetailRow label="Comments" value={full(comments)} />
        <DetailRow label="Engagement rate" value={er > 0 ? er.toFixed(4) + '%' : 'N/A'} />
        <DetailRow
          label="Link"
          value={meta?.url ? <a href={meta.url} target="_blank" rel="noreferrer" className="embed-link">Open on {platformName} ↗</a> : 'N/A'}
        />
      </div>

      {meta?.description && (
        <div className="card-description">
          <span className="detail-label">Caption / description</span>
          <p>{meta.description}</p>
        </div>
      )}

      {meta?.hashtags?.length > 0 && (
        <div className="card-hashtags">
          {meta.hashtags.map(h => (
            <span key={h} className="hashtag">{h.startsWith('#') ? h : `#${h}`}</span>
          ))}
        </div>
      )}

      {meta?.note && <div className="card-note">{meta.note}</div>}
    </div>
  );
}

export default function VideoCards({ videoA, videoB, urls, onReload }) {
  const [editing, setEditing] = useState(false);
  const [newYt, setNewYt] = useState(urls?.a || '');
  const [newIg, setNewIg] = useState(urls?.b || '');
  const [loading, setLoading] = useState(false);

  const handleReload = async () => {
    if (!newYt.trim() || !newIg.trim()) return;
    setLoading(true);
    await onReload(newYt.trim(), newIg.trim(), urls?.mode);
    setEditing(false);
    setLoading(false);
  };

  return (
    <div className="video-cards-wrapper">
      <div className="video-cards">
        <VideoCard meta={videoA} label="A" />
        <VideoCard meta={videoB} label="B" />
      </div>

      <div className="url-edit-bar">
        {!editing ? (
          <button className="edit-urls-btn" onClick={() => setEditing(true)}>
            ✎ Change video URLs
          </button>
        ) : (
          <div className="url-edit-form">
            <input
              className="url-edit-input"
              value={newYt}
              onChange={e => setNewYt(e.target.value)}
              placeholder="Video A URL"
            />
            <input
              className="url-edit-input"
              value={newIg}
              onChange={e => setNewIg(e.target.value)}
              placeholder="Video B URL"
            />
            <div className="url-edit-actions">
              <button className="url-reload-btn" onClick={handleReload} disabled={loading}>
                {loading ? 'Loading...' : 'Reload videos →'}
              </button>
              <button className="url-cancel-btn" onClick={() => setEditing(false)}>
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
