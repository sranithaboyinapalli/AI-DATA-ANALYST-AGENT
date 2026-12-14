import axios from 'axios';

// Use VITE_API_BASE_URL in production (e.g. Render URL), or '/api' via Vite proxy in local dev.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

/**
 * Extracts a clean, user-friendly error message from Axios error responses.
 */
export function getErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (error?.response?.data?.detail) {
    const detail = error.response.data.detail;
    return typeof detail === 'string' ? detail : JSON.stringify(detail);
  }
  if (error?.code === 'ERR_NETWORK' || error?.message === 'Network Error') {
    return 'Cannot reach the backend server. Make sure the FastAPI server is running on port 8000.';
  }
  return error?.message || fallback;
}

export async function checkHealth() {
  const response = await apiClient.get('/api/health');
  return response.data;
}

export async function uploadDataset(file) {
  const formData = new FormData();
  formData.append('file', file);
  const response = await apiClient.post('/api/datasets/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function listDatasets() {
  const response = await apiClient.get('/api/datasets');
  return response.data;
}

export async function getDatasetDetails(datasetId) {
  const response = await apiClient.get(`/api/datasets/${datasetId}`);
  return response.data;
}

export async function deleteDataset(datasetId) {
  const response = await apiClient.delete(`/api/datasets/${datasetId}`);
  return response.data;
}

export async function getDatasetInsights(datasetId) {
  const response = await apiClient.get(`/api/datasets/${datasetId}/insights`);
  return response.data;
}

export async function askQuestion(datasetId, question) {
  const response = await apiClient.post('/api/analysis/ask', {
    dataset_id: datasetId,
    question,
  });
  return response.data;
}

export async function generateForecast(datasetId, dateColumn, targetColumn, periods) {
  const response = await apiClient.post('/api/analysis/forecast', {
    dataset_id: datasetId,
    date_column: dateColumn,
    target_column: targetColumn,
    periods: Number(periods),
  });
  return response.data;
}

export async function listHistory(datasetId = null) {
  const params = datasetId ? { dataset_id: datasetId } : {};
  const response = await apiClient.get('/api/history', { params });
  return response.data;
}

export async function deleteHistoryItem(historyId) {
  const response = await apiClient.delete(`/api/history/${historyId}`);
  return response.data;
}

export async function downloadPdfReport(datasetId) {
  const response = await apiClient.get(`/api/datasets/${datasetId}/report`, {
    responseType: 'blob',
  });
  return response.data;
}

export default apiClient;
