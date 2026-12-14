import React from 'react';
import {
  Database,
  History as HistoryIcon,
  Rows3,
  ArrowRight,
  FileSpreadsheet,
  Sparkles,
  AlertCircle,
} from 'lucide-react';
import FileUpload from '../components/FileUpload';
import DatasetPreview from '../components/DatasetPreview';

const DEFAULT_QUICK_QUESTIONS = [
  'Which product generated the highest revenue?',
  'Show me the top five products by sales.',
  'What is the monthly sales trend?',
  'Find missing values and duplicate rows in the dataset.',
];

/**
 * First screen: overview metrics, dataset upload, active preview, recent datasets, and quick prompts.
 */
export default function Dashboard({
  datasets,
  activeDataset,
  history,
  isUploading,
  isDeletingDataset,
  uploadError,
  backendError,
  onUploadDataset,
  onSelectDataset,
  onDeleteDataset,
  onNavigate,
  onQuickAsk,
}) {
  const recentDatasets = datasets.slice(0, 5);
  const recentHistory = history.slice(0, 5);
  const suggestions =
    activeDataset?.suggested_questions?.length > 0
      ? activeDataset.suggested_questions.slice(0, 4)
      : DEFAULT_QUICK_QUESTIONS;

  return (
    <div className="dashboard-stack">
      {/* Welcome Banner */}
      <div className="card welcome-card">
        <div>
          <h2 className="welcome-title">Welcome to AI Data Analyst Agent</h2>
          <p className="welcome-text">
            Upload any CSV or Excel dataset and ask questions in plain English. Gemini plans the
            analysis, Python Pandas computes the exact numbers, and you get clear explanations,
            charts, and downloadable PDF reports — no SQL or coding required.
          </p>
        </div>
        {activeDataset && (
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onNavigate('analysis')}
          >
            <span>Open Analysis Workspace</span>
            <ArrowRight size={15} />
          </button>
        )}
      </div>

      {backendError && (
        <div className="alert alert-warning">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>{backendError}</span>
        </div>
      )}

      {uploadError && (
        <div className="alert alert-error">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>{uploadError}</span>
        </div>
      )}

      {/* Summary Stats */}
      <div className="stats-grid">
        <div className="card stat-card">
          <div>
            <div className="stat-label">Total Datasets Uploaded</div>
            <div className="stat-value">{datasets.length}</div>
          </div>
          <div className="stat-icon">
            <Database size={18} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Saved Analyses</div>
            <div className="stat-value">{history.length}</div>
          </div>
          <div className="stat-icon">
            <HistoryIcon size={18} />
          </div>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Active Dataset Rows</div>
            <div className="stat-value">
              {activeDataset ? activeDataset.row_count?.toLocaleString() : '—'}
            </div>
          </div>
          <div className="stat-icon">
            <Rows3 size={18} />
          </div>
        </div>
      </div>

      {/* Upload Section */}
      <FileUpload
        onUpload={onUploadDataset}
        isUploading={isUploading}
        hasActiveDataset={Boolean(activeDataset)}
      />

      {/* Active Dataset Preview */}
      {activeDataset && (
        <DatasetPreview
          dataset={activeDataset}
          onOpenAnalysis={() => onNavigate('analysis')}
          onRemoveDataset={onDeleteDataset}
          isDeleting={isDeletingDataset}
        />
      )}

      {/* Quick Suggestions & Recent Activity */}
      <div className="two-col-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Recently Uploaded Datasets</h3>
              <p className="card-subtitle">Select a dataset to inspect or analyze</p>
            </div>
          </div>

          {recentDatasets.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '13px' }}>
              No datasets uploaded yet. Drop a CSV or Excel file above to begin.
            </p>
          ) : (
            <div className="list-stack">
              {recentDatasets.map((ds) => {
                const isSelected = activeDataset?.id === ds.id;
                return (
                  <div key={ds.id} className="list-row">
                    <div className="list-row-main">
                      <div className="list-row-title" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <FileSpreadsheet size={14} color="var(--accent)" />
                        <span>{ds.file_name}</span>
                      </div>
                      <div className="list-row-meta">
                        {ds.row_count?.toLocaleString()} rows &middot; {ds.column_count} columns
                      </div>
                    </div>
                    <div className="list-row-actions">
                      <button
                        type="button"
                        className={`btn btn-sm ${isSelected ? 'btn-primary' : 'btn-secondary'}`}
                        onClick={() => onSelectDataset(ds.id)}
                      >
                        {isSelected ? 'Active' : 'Select'}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Recent Analysis History</h3>
              <p className="card-subtitle">Latest questions answered by the agent</p>
            </div>
            {recentHistory.length > 0 && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => onNavigate('history')}
              >
                View All
              </button>
            )}
          </div>

          {recentHistory.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '13px' }}>
              No questions asked yet. Upload a dataset and open the Analysis Workspace.
            </p>
          ) : (
            <div className="list-stack">
              {recentHistory.map((item) => (
                <div key={item.id} className="list-row">
                  <div className="list-row-main">
                    <div className="list-row-title">{item.question}</div>
                    <div className="list-row-meta">
                      {item.dataset_name || `Dataset #${item.dataset_id}`} &middot;{' '}
                      {new Date(item.created_at).toLocaleDateString()}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onNavigate('history')}
                  >
                    Open
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Quick Question Suggestions */}
      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
              <Sparkles size={16} color="var(--accent)" />
              <span>Quick Question Ideas</span>
            </h3>
            <p className="card-subtitle">
              {activeDataset
                ? `Click any question to run it directly on ${activeDataset.file_name}.`
                : 'Upload a dataset first, then click a question to run it.'}
            </p>
          </div>
        </div>
        <div className="quick-question-grid">
          {suggestions.map((q, idx) => (
            <button
              key={idx}
              type="button"
              className="quick-question-btn"
              disabled={!activeDataset}
              onClick={() => onQuickAsk(q)}
            >
              <span>{q}</span>
              <ArrowRight size={14} color="var(--text-muted)" />
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
