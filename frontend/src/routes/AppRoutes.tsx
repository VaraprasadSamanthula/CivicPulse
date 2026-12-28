import { Suspense, lazy } from 'react';
import { Box, CircularProgress } from '@mui/material';
import { Route, Routes } from 'react-router-dom';

import { GuestOnlyRoute } from '../components/GuestOnlyRoute';
import { ProtectedRoute } from '../components/ProtectedRoute';
import { MainLayout } from '../layouts/MainLayout';
import { HomePage } from '../pages/HomePage';
import { NotFoundPage } from '../pages/NotFoundPage';
import { UnauthorizedPage } from '../pages/UnauthorizedPage';
import { ROUTE_PATHS } from './routePaths';

const LoginPage = lazy(() =>
  import('../pages/LoginPage').then((m) => ({ default: m.LoginPage })),
);
const RegisterPage = lazy(() =>
  import('../pages/RegisterPage').then((m) => ({ default: m.RegisterPage })),
);
const NotificationsPage = lazy(() =>
  import('../pages/NotificationsPage').then((m) => ({ default: m.NotificationsPage })),
);
const CitizenDashboardPage = lazy(() =>
  import('../pages/CitizenDashboardPage').then((m) => ({
    default: m.CitizenDashboardPage,
  })),
);
const ReportIssuePage = lazy(() =>
  import('../pages/ReportIssuePage').then((m) => ({ default: m.ReportIssuePage })),
);
const MyComplaintsPage = lazy(() =>
  import('../pages/MyComplaintsPage').then((m) => ({ default: m.MyComplaintsPage })),
);
const ComplaintDetailPage = lazy(() =>
  import('../pages/ComplaintDetailPage').then((m) => ({
    default: m.ComplaintDetailPage,
  })),
);
const NearbyIssuesPage = lazy(() =>
  import('../pages/NearbyIssuesPage').then((m) => ({ default: m.NearbyIssuesPage })),
);
const SupportedIssuesPage = lazy(() =>
  import('../pages/SupportedIssuesPage').then((m) => ({
    default: m.SupportedIssuesPage,
  })),
);

// Phase 5 Administrator Pages
const AdminDashboardPage = lazy(() =>
  import('../pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage })),
);
const AdminComplaintsPage = lazy(() =>
  import('../pages/AdminComplaintsPage').then((m) => ({ default: m.AdminComplaintsPage })),
);
const AdminComplaintDetailPage = lazy(() =>
  import('../pages/AdminComplaintDetailPage').then((m) => ({
    default: m.AdminComplaintDetailPage,
  })),
);
const AdminDepartmentsPage = lazy(() =>
  import('../pages/AdminDepartmentsPage').then((m) => ({
    default: m.AdminDepartmentsPage,
  })),
);
const AdminCategoriesPage = lazy(() =>
  import('../pages/AdminCategoriesPage').then((m) => ({
    default: m.AdminCategoriesPage,
  })),
);
const AdminWorkersPage = lazy(() =>
  import('../pages/AdminWorkersPage').then((m) => ({ default: m.AdminWorkersPage })),
);
const AdminAnalyticsPage = lazy(() =>
  import('../pages/AdminAnalyticsPage').then((m) => ({ default: m.AdminAnalyticsPage })),
);
const AdminHotspotsPage = lazy(() =>
  import('../pages/AdminHotspotsPage').then((m) => ({ default: m.AdminHotspotsPage })),
);

// Phase 5 Field Worker Pages
const WorkerDashboardPage = lazy(() =>
  import('../pages/WorkerDashboardPage').then((m) => ({ default: m.WorkerDashboardPage })),
);
const WorkerTasksPage = lazy(() =>
  import('../pages/WorkerTasksPage').then((m) => ({ default: m.WorkerTasksPage })),
);
const WorkerTaskDetailPage = lazy(() =>
  import('../pages/WorkerTaskDetailPage').then((m) => ({
    default: m.WorkerTaskDetailPage,
  })),
);

function RouteLoadingFallback() {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'center', py: 8 }}>
      <CircularProgress />
    </Box>
  );
}

