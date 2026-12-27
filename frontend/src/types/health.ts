export interface HealthStatusResponse {
  name: string;
  status: 'healthy';
  version: string;
}

export type ConnectionState = 'checking' | 'connected' | 'unavailable';
