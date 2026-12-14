import React, { useEffect, useState } from 'react';
import { RefreshCw, CheckCircle2, AlertCircle, ShieldCheck } from 'lucide-react';
import { checkHealth, getErrorMessage } from '../services/api';

/**
 * Displays backend health, Gemini integration readiness, and security notes.
 */
export default function Settings() {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function loadHealth() {
    setLoading(true);
    setError('');
    try {
      const data = await checkHealth();
      setHealth(data);
    } catch (err) {
      setHealth(null);
      setError(getErrorMessage(err, 'Backend health check failed.'));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadHealth();
  }, []);

  return (
    <div className="dashboard-stack">
      <div className="settings-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Backend &amp; Gemini Status</h2>
              <p className="card-subtitle">Live status reported by GET /api/health</p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={loadHealth}
              disabled={loading}
            >
              <RefreshCw size={14} />
              {loading ? 'Checking...' : 'Refresh'}
            </button>
          </div>

          {error ? (
            <div className="alert alert-error">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
              <span>{error}</span>
            </div>
          ) : health ? (
            <div className="kv-list">
              <div className="kv-row">
                <span className="kv-label">Backend Server</span>
                <span className="badge badge-success">
                  <CheckCircle2 size={12} />
                  {health.status || 'ok'}
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Gemini API Key Configured</span>
                <span
                  className={`badge ${
                    health.gemini_configured ? 'badge-success' : 'badge-warning'
                  }`}
                >
                  {health.gemini_configured ? 'Configured' : 'Missing in backend/.env'}
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Gemini Model</span>
                <span className="kv-value">{health.gemini_model || 'gemini-3.5-flash-lite'}</span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Max Upload Size</span>
                <span className="kv-value">{health.max_upload_mb || 20} MB</span>
              </div>
            </div>
          ) : (
            <p style={{ color: 'var(--text-muted)', fontSize: '13px' }}>Checking server...</p>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
                <ShieldCheck size={17} color="var(--accent)" />
                <span>Security &amp; Configuration Notes</span>
              </h2>
              <p className="card-subtitle">How keys and data analysis stay safe</p>
            </div>
          </div>

          <ul className="info-list">
            <li>
              <strong>API keys stay on the backend:</strong> Configure{' '}
              <code>GEMINI_API_KEY</code> inside <code>backend/.env</code>. It is never sent to
              React.
            </li>
            <li>
              <strong>Zero code execution:</strong> Gemini only generates a structured JSON plan;
              validated Python/Pandas functions compute all numbers.
            </li>
            <li>
              <strong>Dataset isolation:</strong> Conversation follow-ups are scoped strictly per
              uploaded dataset ID.
            </li>
            <li>
              <strong>Supported files:</strong> CSV (<code>.csv</code>) and Excel (
              <code>.xlsx</code>, <code>.xls</code>) up to 20 MB.
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
