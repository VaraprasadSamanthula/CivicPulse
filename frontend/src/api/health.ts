import { apiClient } from './client';
import type { HealthStatusResponse } from '../types/health';

export async function fetchHealthStatus(
  signal?: AbortSignal,
): Promise<HealthStatusResponse> {
  const response = await apiClient.get<HealthStatusResponse>('/health', {
    signal,
  });
  return response.data;
}
