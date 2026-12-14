import React from 'react';
import { CheckCircle2, Cpu } from 'lucide-react';
import ChartDisplay from './ChartDisplay';

/**
 * Formats numeric cell values cleanly without altering strings.
 */
function formatCell(value) {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'number') {
    return Number.isInteger(value)
      ? value.toLocaleString()
      : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
  }
  return String(value);
}

/**
 * Renders the structured result of a single AI data analysis question.
 */
export default function AnalysisResult({ result }) {
  if (!result) return null;

  const kpis = result.kpis || [];
  const tableRows = result.table_rows || [];
  const findings = result.findings || [];
  const tableColumns = tableRows.length > 0 ? Object.keys(tableRows[0]) : [];

  return (
    <div className="card result-card">
      <div className="result-question-bar">
        <div>
          <div className="section-label" style={{ marginBottom: '2px' }}>
            Question
          </div>
          <div className="result-question-text">{result.question}</div>
        </div>
        {result.created_at && (
          <span className="badge">
            {new Date(result.created_at).toLocaleString()}
          </span>
        )}
      </div>

      <div className="result-short-answer">
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '2px' }}>
          <CheckCircle2 size={15} color="var(--accent)" />
          <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--accent)' }}>
            Summary Answer
          </span>
        </div>
        <div>{result.short_answer}</div>
      </div>

      {kpis.length > 0 && (
        <div>
          <div className="section-label">Calculated Metrics</div>
          <div className="kpi-grid">
            {kpis.map((kpi, idx) => (
              <div key={idx} className="kpi-box">
                <div className="kpi-label">{kpi.label}</div>
                <div className="kpi-value">{formatCell(kpi.value)}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {result.chart && result.chart.type !== 'none' && (
        <ChartDisplay chart={result.chart} />
      )}

      {tableRows.length > 0 && (
        <div>
          <div className="section-label">Calculated Result Table</div>
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  {tableColumns.map((col) => (
                    <th key={col}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {tableRows.map((row, rIdx) => (
                  <tr key={rIdx}>
                    {tableColumns.map((col) => (
                      <td key={col}>{formatCell(row[col])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="result-two-col">
        <div>
          <div className="section-label">Explanation</div>
          <p className="explanation-text">{result.explanation}</p>
        </div>

        {findings.length > 0 && (
          <div>
            <div className="section-label">Key Findings</div>
            <ul className="findings-list">
              {findings.map((finding, idx) => (
                <li key={idx}>{finding}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="method-footer">
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
          <Cpu size={14} />
          <strong>Analysis Method:</strong> {result.method || 'Pandas Aggregation'}
        </span>
        {result.dataset_name && <span>Dataset: {result.dataset_name}</span>}
      </div>
    </div>
  );
}
