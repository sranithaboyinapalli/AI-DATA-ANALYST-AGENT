import React, { useEffect, useState } from 'react';
import {
  FileDown,
  TrendingUp,
  MessageSquareText,
  Upload,
  AlertTriangle,
  AlertCircle,
} from 'lucide-react';
import InsightCards from '../components/InsightCards';
import ChatInterface from '../components/ChatInterface';
import ChartDisplay from '../components/ChartDisplay';
import {
  askQuestion,
  downloadPdfReport,
  generateForecast,
  getDatasetInsights,
  getErrorMessage,
} from '../services/api';

/**
 * Main AI Analysis Workspace: Insights, Conversational Q&A, Forecasting, and PDF Export.
 */
export default function Analysis({
  datasets,
  activeDataset,
  onSelectDataset,
  onNavigate,
  pendingQuestion,
  onClearPendingQuestion,
  onAnalysisCompleted,
}) {
  const [activeTab, setActiveTab] = useState('qa');
  const [resultsByDataset, setResultsByDataset] = useState({});
  const [insights, setInsights] = useState([]);
  const [isLoadingInsights, setIsLoadingInsights] = useState(false);
  const [isAsking, setIsAsking] = useState(false);
  const [askError, setAskError] = useState('');
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);
  const [pdfError, setPdfError] = useState('');

  // Forecast form state
  const [dateColumn, setDateColumn] = useState('');
  const [targetColumn, setTargetColumn] = useState('');
  const [periods, setPeriods] = useState(3);
  const [forecastResult, setForecastResult] = useState(null);
  const [isForecasting, setIsForecasting] = useState(false);
  const [forecastError, setForecastError] = useState('');

  const datasetId = activeDataset?.id;
  const currentResults = datasetId ? resultsByDataset[datasetId] || [] : [];
  const columns = activeDataset?.columns || [];

  const numericColumns = columns.filter((c) => c.logical_type === 'numeric');
  const dateColumns = columns.filter((c) => c.logical_type === 'datetime');

  // Initialize forecast defaults and fetch dataset insights when dataset changes
  useEffect(() => {
    if (!datasetId) {
      setInsights([]);
      return;
    }

    setAskError('');
    setForecastError('');
    setPdfError('');
    setForecastResult(null);

    if (dateColumns.length > 0) {
      setDateColumn(dateColumns[0].name);
    } else if (columns.length > 0) {
      setDateColumn(columns[0].name);
    }

    if (numericColumns.length > 0) {
      setTargetColumn(numericColumns[0].name);
    } else {
      setTargetColumn('');
    }

    let cancelled = false;
    async function fetchInsights() {
      setIsLoadingInsights(true);
      try {
        const data = await getDatasetInsights(datasetId);
        if (!cancelled) {
          setInsights(data.insights || []);
        }
      } catch {
        if (!cancelled) {
          setInsights([]);
        }
      } finally {
        if (!cancelled) {
          setIsLoadingInsights(false);
        }
      }
    }

    fetchInsights();
    return () => {
      cancelled = true;
    };
  }, [datasetId]);

  // Run any quick question triggered from Dashboard
  useEffect(() => {
    if (pendingQuestion && datasetId) {
      const q = pendingQuestion;
      onClearPendingQuestion();
      setActiveTab('qa');
      handleAsk(q);
    }
  }, [pendingQuestion, datasetId]);

  async function handleAsk(questionText) {
    if (!datasetId) return;
    setIsAsking(true);
    setAskError('');
    try {
      const result = await askQuestion(datasetId, questionText);
      setResultsByDataset((prev) => ({
        ...prev,
        [datasetId]: [result, ...(prev[datasetId] || [])],
      }));
      onAnalysisCompleted();
    } catch (error) {
      setAskError(getErrorMessage(error, 'Failed to analyze question.'));
    } finally {
      setIsAsking(false);
    }
  }

  function handleClearThread() {
    if (!datasetId) return;
    setResultsByDataset((prev) => ({
      ...prev,
      [datasetId]: [],
    }));
  }

  async function handleForecastSubmit(event) {
    event.preventDefault();
    if (!datasetId || !dateColumn || !targetColumn) return;
    setIsForecasting(true);
    setForecastError('');
    try {
      const data = await generateForecast(datasetId, dateColumn, targetColumn, periods);
      setForecastResult(data);
    } catch (error) {
      setForecastError(getErrorMessage(error, 'Could not generate forecast.'));
    } finally {
      setIsForecasting(false);
    }
  }

  async function handleDownloadReport() {
    if (!datasetId) return;
    setIsDownloadingPdf(true);
    setPdfError('');
    try {
      const blob = await downloadPdfReport(datasetId);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      const baseName = (activeDataset?.file_name || 'dataset').replace(/\.[^/.]+$/, '');
      link.download = `${baseName}_analysis_report.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      setPdfError(getErrorMessage(error, 'Failed to download PDF report.'));
    } finally {
      setIsDownloadingPdf(false);
    }
  }

  if (!activeDataset) {
    return (
      <div className="card empty-state">
        <div className="empty-state-icon">
          <Upload size={20} />
        </div>
        <h3>No Dataset Selected</h3>
        <p>
          Upload a CSV or Excel dataset from the Dashboard first, then return here to ask
          questions and generate visualizations.
        </p>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => onNavigate('dashboard')}
        >
          Go to Upload
        </button>
      </div>
    );
  }

  const suggestedQuestions = activeDataset.suggested_questions || [];

  return (
    <div className="analysis-stack">
      {/* Toolbar */}
      <div className="card workspace-toolbar">
        <div className="dataset-selector-group">
          <label htmlFor="dataset-select" style={{ fontSize: '13px', fontWeight: 600 }}>
            Dataset:
          </label>
          <select
            id="dataset-select"
            className="select-input"
            value={datasetId}
            onChange={(e) => onSelectDataset(Number(e.target.value))}
          >
            {datasets.map((ds) => (
              <option key={ds.id} value={ds.id}>
                {ds.file_name} ({ds.row_count} rows)
              </option>
            ))}
          </select>

          <div className="tab-switcher" role="tablist">
            <button
              type="button"
              className={`tab-btn ${activeTab === 'qa' ? 'active' : ''}`}
              onClick={() => setActiveTab('qa')}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <MessageSquareText size={14} />
                Q&amp;A Workspace
              </span>
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === 'forecast' ? 'active' : ''}`}
              onClick={() => setActiveTab('forecast')}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <TrendingUp size={14} />
                Forecasting
              </span>
            </button>
          </div>
        </div>

        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={handleDownloadReport}
          disabled={isDownloadingPdf}
        >
          <FileDown size={15} />
          {isDownloadingPdf ? 'Generating PDF...' : 'Download PDF Report'}
        </button>
      </div>

      {pdfError && (
        <div className="alert alert-error">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>{pdfError}</span>
        </div>
      )}

      {activeTab === 'qa' ? (
        <>
          <InsightCards insights={insights} isLoading={isLoadingInsights} />
          <ChatInterface
            dataset={activeDataset}
            suggestedQuestions={suggestedQuestions}
            results={currentResults}
            onAsk={handleAsk}
            onClearThread={handleClearThread}
            isAsking={isAsking}
            errorMessage={askError}
          />
        </>
      ) : (
        <div className="analysis-stack">
          <div className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Basic Trend Forecasting</h2>
                <p className="card-subtitle">
                  Estimate upcoming values using historical monthly/period linear trend analysis.
                </p>
              </div>
              <span className="badge badge-warning">Estimate Only</span>
            </div>

            <div className="alert alert-warning" style={{ marginBottom: '16px' }}>
              <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
              <span>
                Forecast values are simple statistical estimates based on past linear trends, not
                guaranteed future outcomes.
              </span>
            </div>

            {numericColumns.length === 0 ? (
              <div className="alert alert-error">
                This dataset does not contain any numeric columns to forecast.
              </div>
            ) : (
              <form className="forecast-form" onSubmit={handleForecastSubmit}>
                <div className="form-field">
                  <label htmlFor="forecast-date-col">Date Column</label>
                  <select
                    id="forecast-date-col"
                    className="select-input"
                    value={dateColumn}
                    onChange={(e) => setDateColumn(e.target.value)}
                  >
                    {columns.map((col) => (
                      <option key={col.name} value={col.name}>
                        {col.name} ({col.logical_type})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="forecast-target-col">Numeric Value Column</label>
                  <select
                    id="forecast-target-col"
                    className="select-input"
                    value={targetColumn}
                    onChange={(e) => setTargetColumn(e.target.value)}
                  >
                    {numericColumns.map((col) => (
                      <option key={col.name} value={col.name}>
                        {col.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="forecast-periods">Periods Ahead (Months)</label>
                  <select
                    id="forecast-periods"
                    className="select-input"
                    value={periods}
                    onChange={(e) => setPeriods(Number(e.target.value))}
                  >
                    <option value={1}>1 Month</option>
                    <option value={3}>3 Months</option>
                    <option value={6}>6 Months</option>
                    <option value={12}>12 Months</option>
                  </select>
                </div>

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={isForecasting || !dateColumn || !targetColumn}
                >
                  <TrendingUp size={15} />
                  {isForecasting ? 'Forecasting...' : 'Generate Estimate'}
                </button>
              </form>
            )}

            {forecastError && (
              <div className="alert alert-error" style={{ marginTop: '14px' }}>
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
                <span>{forecastError}</span>
              </div>
            )}
          </div>

          {forecastResult && (
            <div className="card result-card">
              <div className="card-header" style={{ marginBottom: 0 }}>
                <div>
                  <h3 className="card-title">
                    Forecast Results: {forecastResult.target_column}
                  </h3>
                  <p className="card-subtitle">{forecastResult.disclaimer}</p>
                </div>
                <span className="badge">{forecastResult.method}</span>
              </div>

              <ChartDisplay chart={forecastResult.chart} />

              {forecastResult.forecast_rows?.length > 0 && (
                <div>
                  <div className="section-label">Estimated Upcoming Periods</div>
                  <div className="table-wrapper">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Period</th>
                          <th>Estimated {forecastResult.target_column}</th>
                          <th>Note</th>
                        </tr>
                      </thead>
                      <tbody>
                        {forecastResult.forecast_rows.map((row, idx) => (
                          <tr key={idx}>
                            <td>{row.period}</td>
                            <td>
                              {typeof row.predicted_value === 'number'
                                ? row.predicted_value.toLocaleString(undefined, {
                                    maximumFractionDigits: 2,
                                  })
                                : row.predicted_value}
                            </td>
                            <td>Statistical estimate</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
