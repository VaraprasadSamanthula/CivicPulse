import { apiClient } from './client';
import type {
  CategoryItem,
  CategorySuggestionPayload,
  CategorySuggestionResponse,
  CitizenDashboardData,
  ComplaintCreatePayload,
  ComplaintDetail,
  ComplaintImageItem,
  ComplaintListResponse,
  ComplaintStatus,
  DuplicateSuggestionsPayload,
  DuplicateSuggestionsResponse,
  FeedbackItem,
  NearbyCommunityResponse,
  ReopenRequestItem,
  SupportActionResponse,
  SupportedIssueItem,
} from '../types/complaints';

export async function fetchCategories(): Promise<CategoryItem[]> {
  const response = await apiClient.get<CategoryItem[]>('/categories');
  return response.data;
}

export async function fetchCitizenDashboard(): Promise<CitizenDashboardData> {
  const response = await apiClient.get<CitizenDashboardData>('/citizen/dashboard');
  return response.data;
}

export async function fetchCitizenComplaints(params: {
  search?: string;
  category_id?: string;
  status?: ComplaintStatus | '';
  sort?: 'newest' | 'oldest' | 'updated';
  page?: number;
  page_size?: number;
}): Promise<ComplaintListResponse> {
  const queryParams: Record<string, string | number> = {
    sort: params.sort ?? 'newest',
    page: params.page ?? 1,
    page_size: params.page_size ?? 10,
  };
  if (params.search?.trim()) {
    queryParams.search = params.search.trim();
  }
  if (params.category_id) {
    queryParams.category_id = params.category_id;
  }
  if (params.status) {
    queryParams.status = params.status;
  }
  const response = await apiClient.get<ComplaintListResponse>('/complaints', {
    params: queryParams,
  });
  return response.data;
}

export async function fetchComplaintDetail(complaintId: string): Promise<ComplaintDetail> {
  const response = await apiClient.get<ComplaintDetail>(`/complaints/${complaintId}`);
  return response.data;
}

export async function createComplaint(
  payload: ComplaintCreatePayload,
): Promise<ComplaintDetail> {
  const response = await apiClient.post<ComplaintDetail>('/complaints', payload);
  return response.data;
}

export async function fetchCategorySuggestions(
  payload: CategorySuggestionPayload,
  signal?: AbortSignal,
): Promise<CategorySuggestionResponse> {
  const response = await apiClient.post<CategorySuggestionResponse>(
    '/complaints/category-suggestions',
    payload,
    { signal },
  );
  return response.data;
}

export async function checkDuplicateSuggestions(
  payload: DuplicateSuggestionsPayload,
): Promise<DuplicateSuggestionsResponse> {
  const response = await apiClient.post<DuplicateSuggestionsResponse>(
    '/complaints/duplicate-suggestions',
    payload,
  );
  return response.data;
}

export async function uploadComplaintImage(
  complaintId: string,
  file: File,
  onProgress?: (percent: number) => void,
): Promise<ComplaintImageItem> {
  const formData = new FormData();
  formData.append('file', file);
  const response = await apiClient.post<ComplaintImageItem>(
    `/complaints/${complaintId}/images`,
    formData,
    {
      timeout: 30000,
      onUploadProgress: (event) => {
        if (onProgress && event.total && event.total > 0) {
          onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)));
        }
      },
    },
  );
  return response.data;
}

export async function fetchNearbyCommunityIssues(params: {
  latitude: number;
  longitude: number;
  radius_meters?: number;
  category_id?: string;
  status?: ComplaintStatus | '';
}): Promise<NearbyCommunityResponse> {
  const queryParams: Record<string, string | number> = {
    latitude: params.latitude,
    longitude: params.longitude,
  };
  if (params.radius_meters) {
    queryParams.radius_meters = params.radius_meters;
  }
  if (params.category_id) {
    queryParams.category_id = params.category_id;
  }
  if (params.status) {
    queryParams.status = params.status;
  }
  const response = await apiClient.get<NearbyCommunityResponse>('/community/nearby', {
    params: queryParams,
  });
  return response.data;
}

export async function supportComplaint(
  complaintId: string,
): Promise<SupportActionResponse> {
  const response = await apiClient.post<SupportActionResponse>(
    `/complaints/${complaintId}/support`,
    {},
  );
  return response.data;
}

export async function withdrawComplaintSupport(
  complaintId: string,
): Promise<SupportActionResponse> {
  const response = await apiClient.delete<SupportActionResponse>(
    `/complaints/${complaintId}/support`,
  );
  return response.data;
}

export async function fetchSupportedIssues(): Promise<SupportedIssueItem[]> {
  const response = await apiClient.get<SupportedIssueItem[]>('/citizen/supported');
  return response.data;
}

export async function submitComplaintFeedback(
  complaintId: string,
  payload: { rating: number; comment?: string | null },
): Promise<FeedbackItem> {
  const response = await apiClient.post<FeedbackItem>(
    `/complaints/${complaintId}/feedback`,
    payload,
  );
  return response.data;
}

export async function requestComplaintReopen(
  complaintId: string,
  payload: { reason: string },
): Promise<ReopenRequestItem> {
  const response = await apiClient.post<ReopenRequestItem>(
    `/complaints/${complaintId}/reopen-request`,
    payload,
  );
  return response.data;
}