export function AppRoutes() {
  return (
    <MainLayout>
      <Suspense fallback={<RouteLoadingFallback />}>
        <Routes>
          <Route path={ROUTE_PATHS.HOME} element={<HomePage />} />
          <Route path={ROUTE_PATHS.UNAUTHORIZED} element={<UnauthorizedPage />} />

          <Route element={<GuestOnlyRoute />}>
            <Route path={ROUTE_PATHS.LOGIN} element={<LoginPage />} />
            <Route path={ROUTE_PATHS.REGISTER} element={<RegisterPage />} />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['citizen']} />}>
            <Route path={ROUTE_PATHS.CITIZEN} element={<CitizenDashboardPage />} />
            <Route path={ROUTE_PATHS.CITIZEN_REPORT} element={<ReportIssuePage />} />
            <Route path={ROUTE_PATHS.CITIZEN_COMPLAINTS} element={<MyComplaintsPage />} />
            <Route
              path={ROUTE_PATHS.CITIZEN_COMPLAINT_DETAIL}
              element={<ComplaintDetailPage />}
            />
            <Route path={ROUTE_PATHS.CITIZEN_NEARBY} element={<NearbyIssuesPage />} />
            <Route
              path={ROUTE_PATHS.CITIZEN_SUPPORTED}
              element={<SupportedIssuesPage />}
            />
            <Route
              path={ROUTE_PATHS.CITIZEN_NOTIFICATIONS}
              element={<NotificationsPage />}
            />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['admin']} />}>
            <Route path={ROUTE_PATHS.ADMIN} element={<AdminDashboardPage />} />
            <Route
              path={ROUTE_PATHS.ADMIN_COMPLAINTS}
              element={<AdminComplaintsPage key="admin-complaints-all" />}
            />
            <Route
              path={ROUTE_PATHS.ADMIN_ASSIGNMENTS}
              element={
                <AdminComplaintsPage
                  key="admin-complaints-assignments"
                  initialStatus="UNDER_REVIEW"
                />
              }
            />
            <Route
              path={ROUTE_PATHS.ADMIN_VERIFICATION}
              element={
                <AdminComplaintsPage
                  key="admin-complaints-verification"
                  initialStatus="PENDING_VERIFICATION"
                  pageTitleKey="admin.verification.queueTitle"
                />
              }
            />
            <Route
              path={ROUTE_PATHS.ADMIN_COMPLAINT_DETAIL}
              element={<AdminComplaintDetailPage />}
            />
            <Route
              path={ROUTE_PATHS.ADMIN_DEPARTMENTS}
              element={<AdminDepartmentsPage />}
            />
            <Route
              path={ROUTE_PATHS.ADMIN_CATEGORIES}
              element={<AdminCategoriesPage />}
            />
            <Route path={ROUTE_PATHS.ADMIN_WORKERS} element={<AdminWorkersPage />} />
            <Route path={ROUTE_PATHS.ADMIN_ANALYTICS} element={<AdminAnalyticsPage />} />
            <Route
              path={ROUTE_PATHS.ADMIN_ANALYTICS_HOTSPOTS}
              element={<AdminHotspotsPage />}
            />
            <Route
              path={ROUTE_PATHS.ADMIN_NOTIFICATIONS}
              element={<NotificationsPage />}
            />
          </Route>

          <Route element={<ProtectedRoute allowedRoles={['field_worker']} />}>
            <Route path={ROUTE_PATHS.WORKER} element={<WorkerDashboardPage />} />
            <Route
              path={ROUTE_PATHS.WORKER_TASKS}
              element={<WorkerTasksPage key="worker-tasks-active" defaultMode="active" />}
            />
            <Route
              path={ROUTE_PATHS.WORKER_HISTORY}
              element={<WorkerTasksPage key="worker-tasks-history" defaultMode="history" />}
            />
            <Route
              path={ROUTE_PATHS.WORKER_TASK_DETAIL}
              element={<WorkerTaskDetailPage />}
            />
            <Route
              path={ROUTE_PATHS.WORKER_NOTIFICATIONS}
              element={<NotificationsPage />}
            />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </MainLayout>
  );
}
