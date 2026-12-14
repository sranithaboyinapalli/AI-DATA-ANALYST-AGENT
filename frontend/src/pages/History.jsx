import React, { useState } from 'react';
import { Trash2, Eye, History as HistoryIcon, X } from 'lucide-react';
import AnalysisResult from '../components/AnalysisResult';

/**
 * Displays saved analysis history records with inspect and delete actions.
 */
export default function History({
  history,
  datasets,
  onDeleteHistory,
  onSelectDatasetAndAnalyze,
}) {
  const [filterDatasetId, setFilterDatasetId] = useState('all');
  const [selectedRecord, setSelectedRecord] = useState(null);

  const filteredHistory =
    filterDatasetId === 'all'
      ? history
      : history.filter((item) => String(item.dataset_id) === String(filterDatasetId));

  function handleDelete(id) {
    if (selectedRecord?.id === id) {
      setSelectedRecord(null);
    }
    onDeleteHistory(id);
  }

  return (
    <div className="dashboard-stack">
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Saved Analysis Records</h2>
            <p className="card-subtitle">
              All natural language questions and calculated outputs stored in SQLite.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <select
              className="select-input"
              value={filterDatasetId}
              onChange={(e) => setFilterDatasetId(e.target.value)}
              aria-label="Filter history by dataset"
            >
              <option value="all">All Datasets ({history.length})</option>
              {datasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  {ds.file_name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {filteredHistory.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">
              <HistoryIcon size={20} />
            </div>
            <h3>No Analysis History Yet</h3>
            <p>Ask questions in the Analysis Workspace to save results here automatically.</p>
          </div>
        ) : (
          <div className="list-stack">
            {filteredHistory.map((item) => (
              <div key={item.id} className="list-row">
                <div className="list-row-main">
                  <div className="list-row-title">{item.question}</div>
                  <div className="list-row-meta">
                    <strong>{item.dataset_name || `Dataset #${item.dataset_id}`}</strong> &middot;{' '}
                    {item.short_answer} &middot;{' '}
                    {new Date(item.created_at).toLocaleString()}
                  </div>
                </div>

                <div className="list-row-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setSelectedRecord(item)}
                  >
                    <Eye size={14} />
                    View
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger-outline btn-sm"
                    onClick={() => handleDelete(item.id)}
                  >
                    <Trash2 size={14} />
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {selectedRecord && (
        <div className="history-detail-panel">
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginBottom: '10px',
            }}
          >
            <div className="section-label" style={{ marginBottom: 0 }}>
              Saved Analysis Detail
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              {selectedRecord.dataset_id && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onSelectDatasetAndAnalyze(selectedRecord.dataset_id)}
                >
                  Open Dataset in Workspace
                </button>
              )}
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSelectedRecord(null)}
              >
                <X size={14} />
                Close
              </button>
            </div>
          </div>

          <AnalysisResult result={selectedRecord.result || selectedRecord} />
        </div>
      )}
    </div>
  );
}
