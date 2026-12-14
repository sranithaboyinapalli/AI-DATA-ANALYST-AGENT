import React, { useRef, useState } from 'react';
import { Upload, FileText, CheckCircle2, Info, AlertCircle } from 'lucide-react';

const ALLOWED_EXTENSIONS = ['.csv', '.xlsx', '.xls'];
const MAX_FILE_SIZE_MB = 20;

/**
 * Clean drag-and-drop dataset upload component for CSV and Excel files.
 */
export default function FileUpload({ onUpload, isUploading, hasActiveDataset }) {
  const fileInputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState('');

  function validateAndSubmit(file) {
    setValidationError('');
    if (!file) return;

    const lowerName = file.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!hasValidExt) {
      setValidationError(
        `Unsupported file format. Please upload a CSV (.csv) or Excel (.xlsx, .xls) file.`
      );
      return;
    }

    const sizeMb = file.size / (1024 * 1024);
    if (sizeMb > MAX_FILE_SIZE_MB) {
      setValidationError(
        `File is too large (${sizeMb.toFixed(1)} MB). Maximum allowed size is ${MAX_FILE_SIZE_MB} MB.`
      );
      return;
    }

    if (file.size === 0) {
      setValidationError('The selected file is empty (0 bytes).');
      return;
    }

    onUpload(file);
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer?.files?.[0];
    validateAndSubmit(file);
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0];
    validateAndSubmit(file);
    event.target.value = '';
  }

  return (
    <div className="dashboard-stack">
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">
              {hasActiveDataset ? 'Upload or Replace Dataset' : 'Dataset Upload'}
            </h2>
            <p className="card-subtitle">
              Upload a CSV or Excel file with column headers in the first row.
            </p>
          </div>
          <span className="badge">Max {MAX_FILE_SIZE_MB} MB</span>
        </div>

        {validationError && (
          <div className="alert alert-error" style={{ marginBottom: '14px' }}>
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
            <span>{validationError}</span>
          </div>
        )}

        <div
          className={`upload-dropzone ${isDragging ? 'dragging' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => !isUploading && fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            onChange={handleFileChange}
            style={{ display: 'none' }}
            disabled={isUploading}
          />
          <div className="upload-icon-circle">
            <Upload size={22} />
          </div>
          <div className="upload-title">
            {isUploading
              ? 'Uploading and inspecting dataset...'
              : 'Drop your CSV or Excel file here'}
          </div>
          <div className="upload-subtitle">
            or click to browse your files (.csv, .xlsx, .xls)
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={isUploading}
            onClick={(e) => {
              e.stopPropagation();
              fileInputRef.current?.click();
            }}
          >
            <FileText size={15} />
            {isUploading ? 'Processing...' : 'Choose File'}
          </button>
        </div>
      </div>

      <div className="two-col-grid">
        <div className="card">
          <div className="info-card-heading">
            <CheckCircle2 size={16} color="var(--accent)" />
            <span>Supported Format</span>
          </div>
          <ul className="info-list">
            <li>First row must contain clear column headers</li>
            <li>Supports CSV (.csv) and Excel (.xlsx, .xls) files</li>
            <li>Numeric, categorical, and date columns are auto-detected</li>
            <li>Missing values and duplicate rows are checked automatically</li>
          </ul>
        </div>

        <div className="card">
          <div className="info-card-heading">
            <Info size={16} color="var(--accent)" />
            <span>Tips for Best Results</span>
          </div>
          <ul className="info-list">
            <li>Use descriptive column names like Sales, Region, or Order Date</li>
            <li>Ensure dates follow a consistent format across rows</li>
            <li>Keep summary or total rows out of raw data tables</li>
            <li>Ask follow-up questions in the workspace to drill deeper</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
