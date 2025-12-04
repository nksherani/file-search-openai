import axios, { AxiosError } from 'axios';
import type {
  FileUploadResponse,
  FileDeleteResponse,
  FileListResponse,
  SearchRequest,
  SearchResponse,
  HealthResponse,
} from '../types/api';

const API_BASE_URL = '/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Error handler
const handleApiError = (error: unknown): never => {
  if (error instanceof AxiosError) {
    const message = error.response?.data?.detail || error.message || 'An error occurred';
    throw new Error(message);
  }
  throw error;
};

// Health check
export const checkHealth = async (): Promise<HealthResponse> => {
  try {
    const response = await api.get<HealthResponse>('/health');
    return response.data;
  } catch (error) {
    return handleApiError(error);
  }
};

// Upload file
export const uploadFile = async (file: File): Promise<FileUploadResponse> => {
  try {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post<FileUploadResponse>('/files/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  } catch (error) {
    return handleApiError(error);
  }
};

// Delete file
export const deleteFile = async (fileId: string): Promise<FileDeleteResponse> => {
  try {
    const response = await api.delete<FileDeleteResponse>(`/files/${fileId}`);
    return response.data;
  } catch (error) {
    return handleApiError(error);
  }
};

// List files
export const listFiles = async (): Promise<FileListResponse> => {
  try {
    const response = await api.get<FileListResponse>('/files');
    return response.data;
  } catch (error) {
    return handleApiError(error);
  }
};

// Download file
export const getDownloadUrl = (fileId: string): string => {
  return `${API_BASE_URL}/files/${fileId}/download`;
};

// Search files
export const searchFiles = async (request: SearchRequest): Promise<SearchResponse> => {
  try {
    const response = await api.post<SearchResponse>('/search', request);
    return response.data;
  } catch (error) {
    return handleApiError(error);
  }
};

