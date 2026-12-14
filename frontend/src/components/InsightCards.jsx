import React from 'react';
import { Lightbulb } from 'lucide-react';

/**
 * Displays data-backed automated insights generated for the selected dataset.
 */
export default function InsightCards({ insights, isLoading }) {
  if (isLoading) {
    return (
      <div className="card">
        <div className="info-card-heading" style={{ marginBottom: 0 }}>
          <Lightbulb size={16} color="var(--accent)" />
          <span>Generating dataset insights from calculations...</span>
        </div>
      </div>
    );
  }

  if (!insights || insights.length === 0) {
    return null;
  }

  return (
    <div>
      <div className="section-label" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
        <Lightbulb size={14} color="var(--accent)" />
        <span>Automated Dataset Insights</span>
      </div>
      <div className="insights-grid">
        {insights.map((item, idx) => (
          <div key={idx} className="insight-card">
            <div className="insight-category">{item.category || 'Insight'}</div>
            <div className="insight-title">{item.title}</div>
            <div className="insight-detail">{item.detail}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
