import { apiClient } from './client';
import type {
  AnalyticsGranularity,
  AnalyticsOverviewData,
  AnalyticsTrendsData,
  CategoryAnalyticsData,
  DepartmentAnalyticsData,
  FeedbackAnalyticsData,
  HotspotAnalyticsData,
  HotspotStatusScope,
  SlaAnalyticsData,
  WorkerAnalyticsData,
} from '../types/analytics';

export interface AnalyticsQueryParams {
  date_from?: string;
  date_to?: string;
  category_id?: string;
  department_id?: string;
  granularity?: AnalyticsGranularity;
}

export interface HotspotQueryParams extends AnalyticsQueryParams {
  status_scope?: HotspotStatusScope;
  grid_size_meters?: number;
  min_lat?: number;
  max_lat?: number;
  min_lon?: number;
  max_lon?: number;
}

function cleanParams(params: AnalyticsQueryParams | HotspotQueryParams): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      out[k] = v as string | number;
    }
  }
  return out;
}

export async function fetchAnalyticsOverview(
  params: AnalyticsQueryParams = {},
): Promise<AnalyticsOverviewData> {
  const res = await apiClient.get<AnalyticsOverviewData>('/admin/analytics/overview', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchAnalyticsTrends(
  params: AnalyticsQueryParams = {},
): Promise<AnalyticsTrendsData> {
  const res = await apiClient.get<AnalyticsTrendsData>('/admin/analytics/trends', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchDepartmentAnalytics(
  params: AnalyticsQueryParams = {},
): Promise<DepartmentAnalyticsData> {
  const res = await apiClient.get<DepartmentAnalyticsData>('/admin/analytics/departments', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchCategoryAnalytics(
  params: AnalyticsQueryParams = {},
): Promise<CategoryAnalyticsData> {
  const res = await apiClient.get<CategoryAnalyticsData>('/admin/analytics/categories', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchSlaAnalytics(
  params: AnalyticsQueryParams = {},
): Promise<SlaAnalyticsData> {
  const res = await apiClient.get<SlaAnalyticsData>('/admin/analytics/sla', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchFeedbackAnalytics(
  params: AnalyticsQueryParams = {},
): Promise<FeedbackAnalyticsData> {
  const res = await apiClient.get<FeedbackAnalyticsData>('/admin/analytics/feedback', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchWorkerAnalytics(
  params: AnalyticsQueryParams = {},
): Promise<WorkerAnalyticsData> {
  const res = await apiClient.get<WorkerAnalyticsData>('/admin/analytics/workers', {
    params: cleanParams(params),
  });
  return res.data;
}

export async function fetchHotspotAnalytics(
  params: HotspotQueryParams = {},
): Promise<HotspotAnalyticsData> {
  const res = await apiClient.get<HotspotAnalyticsData>('/admin/analytics/hotspots', {
    params: cleanParams(params),
  });
  return res.data;
}
