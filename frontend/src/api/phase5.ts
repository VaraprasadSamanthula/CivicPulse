import { apiClient } from './client';
import type {
  ComplaintImageItem,
  ComplaintListResponse,
  ComplaintPriority,
  ComplaintStatus,
} from '../types/complaints';
import type {
  AdminComplaintDetail,
  AdminDashboardData,
  CategoryManageItem,
  DepartmentManageItem,
  FieldWorkerManageItem,
  NotificationItem,
  NotificationListResponse,
  WorkerDashboardData,
  WorkerTaskDetail,
  WorkerTaskSummary,
} from '../types/phase5';

// --- Notifications ---

export async function fetchNotifications(params?: {
  unread_only?: boolean;
  limit?: number;
}): Promise<NotificationListResponse> {
  const response = await apiClient.get<NotificationListResponse>('/notifications', {
    params,
  });
  return response.data;
}

export async function markNotificationRead(
  notificationId: string,
): Promise<NotificationItem> {
  const response = await apiClient.post<NotificationItem>(
    `/notifications/${notificationId}/read`,
    {},
  );
  return response.data;
}

export async function markAllNotificationsRead(): Promise<{
  updated_count: number;
  unread_count: number;
}> {
  const response = await apiClient.post<{
    updated_count: number;
    unread_count: number;
  }>('/notifications/read-all', {});
  return response.data;
}

// --- Administrator Portal ---

export async function fetchAdminDashboard(): Promise<AdminDashboardData> {
  const response = await apiClient.get<AdminDashboardData>('/admin/dashboard');
  return response.data;
}

export async function fetchAdminComplaints(params: {
  search?: string;
  category_id?: string;
  department_id?: string;
  priority?: ComplaintPriority | '';
  status?: ComplaintStatus | '';
  overdue_only?: boolean;
  reopened_only?: boolean;
  sort?: 'priority_desc' | 'newest' | 'oldest' | 'due_soon';
  page?: number;
  page_size?: number;
}): Promise<ComplaintListResponse> {
  const query: Record<string, string | number | boolean> = {
    sort: params.sort ?? 'priority_desc',
    page: params.page ?? 1,
    page_size: params.page_size ?? 15,
  };
  if (params.search?.trim()) query.search = params.search.trim();
  if (params.category_id) query.category_id = params.category_id;
  if (params.department_id) query.department_id = params.department_id;
  if (params.priority) query.priority = params.priority;
  if (params.status) query.status = params.status;
  if (params.overdue_only) query.overdue_only = true;
  if (params.reopened_only) query.reopened_only = true;
  const response = await apiClient.get<ComplaintListResponse>('/admin/complaints', {
    params: query,
  });
  return response.data;
}

export async function fetchAdminComplaintDetail(
  complaintId: string,
): Promise<AdminComplaintDetail> {
  const response = await apiClient.get<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}`,
  );
  return response.data;
}

export async function triageAdminComplaint(
  complaintId: string,
  payload: {
    action: 'start_review' | 'transfer_department' | 'reject' | 'update_notes';
    department_id?: string | null;
    confirmed_severity?: ComplaintPriority | null;
    reason?: string | null;
    internal_notes?: string | null;
  },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/triage`,
    payload,
  );
  return response.data;
}

export async function updateAdminPriority(
  complaintId: string,
  payload: {
    confirmed_severity?: ComplaintPriority | null;
    override_priority?: ComplaintPriority | null;
    reason: string;
    recalculate_only?: boolean;
  },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/priority`,
    payload,
  );
  return response.data;
}

export async function linkAdminDuplicate(
  complaintId: string,
  payload: { canonical_complaint_id: string; reason: string },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/duplicate-link`,
    payload,
  );
  return response.data;
}

export async function unlinkAdminDuplicate(
  complaintId: string,
  payload: { reason: string },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/duplicate-unlink`,
    payload,
  );
  return response.data;
}

export async function updateAdminDueDate(
  complaintId: string,
  payload: { due_at: string; reason: string },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.patch<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/due-date`,
    payload,
  );
  return response.data;
}

export async function assignAdminComplaint(
  complaintId: string,
  payload: {
    department_id: string;
    field_worker_id: string;
    notes?: string | null;
    due_at?: string | null;
    reassignment_reason?: string | null;
  },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/assign`,
    payload,
  );
  return response.data;
}

export async function verifyAdminResolution(
  complaintId: string,
  payload: {
    decision: 'approve' | 'return_for_correction';
    reason: string;
  },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/verify-resolution`,
    payload,
  );
  return response.data;
}

