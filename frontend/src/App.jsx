import React, { useCallback, useEffect, useState } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import Dashboard from './pages/Dashboard';
import Analysis from './pages/Analysis';
import History from './pages/History';
import Settings from './pages/Settings';
import {
  deleteDataset,
  deleteHistoryItem,
  getDatasetDetails,
  getErrorMessage,
  listDatasets,
  listHistory,
  uploadDataset,
} from './services/api';

/**
 * Root application component coordinating navigation, active dataset, and API state.
 */
export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  const [datasets, setDatasets] = useState([]);
  const [activeDataset, setActiveDataset] = useState(null);
  const [history, setHistory] = useState([]);

  const [isUploading, setIsUploading] = useState(false);
  const [isDeletingDataset, setIsDeletingDataset] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [backendError, setBackendError] = useState('');
  const [pendingQuestion, setPendingQuestion] = useState('');

  const loadInitialData = useCallback(async () => {
    try {
      const [datasetRes, historyRes] = await Promise.all([listDatasets(), listHistory()]);
      const dsList = datasetRes.datasets || [];
      setDatasets(dsList);
      setHistory(historyRes.history || []);
      setBackendError('');

      if (dsList.length > 0) {
        const details = await getDatasetDetails(dsList[0].id);
        setActiveDataset(details);
      } else {
        setActiveDataset(null);
      }
    } catch (error) {
      setBackendError(
        getErrorMessage(
          error,
          'Backend server is not reachable yet. Start FastAPI on port 8000 to upload and analyze files.'
        )
      );
    }
  }, []);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  async function refreshHistory() {
    try {
      const historyRes = await listHistory();
      setHistory(historyRes.history || []);
    } catch {
      // Ignore transient refresh failure
    }
  }

  async function handleUploadDataset(file) {
    setIsUploading(true);
    setUploadError('');
    try {
      const uploaded = await uploadDataset(file);
      setActiveDataset(uploaded);
      const datasetRes = await listDatasets();
      setDatasets(datasetRes.datasets || []);
      setBackendError('');
    } catch (error) {
      setUploadError(getErrorMessage(error, 'Dataset upload failed.'));
    } finally {
      setIsUploading(false);
    }
  }

  async function handleSelectDataset(datasetId) {
    try {
      const details = await getDatasetDetails(datasetId);
      setActiveDataset(details);
    } catch (error) {
      setBackendError(getErrorMessage(error, 'Failed to load dataset details.'));
    }
  }

  async function handleDeleteDataset(datasetId) {
    setIsDeletingDataset(true);
    try {
      await deleteDataset(datasetId);
      const [datasetRes, historyRes] = await Promise.all([listDatasets(), listHistory()]);
      const remaining = datasetRes.datasets || [];
      setDatasets(remaining);
      setHistory(historyRes.history || []);

      if (activeDataset?.id === datasetId) {
        if (remaining.length > 0) {
          const nextDetails = await getDatasetDetails(remaining[0].id);
          setActiveDataset(nextDetails);
        } else {
          setActiveDataset(null);
        }
      }
    } catch (error) {
      setUploadError(getErrorMessage(error, 'Failed to remove dataset.'));
    } finally {
      setIsDeletingDataset(false);
    }
  }

  async function handleDeleteHistory(historyId) {
    try {
      await deleteHistoryItem(historyId);
      setHistory((prev) => prev.filter((item) => item.id !== historyId));
    } catch (error) {
      setBackendError(getErrorMessage(error, 'Failed to delete history record.'));
    }
  }

  function handleQuickAsk(questionText) {
    if (!activeDataset) return;
    setPendingQuestion(questionText);
    setActivePage('analysis');
  }

  async function handleSelectDatasetAndAnalyze(datasetId) {
    await handleSelectDataset(datasetId);
    setActivePage('analysis');
  }

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        activeDataset={activeDataset}
        isOpen={isSidebarOpen}
        onClose={() => setIsSidebarOpen(false)}
      />

      <div className="main-area">
        <Header
          activePage={activePage}
          activeDataset={activeDataset}
          onToggleMenu={() => setIsSidebarOpen((prev) => !prev)}
          onNavigate={setActivePage}
        />

        <main className="page-content">
          {activePage === 'dashboard' && (
            <Dashboard
              datasets={datasets}
              activeDataset={activeDataset}
              history={history}
              isUploading={isUploading}
              isDeletingDataset={isDeletingDataset}
              uploadError={uploadError}
              backendError={backendError}
              onUploadDataset={handleUploadDataset}
              onSelectDataset={handleSelectDataset}
              onDeleteDataset={handleDeleteDataset}
              onNavigate={setActivePage}
              onQuickAsk={handleQuickAsk}
            />
          )}

          {activePage === 'analysis' && (
            <Analysis
              datasets={datasets}
              activeDataset={activeDataset}
              onSelectDataset={handleSelectDataset}
              onNavigate={setActivePage}
              pendingQuestion={pendingQuestion}
              onClearPendingQuestion={() => setPendingQuestion('')}
              onAnalysisCompleted={refreshHistory}
            />
          )}

          {activePage === 'history' && (
            <History
              history={history}
              datasets={datasets}
              onDeleteHistory={handleDeleteHistory}
              onSelectDatasetAndAnalyze={handleSelectDatasetAndAnalyze}
            />
          )}

          {activePage === 'settings' && <Settings />}
        </main>
      </div>
    </div>
  );
}
