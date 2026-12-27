export const ROUTE_PATHS = {
  HOME: '/',
  LOGIN: '/login',
  REGISTER: '/register',
  CITIZEN: '/citizen',
  CITIZEN_REPORT: '/citizen/report',
  CITIZEN_COMPLAINTS: '/citizen/complaints',
  CITIZEN_COMPLAINT_DETAIL: '/citizen/complaints/:id',
  CITIZEN_NEARBY: '/citizen/nearby',
  CITIZEN_SUPPORTED: '/citizen/supported',
  CITIZEN_NOTIFICATIONS: '/citizen/notifications',
  ADMIN: '/admin',
  ADMIN_COMPLAINTS: '/admin/complaints',
  ADMIN_COMPLAINT_DETAIL: '/admin/complaints/:id',
  ADMIN_ANALYTICS: '/admin/analytics',
  ADMIN_ANALYTICS_HOTSPOTS: '/admin/analytics/hotspots',
  ADMIN_DEPARTMENTS: '/admin/departments',
  ADMIN_CATEGORIES: '/admin/categories',
  ADMIN_WORKERS: '/admin/workers',
  ADMIN_ASSIGNMENTS: '/admin/assignments',
  ADMIN_VERIFICATION: '/admin/verification',
  ADMIN_NOTIFICATIONS: '/admin/notifications',
  WORKER: '/worker',
  WORKER_TASKS: '/worker/tasks',
  WORKER_TASK_DETAIL: '/worker/tasks/:id',
  WORKER_HISTORY: '/worker/history',
  WORKER_NOTIFICATIONS: '/worker/notifications',
  UNAUTHORIZED: '/unauthorized',
} as const;

export function buildComplaintDetailPath(complaintId: string): string {
  return `/citizen/complaints/${complaintId}`;
}

export function buildAdminComplaintDetailPath(complaintId: string): string {
  return `/admin/complaints/${complaintId}`;
}

export function buildWorkerTaskDetailPath(complaintId: string): string {
  return `/worker/tasks/${complaintId}`;
}
