import React from 'react';
import { Trash2, MessageSquareText, FileSpreadsheet } from 'lucide-react';

/**
 * Displays dataset metadata, column types, missing counts, and a 10-row preview.
 */
export default function DatasetPreview({
  dataset,
  onOpenAnalysis,
  onRemoveDataset,
  isDeleting,
}) {
  if (!dataset) return null;

  const columns = dataset.columns || [];
  const previewRows = dataset.preview || [];
  const columnNames = columns.map((col) => col.name);

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FileSpreadsheet size={17} color="var(--accent)" />
            <span>{dataset.file_name}</span>
          </h2>
          <p className="card-subtitle">
            Dataset summary, column types, data quality checks, and first {previewRows.length} rows
          </p>
        </div>

        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onOpenAnalysis}
          >
            <MessageSquareText size={14} />
            Ask AI Questions
          </button>
          <button
            type="button"
            className="btn btn-danger-outline btn-sm"
            onClick={() => onRemoveDataset(dataset.id)}
            disabled={isDeleting}
          >
            <Trash2 size={14} />
            {isDeleting ? 'Removing...' : 'Remove'}
          </button>
        </div>
      </div>

      <div className="metadata-grid">
        <div className="meta-box">
          <div className="meta-box-label">Total Rows</div>
          <div className="meta-box-value">{dataset.row_count?.toLocaleString()}</div>
        </div>
        <div className="meta-box">
          <div className="meta-box-label">Total Columns</div>
          <div className="meta-box-value">{dataset.column_count}</div>
        </div>
        <div className="meta-box">
          <div className="meta-box-label">Missing Values</div>
          <div className="meta-box-value">
            {dataset.total_missing_values?.toLocaleString() ?? 0}
          </div>
        </div>
        <div className="meta-box">
          <div className="meta-box-label">Duplicate Rows</div>
          <div className="meta-box-value">
            {dataset.duplicate_rows?.toLocaleString() ?? 0}
          </div>
        </div>
      </div>

      <div className="section-label">Detected Columns &amp; Types</div>
      <div className="column-tags">
        {columns.map((col) => (
          <div key={col.name} className="column-chip">
            <strong>{col.name}</strong>
            <span className="column-chip-type">({col.dtype})</span>
            {col.missing_count > 0 && (
              <span className="column-chip-missing">{col.missing_count} missing</span>
            )}
          </div>
        ))}
      </div>

      <div className="section-label">Data Preview (First 10 Rows)</div>
      {previewRows.length === 0 ? (
        <div className="alert">No preview rows available for this dataset.</div>
      ) : (
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                {columnNames.map((colName) => (
                  <th key={colName}>{colName}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {previewRows.map((row, idx) => (
                <tr key={idx}>
                  {columnNames.map((colName) => (
                    <td key={colName}>
                      {row[colName] === null || row[colName] === undefined || row[colName] === ''
                        ? '—'
                        : String(row[colName])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