export async function decideAdminReopen(
  complaintId: string,
  payload: {
    decision: 'approve' | 'reject';
    reason: string;
  },
): Promise<AdminComplaintDetail> {
  const response = await apiClient.post<AdminComplaintDetail>(
    `/admin/complaints/${complaintId}/reopen-decision`,
    payload,
  );
  return response.data;
}

export async function fetchAdminDepartments(): Promise<DepartmentManageItem[]> {
  const response = await apiClient.get<DepartmentManageItem[]>('/admin/departments');
  return response.data;
}

export async function createAdminDepartment(payload: {
  name: string;
  description: string;
}): Promise<DepartmentManageItem> {
  const response = await apiClient.post<DepartmentManageItem>(
    '/admin/departments',
    payload,
  );
  return response.data;
}

export async function updateAdminDepartment(
  departmentId: string,
  payload: { name?: string; description?: string; is_active?: boolean },
): Promise<DepartmentManageItem> {
  const response = await apiClient.patch<DepartmentManageItem>(
    `/admin/departments/${departmentId}`,
    payload,
  );
  return response.data;
}

export async function fetchAdminCategories(): Promise<CategoryManageItem[]> {
  const response = await apiClient.get<CategoryManageItem[]>('/admin/categories');
  return response.data;
}

export async function createAdminCategory(payload: {
  name: string;
  name_te?: string | null;
  description: string;
  default_department_id: string;
  default_severity_weight: number;
  target_resolution_hours: number;
  requires_resolution_photo: boolean;
}): Promise<CategoryManageItem> {
  const response = await apiClient.post<CategoryManageItem>(
    '/admin/categories',
    payload,
  );
  return response.data;
}

export async function updateAdminCategory(
  categoryId: string,
  payload: Partial<{
    name: string;
    name_te: string | null;
    description: string;
    default_department_id: string;
    default_severity_weight: number;
    target_resolution_hours: number;
    requires_resolution_photo: boolean;
    is_active: boolean;
  }>,
): Promise<CategoryManageItem> {
  const response = await apiClient.patch<CategoryManageItem>(
    `/admin/categories/${categoryId}`,
    payload,
  );
  return response.data;
}

export async function fetchAdminWorkers(
  departmentId?: string,
): Promise<FieldWorkerManageItem[]> {
  const response = await apiClient.get<FieldWorkerManageItem[]>('/admin/workers', {
    params: departmentId ? { department_id: departmentId } : undefined,
  });
  return response.data;
}

export async function provisionAdminWorker(payload: {
  full_name: string;
  email: string;
  department_id: string;
  initial_password: string;
}): Promise<FieldWorkerManageItem> {
  const response = await apiClient.post<FieldWorkerManageItem>(
    '/admin/workers',
    payload,
  );
  return response.data;
}

export async function updateAdminWorker(
  workerId: string,
  payload: { department_id?: string; is_active?: boolean },
): Promise<FieldWorkerManageItem> {
  const response = await apiClient.patch<FieldWorkerManageItem>(
    `/admin/workers/${workerId}`,
    payload,
  );
  return response.data;
}

// --- Field Worker Portal ---

export async function fetchWorkerDashboard(): Promise<WorkerDashboardData> {
  const response = await apiClient.get<WorkerDashboardData>('/worker/dashboard');
  return response.data;
}

export async function fetchWorkerTasks(
  includeHistory = false,
): Promise<WorkerTaskSummary[]> {
  const response = await apiClient.get<WorkerTaskSummary[]>('/worker/tasks', {
    params: { include_history: includeHistory },
  });
  return response.data;
}

export async function fetchWorkerTaskDetail(
  complaintId: string,
): Promise<WorkerTaskDetail> {
  const response = await apiClient.get<WorkerTaskDetail>(
    `/worker/tasks/${complaintId}`,
  );
  return response.data;
}

export async function startWorkerTask(
  complaintId: string,
  remarks?: string,
): Promise<WorkerTaskDetail> {
  const response = await apiClient.post<WorkerTaskDetail>(
    `/worker/tasks/${complaintId}/start`,
    { remarks: remarks || null },
  );
  return response.data;
}

export async function uploadWorkerResolutionImage(
  complaintId: string,
  file: File,
  onProgress?: (percent: number) => void,
): Promise<ComplaintImageItem> {
  const formData = new FormData();
  formData.append('file', file);
  const response = await apiClient.post<ComplaintImageItem>(
    `/worker/tasks/${complaintId}/images`,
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

export async function submitWorkerResolution(
  complaintId: string,
  payload: {
    resolution_notes: string;
    image_ids: string[];
    photo_exception_reason?: string | null;
  },
): Promise<WorkerTaskDetail> {
  const response = await apiClient.post<WorkerTaskDetail>(
    `/worker/tasks/${complaintId}/submit-resolution`,
    payload,
  );
  return response.data;
}
