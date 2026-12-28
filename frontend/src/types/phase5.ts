import type {
  ComplaintImageItem,
  ComplaintPriority,
  ComplaintStatus,
  ComplaintSummary,
  FeedbackItem,
  ReopenRequestItem,
  ResolutionSubmissionStatus,
  StatusHistoryItem,
} from './complaints';

export interface NotificationItem {
  id: string;
  complaint_id: string | null;
  notification_type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
  total: number;
}

export interface AuditLogItem {
  id: string;
  complaint_id: string | null;
  entity_type: string;
  entity_id: string | null;
  actor_id: string;
  actor_name: string;
  actor_role: string;
  action_type: string;
  reason: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface AssignmentSummary {
  id: string;
  complaint_id: string;
  department_id: string;
  department_name: string;
  field_worker_id: string | null;
  field_worker_name: string | null;
  field_worker_email: string | null;
  assigned_by_id: string;
  assigned_by_name: string;
  assigned_at: string;
  completed_at: string | null;
  due_at: string | null;
  is_active: boolean;
  notes: string | null;
  reassignment_reason: string | null;
}

export interface ResolutionSubmissionItem {
  id: string;
  complaint_id: string;
  assignment_id: string;
  submitted_by_id: string;
  submitted_by_name: string;
  attempt_number: number;
  resolution_notes: string;
  photo_exception_reason: string | null;
  status: ResolutionSubmissionStatus;
  reviewed_by_id: string | null;
  reviewed_by_name: string | null;
  review_notes: string | null;
  submitted_at: string;
  reviewed_at: string | null;
  images: ComplaintImageItem[];
}

export interface DepartmentWorkloadItem {
  department_id: string;
  department_name: string;
  is_active: boolean;
  open_complaints: number;
  overdue_complaints: number;
  active_workers: number;
}

export interface AdminDashboardData {
  total_complaints: number;
  reported_complaints: number;
  awaiting_triage_complaints: number;
  assigned_complaints: number;
  in_progress_complaints: number;
  pending_verification_complaints: number;
  resolved_complaints: number;
  reopened_complaints: number;
  overdue_complaints: number;
  high_priority_complaints: number;
  active_field_workers: number;
  department_workload: DepartmentWorkloadItem[];
  recent_complaints: ComplaintSummary[];
  priority_queue: ComplaintSummary[];
  verification_queue: ComplaintSummary[];
}

export interface PriorityBreakdown {
  rule_version: string;
  total_score: number;
  suggested_priority: ComplaintPriority;
  factors: {
    category_severity: { score: number; max: number };
    confirmed_severity: { score: number; max: number; confirmed_level: string };
    impact_and_target: {
      score: number;
      max: number;
      target_resolution_hours: number;
      is_overdue: boolean;
    };
    complaint_age: { score: number; max: number; age_hours: number };
    community_support: { score: number; max: number; support_count: number };
    reopened_factor: { score: number; max: number; reopened_count: number };
  };
  calculated_at: string;
}

export interface AdminComplaintDetail extends ComplaintSummary {
  description: string;
  citizen_id: string;
  citizen_name: string;
  citizen_email: string;
  latitude: number;
  longitude: number;
  confirmed_severity: ComplaintPriority | null;
  suggested_priority: ComplaintPriority;
  priority_score: number;
  priority_breakdown: PriorityBreakdown | null;
  priority_override_reason: string | null;
  priority_updated_at: string | null;
  due_at: string | null;
  is_overdue: boolean;
  reopened_count: number;
  reopened_at: string | null;
  rejected_reason: string | null;
  internal_notes: string | null;
  duplicate_of_id: string | null;
  duplicate_link_reason: string | null;
  duplicate_linked_at: string | null;
  requires_resolution_photo: boolean;
  images: ComplaintImageItem[];
  status_history: StatusHistoryItem[];
  assignments: AssignmentSummary[];
  resolution_submissions: ResolutionSubmissionItem[];
  feedback_entries: FeedbackItem[];
  reopen_requests: ReopenRequestItem[];
  audit_logs: AuditLogItem[];
}

export interface DepartmentManageItem {
  id: string;
  name: string;
  description: string;
  is_active: boolean;
  active_workers_count: number;
  open_complaints_count: number;
  created_at: string;
  updated_at: string;
}

export interface CategoryManageItem {
  id: string;
  name: string;
  name_te: string | null;
  description: string;
  default_department_id: string | null;
  default_department_name: string | null;
  default_severity_weight: number;
  target_resolution_hours: number;
  requires_resolution_photo: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface FieldWorkerManageItem {
  id: string;
  full_name: string;
  email: string;
  department_id: string | null;
  department_name: string | null;
  is_active: boolean;
  must_change_password: boolean;
  active_task_count: number;
  completed_task_count: number;
  created_at: string;
}

export interface WorkerTaskSummary {
  assignment_id: string;
  complaint_id: string;
  reference_code: string;
  title: string;
  category_name: string;
  category_name_te: string | null;
  department_name: string;
  status: ComplaintStatus;
  priority: ComplaintPriority;
  address_text: string | null;
  due_at: string | null;
  is_overdue: boolean;
  assigned_at: string;
  completed_at: string | null;
  is_active: boolean;
  notes: string | null;
}

export interface WorkerTaskDetail extends WorkerTaskSummary {
  description: string;
  latitude: number;
  longitude: number;
  requires_resolution_photo: boolean;
  reported_images: ComplaintImageItem[];
  resolution_images: ComplaintImageItem[];
  resolution_submissions: ResolutionSubmissionItem[];
  status_history: StatusHistoryItem[];
}

export interface WorkerDashboardData {
  department_name?: string | null;
  assigned_complaints: number;
  pending_tasks: number;
  in_progress_tasks: number;
  awaiting_verification_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  active_tasks: WorkerTaskSummary[];
}
