export const DEFAULT_MAP_CENTER: [number, number] = [17.385, 78.4867];

export type ComplaintStatus =
  | 'REPORTED'
  | 'UNDER_REVIEW'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'PENDING_VERIFICATION'
  | 'RESOLVED'
  | 'CLOSED'
  | 'REOPENED'
  | 'REJECTED'
  | 'DUPLICATE';

export type ReopenRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED';
export type ResolutionSubmissionStatus = 'PENDING_VERIFICATION' | 'APPROVED' | 'REJECTED';

export type ComplaintPriority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type ImagePurpose = 'REPORTED_EVIDENCE' | 'RESOLUTION_EVIDENCE';

export interface CategoryItem {
  id: string;
  name: string;
  name_te?: string | null;
  description: string;
  default_department_id: string | null;
  default_department_name: string | null;
  target_resolution_hours?: number;
  requires_resolution_photo?: boolean;
}

export interface ComplaintImageItem {
  id: string;
  complaint_id: string;
  content_type: string;
  file_size_bytes: number;
  width: number | null;
  height: number | null;
  purpose: ImagePurpose;
  image_url: string;
  created_at: string;
}

export interface StatusHistoryItem {
  id: string;
  previous_status: ComplaintStatus | null;
  new_status: ComplaintStatus;
  remarks: string | null;
  created_at: string;
}

export interface ComplaintSummary {
  id: string;
  reference_code: string;
  title: string;
  status: ComplaintStatus;
  priority: ComplaintPriority;
  category_id: string;
  category_name: string;
  department_id: string | null;
  department_name: string | null;
  address_text: string | null;
  is_community_visible: boolean;
  support_count: number;
  image_count: number;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

export interface FeedbackItem {
  id: string;
  complaint_id: string;
  citizen_id: string;
  resolution_cycle: number;
  rating: number;
  comment: string | null;
  created_at: string;
}

export interface ReopenRequestItem {
  id: string;
  complaint_id: string;
  requested_by_id: string;
  reason: string;
  status: ReopenRequestStatus;
  review_reason: string | null;
  created_at: string;
  reviewed_at: string | null;
}

export interface ComplaintDetail extends ComplaintSummary {
  description: string;
  latitude: number;
  longitude: number;
  duplicate_of_id: string | null;
  due_at?: string | null;
  is_overdue?: boolean;
  reopened_count?: number;
  rejected_reason?: string | null;
  duplicate_link_reason?: string | null;
  approved_resolution_notes?: string | null;
  can_submit_feedback?: boolean;
  can_request_reopen?: boolean;
  feedback_entries?: FeedbackItem[];
  reopen_requests?: ReopenRequestItem[];
  images: ComplaintImageItem[];
  status_history: StatusHistoryItem[];
}

export interface ComplaintListResponse {
  items: ComplaintSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface RecentStatusUpdate {
  complaint_id: string;
  reference_code: string;
  complaint_title: string;
  previous_status: ComplaintStatus | null;
  new_status: ComplaintStatus;
  remarks: string | null;
  created_at: string;
}

export interface CitizenDashboardData {
  total_complaints: number;
  pending_complaints: number;
  in_progress_complaints: number;
  resolved_complaints: number;
  supported_complaints_count: number;
  recent_complaints: ComplaintSummary[];
  recent_updates: RecentStatusUpdate[];
}

export interface ComplaintCreatePayload {
  title: string;
  description: string;
  category_id: string;
  latitude: number;
  longitude: number;
  address_text?: string | null;
  is_community_visible: boolean;
  client_submission_key: string;
}

export interface DuplicateSuggestionsPayload {
  category_id: string;
  latitude: number;
  longitude: number;
  title?: string;
  description?: string;
}

export interface DuplicateSuggestionItem {
  complaint_id: string;
  category_id: string;
  category_name: string;
  status: ComplaintStatus;
  support_count: number;
  distance_meters: number;
  distance_range_label: string;
  approx_area_label: string;
  reason: string;
  similarity_score: number;
  match_score?: number;
  category_match?: boolean;
  match_reasons?: string[];
  is_own_complaint: boolean;
  viewer_has_supported: boolean;
  can_support: boolean;
  created_at: string;
}

export interface CategorySuggestionPayload {
  title?: string;
  description?: string;
}

export interface CategorySuggestionItem {
  category_id: string;
  category_name: string;
  category_name_te?: string | null;
  department_id: string | null;
  department_name: string | null;
  confidence: number;
  confidence_band: 'high' | 'medium' | 'low' | string;
  matched_signals: string[];
  explanation: string;
  explanation_te: string;
}

export interface CategorySuggestionResponse {
  suggestions: CategorySuggestionItem[];
  top_category_id: string | null;
  is_uncertain: boolean;
  status_message: string;
  status_message_te: string;
  model_version: string;
}

export interface DuplicateSuggestionsResponse {
  radius_meters: number;
  lookback_days: number;
  suggestions: DuplicateSuggestionItem[];
}

export interface NearbyCommunityIssue {
  complaint_id: string;
  category_id: string;
  category_name: string;
  status: ComplaintStatus;
  support_count: number;
  distance_meters: number;
  coarse_latitude: number;
  coarse_longitude: number;
  approx_area_label: string;
  is_own_complaint: boolean;
  viewer_has_supported: boolean;
  can_support: boolean;
  created_at: string;
}

export interface NearbyCommunityResponse {
  items: NearbyCommunityIssue[];
  radius_meters: number;
  total: number;
}

export interface SupportActionResponse {
  complaint_id: string;
  support_count: number;
  viewer_has_supported: boolean;
}

export interface SupportedIssueItem {
  complaint_id: string;
  category_id: string;
  category_name: string;
  status: ComplaintStatus;
  support_count: number;
  approx_area_label: string;
  can_withdraw: boolean;
  supported_at: string;
  complaint_created_at: string;
}
