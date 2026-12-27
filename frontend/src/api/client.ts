import axios, { AxiosError, AxiosHeaders } from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.trim() || '/api';

let inMemoryCsrfToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

export function clearCsrfToken(): void {
  inMemoryCsrfToken = null;
}

export function registerUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  withCredentials: true,
  headers: {
    Accept: 'application/json',
    'Content-Type': 'application/json',
  },
});

const MUTATION_METHODS = new Set(['post', 'put', 'patch', 'delete']);

apiClient.interceptors.request.use((config) => {
  const method = (config.method ?? 'get').toLowerCase();
  const headers = AxiosHeaders.from(config.headers);

  if (config.data instanceof FormData) {
    headers.delete('Content-Type');
  }

  if (MUTATION_METHODS.has(method) && inMemoryCsrfToken) {
    headers.set('X-CSRF-Token', inMemoryCsrfToken);
  }

  config.headers = headers;
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const requestUrl = error.config?.url ?? '';
      const isAuthBootstrapOrCredentialCheck =
        requestUrl.includes('/auth/login') ||
        requestUrl.includes('/auth/register') ||
        requestUrl.includes('/auth/me') ||
        requestUrl.includes('/auth/csrf');

      if (!isAuthBootstrapOrCredentialCheck && unauthorizedHandler) {
        unauthorizedHandler();
      }
    }
    return Promise.reject(error);
  },
);

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{
      detail?: string | Array<{ msg?: string }>;
    }>;

    if (axiosError.code === 'ECONNABORTED') {
      return 'The backend request timed out. Please verify the API server is running.';
    }

    if (axiosError.response) {
      const detail = axiosError.response.data?.detail;
      if (typeof detail === 'string' && detail.trim()) {
        return detail;
      }
      if (Array.isArray(detail) && detail.length > 0 && detail[0]?.msg) {
        return detail[0].msg;
      }
      return `Backend responded with HTTP ${axiosError.response.status}.`;
    }

    if (axiosError.request) {
      return 'Unable to reach the CivicPulse backend service. Ensure FastAPI is running on port 8000.';
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return 'An unexpected network error occurred while contacting the backend.';
}
