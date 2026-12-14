import React from 'react';
import {
  BarChart3,
  LayoutDashboard,
  MessageSquareText,
  History,
  Settings,
  Database,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'analysis', label: 'Analyze Data', icon: MessageSquareText },
  { id: 'history', label: 'History', icon: History },
  { id: 'settings', label: 'Settings', icon: Settings },
];

/**
 * Left navigation sidebar with active dataset summary.
 */
export default function Sidebar({
  activePage,
  onNavigate,
  activeDataset,
  isOpen,
  onClose,
}) {
  return (
    <>
      <div
        className={`sidebar-backdrop ${isOpen ? 'open' : ''}`}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
        <div className="sidebar-top">
          <div className="brand-row">
            <div className="brand-icon">
              <BarChart3 size={20} />
            </div>
            <div>
              <div className="brand-title">AI Data Analyst</div>
              <div className="brand-subtitle">Natural Language BI</div>
            </div>
          </div>

          <nav className="nav-list" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activePage === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`nav-item ${isActive ? 'active' : ''}`}
                  onClick={() => {
                    onNavigate(item.id);
                    onClose();
                  }}
                >
                  <Icon size={17} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="sidebar-footer">
          <div className="sidebar-dataset-label">Active Dataset</div>
          <div className="sidebar-dataset-box">
            {activeDataset ? (
              <>
                <div className="sidebar-dataset-name" title={activeDataset.file_name}>
                  {activeDataset.file_name}
                </div>
                <div className="sidebar-dataset-meta">
                  {activeDataset.row_count?.toLocaleString()} rows &middot;{' '}
                  {activeDataset.column_count} cols
                </div>
              </>
            ) : (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  color: 'var(--text-muted)',
                  fontSize: '12px',
                }}
              >
                <Database size={14} />
                <span>No dataset selected</span>
              </div>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
