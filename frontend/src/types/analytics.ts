export type AnalyticsGranularity = 'day' | 'week' | 'month';
export type HotspotStatusScope = 'all' | 'active' | 'resolved';

export interface AnalyticsFilterSummary {
  date_from: string;
  date_to: string;
  category_id: string | null;
  department_id: string | null;
  granularity: AnalyticsGranularity;
}

export interface AnalyticsOverviewData {
  filters: AnalyticsFilterSummary;
  total_complaints: number;
  period_complaints: number;
  reported_count: number;
  under_review_count: number;
  assigned_count: number;
  in_progress_count: number;
  pending_verification_count: number;
  active_count: number;
  resolved_count: number;
  closed_count: number;
  reopened_count: number;
  rejected_count: number;
  duplicate_count: number;
  overdue_active_count: number;
  excluded_from_resolution_count: number;
  resolution_rate_percent: number | null;
  generated_at: string;
}

export interface TrendPoint {
  period_start: string;
  period_label: string;
  reported_count: number;
  resolved_count: number;
  reopened_count: number;
  backlog_count: number;
}

export interface AnalyticsTrendsData {
  filters: AnalyticsFilterSummary;
  series: TrendPoint[];
  generated_at: string;
}

export interface DepartmentPerformanceItem {
  department_id: string;
  department_name: string;
  is_active: boolean;
  assigned_complaints: number;
  active_workload: number;
  completed_complaints: number;
  pending_verification: number;
  overdue_complaints: number;
  avg_resolution_hours: number | null;
  sla_evaluable_count: number;
  sla_compliance_percent: number | null;
  avg_feedback_rating: number | null;
  feedback_count: number;
  low_sample_warning: boolean;
}

export interface DepartmentAnalyticsData {
  filters: AnalyticsFilterSummary;
  items: DepartmentPerformanceItem[];
  generated_at: string;
}

export interface CategoryAnalyticsItem {
  category_id: string;
  category_name: string;
  category_name_te: string | null;
  default_target_hours: number;
  total_complaints: number;
  active_complaints: number;
  resolved_complaints: number;
  overdue_complaints: number;
  avg_resolution_hours: number | null;
  distribution_percent: number;
}

export interface CategoryAnalyticsData {
  filters: AnalyticsFilterSummary;
  total_period_complaints: number;
  items: CategoryAnalyticsItem[];
  generated_at: string;
}

export interface SlaAnalyticsData {
  filters: AnalyticsFilterSummary;
  eligible_complaints: number;
  excluded_rejected_or_duplicate_count: number;
  on_time_resolved_count: number;
  late_resolved_count: number;
  missing_due_date_count: number;
  currently_overdue_active_count: number;
  sla_evaluable_resolved_count: number;
  sla_compliance_percent: number | null;
  avg_resolution_hours: number | null;
  reopened_after_resolution_count: number;
  reassigned_count: number;
  generated_at: string;
}

export interface RatingBucket {
  rating: number;
  count: number;
}

export interface FeedbackTrendPoint {
  period_label: string;
  average_rating: number;
  count: number;
}

export interface FeedbackAnalyticsData {
  filters: AnalyticsFilterSummary;
  total_ratings: number;
  average_rating: number | null;
  rating_distribution: RatingBucket[];
  monthly_trend: FeedbackTrendPoint[];
  generated_at: string;
}

export interface WorkerWorkloadItem {
  worker_id: string;
  full_name: string;
  department_name: string | null;
  is_active: boolean;
  assigned_active_count: number;
  in_progress_count: number;
  pending_verification_count: number;
  verified_completions_count: number;
  returned_submissions_count: number;
}

export interface WorkerAnalyticsData {
  filters: AnalyticsFilterSummary;
  items: WorkerWorkloadItem[];
  generated_at: string;
}

export interface HotspotCategoryBreakdown {
  category_id: string;
  category_name: string;
  complaint_count: number;
}

export interface HotspotClusterItem {
  cluster_id: string;
  centroid_latitude: number;
  centroid_longitude: number;
  grid_size_meters: number;
  complaint_count: number;
  active_count: number;
  resolved_count: number;
  overdue_count: number;
  dominant_category_name: string | null;
}

export interface HotspotAreaSummary {
  total_complaints: number;
  active_complaints: number;
  resolved_complaints: number;
  overdue_complaints: number;
  category_distribution: HotspotCategoryBreakdown[];
}

export interface HotspotAnalyticsData {
  filters: AnalyticsFilterSummary;
  status_scope: HotspotStatusScope;
  grid_size_meters: number;
  min_cluster_size: number;
  bbox_applied: boolean;
  suppressed_cluster_count: number;
  privacy_suppressed: boolean;
  suppressed_notice: string | null;
  clusters: HotspotClusterItem[];
  summary: HotspotAreaSummary | null;
  generated_at: string;
}
