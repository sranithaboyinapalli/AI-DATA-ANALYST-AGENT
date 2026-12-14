import React from 'react';
import { Menu, Upload, MessageSquareText, FileSpreadsheet } from 'lucide-react';

const PAGE_TITLES = {
  dashboard: {
    title: 'Dashboard Overview',
    subtitle: 'Upload a dataset, inspect its structure, and start asking questions.',
  },
  analysis: {
    title: 'AI Analysis Workspace',
    subtitle: 'Ask natural language questions, explore insights, and generate forecasts.',
  },
  history: {
    title: 'Analysis History',
    subtitle: 'Review, reopen, or clean up your past dataset analyses.',
  },
  settings: {
    title: 'System & API Settings',
    subtitle: 'Verify backend connectivity, Gemini integration status, and upload limits.',
  },
};

/**
 * Top sticky header showing page context and quick actions.
 */
export default function Header({
  activePage,
  activeDataset,
  onToggleMenu,
  onNavigate,
}) {
  const info = PAGE_TITLES[activePage] || PAGE_TITLES.dashboard;

  return (
    <header className="top-header">
      <div className="header-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onToggleMenu}
          aria-label="Toggle navigation menu"
        >
          <Menu size={18} />
        </button>
        <div>
          <h1 className="header-title">{info.title}</h1>
          <p className="header-subtitle">{info.subtitle}</p>
        </div>
      </div>

      <div className="header-actions">
        {activeDataset && (
          <span className="badge badge-accent" title={activeDataset.file_name}>
            <FileSpreadsheet size={13} />
            {activeDataset.file_name}
          </span>
        )}
        {activePage !== 'dashboard' && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onNavigate('dashboard')}
          >
            <Upload size={14} />
            Upload Dataset
          </button>
        )}
        {activeDataset && activePage !== 'analysis' && (
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => onNavigate('analysis')}
          >
            <MessageSquareText size={14} />
            Open Workspace
          </button>
        )}
      </div>
    </header>
  );
}
