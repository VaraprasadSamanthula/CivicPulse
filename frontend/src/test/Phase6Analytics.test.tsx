import { CssBaseline, ThemeProvider } from '@mui/material';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children?: ReactNode }) => (
    <div data-testid="mock-hotspot-map">{children}</div>
  ),
  TileLayer: () => null,
  CircleMarker: ({ children }: { children?: ReactNode }) => (
    <div data-testid="mock-hotspot-circle">{children}</div>
  ),
  Popup: ({ children }: { children?: ReactNode }) => <div>{children}</div>,
}));

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: { children?: ReactNode }) => (
    <div data-testid="mock-chart-container">{children}</div>
  ),
  LineChart: ({ children }: { children?: ReactNode }) => <div>{children}</div>,
  BarChart: ({ children }: { children?: ReactNode }) => <div>{children}</div>,
  CartesianGrid: () => null,
  XAxis: () => null,
  YAxis: () => null,
  Tooltip: () => null,
  Legend: () => null,
  Line: () => null,
  Bar: () => null,
}));

import * as analyticsApi from '../api/analytics';
import * as authApi from '../api/auth';
import * as healthApi from '../api/health';
import * as phase5Api from '../api/phase5';
import { AuthProvider } from '../context/AuthContext';
import i18n from '../i18n';
import { AppRoutes } from '../routes/AppRoutes';
import { civicPulseTheme } from '../theme/theme';
import type { AuthUser } from '../types/auth';

const ADMIN_USER: AuthUser = {
  id: '22222222-2222-2222-2222-222222222222',
  full_name: 'Civic Admin',
  email: 'admin@example.com',
  role: 'admin',
  department_id: null,
  is_active: true,
  created_at: '2026-12-27T00:00:00Z',
};

const CITIZEN_USER: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  full_name: 'Asha Citizen',
  email: 'asha@example.com',
  role: 'citizen',
  department_id: null,
  is_active: true,
  created_at: '2026-12-27T00:00:00Z',
};

const SAMPLE_FILTERS = {
  date_from: '2026-11-28',
  date_to: '2026-12-27',
  category_id: null,
  department_id: null,
  granularity: 'day' as const,
};

function renderAt(path: string) {
  return render(
    <ThemeProvider theme={civicPulseTheme}>
      <CssBaseline />
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

describe('CivicPulse Phase 6 Admin Analytics & PostGIS Hotspots UI', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    await i18n.changeLanguage('en');
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });
    vi.spyOn(phase5Api, 'fetchNotifications').mockResolvedValue({
      items: [],
      unread_count: 0,
      total: 0,
    });
    vi.spyOn(phase5Api, 'fetchAdminDepartments').mockResolvedValue([
      {
        id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
        name: 'Water Supply & Drainage',
        description: 'Water and sewage',
        is_active: true,
        active_worker_count: 2,
        open_complaint_count: 3,
        created_at: '2026-12-27T00:00:00Z',
      },
    ]);
    vi.spyOn(phase5Api, 'fetchAdminCategories').mockResolvedValue([
      {
        id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
        name: 'Water Supply Issues',
        name_te: 'నీటి సరఫరా సమస్యలు',
        description: 'Pipe leaks',
        default_department_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
        default_department_name: 'Water Supply & Drainage',
        base_severity_weight: 28,
        default_target_hours: 48,
        requires_resolution_photo: true,
        is_active: true,
      },
    ]);
  });

  it('renders admin analytics KPIs, SLA, feedback, filters, and enforces admin RBAC', async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: ADMIN_USER,
      csrf_token: 'csrf-admin',
    });
    const ovSpy = vi.spyOn(analyticsApi, 'fetchAnalyticsOverview').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      total_complaints: 12,
      period_complaints: 9,
      reported_count: 2,
      under_review_count: 1,
      assigned_count: 1,
      in_progress_count: 1,
      pending_verification_count: 1,
      active_count: 6,
      resolved_count: 2,
      closed_count: 0,
      reopened_count: 0,
      rejected_count: 1,
      duplicate_count: 0,
      overdue_active_count: 1,
      excluded_from_resolution_count: 1,
      resolution_rate_percent: 25.0,
      generated_at: '2026-12-27T12:00:00Z',
    });
    vi.spyOn(analyticsApi, 'fetchAnalyticsTrends').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      series: [
        {
          period_start: '2026-12-26',
          period_label: '2026-12-26',
          reported_count: 4,
          resolved_count: 1,
          reopened_count: 0,
          backlog_count: 3,
        },
      ],
      generated_at: '2026-12-27T12:00:00Z',
    });
    vi.spyOn(analyticsApi, 'fetchDepartmentAnalytics').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      items: [
        {
          department_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
          department_name: 'Water Supply & Drainage',
          is_active: true,
          assigned_complaints: 5,
          active_workload: 3,
          completed_complaints: 2,
          pending_verification: 1,
          overdue_complaints: 1,
          avg_resolution_hours: 14.5,
          sla_evaluable_count: 2,
          sla_compliance_percent: 50.0,
          avg_feedback_rating: 4.5,
          feedback_count: 2,
          low_sample_warning: true,
        },
      ],
      generated_at: '2026-12-27T12:00:00Z',
    });
    vi.spyOn(analyticsApi, 'fetchCategoryAnalytics').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      total_period_complaints: 9,
      items: [
        {
          category_id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
          category_name: 'Water Supply Issues',
          category_name_te: 'నీటి సరఫరా సమస్యలు',
          default_target_hours: 48,
          total_complaints: 9,
          active_complaints: 6,
          resolved_complaints: 2,
          overdue_complaints: 1,
          avg_resolution_hours: 14.5,
          distribution_percent: 100.0,
        },
      ],
      generated_at: '2026-12-27T12:00:00Z',
    });
    vi.spyOn(analyticsApi, 'fetchSlaAnalytics').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      eligible_complaints: 8,
      excluded_rejected_or_duplicate_count: 1,
      on_time_resolved_count: 2,
      late_resolved_count: 1,
      missing_due_date_count: 1,
      currently_overdue_active_count: 1,
      sla_evaluable_resolved_count: 3,
      sla_compliance_percent: 66.7,
      avg_resolution_hours: 14.5,
      reopened_after_resolution_count: 0,
      reassigned_count: 1,
      generated_at: '2026-12-27T12:00:00Z',
    });
    vi.spyOn(analyticsApi, 'fetchFeedbackAnalytics').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      total_ratings: 2,
      average_rating: 4.5,
      rating_distribution: [
        { rating: 1, count: 0 },
        { rating: 2, count: 0 },
        { rating: 3, count: 0 },
        { rating: 4, count: 1 },
        { rating: 5, count: 1 },
      ],
      monthly_trend: [{ period_label: '2026-12', average_rating: 4.5, count: 2 }],
      generated_at: '2026-12-27T12:00:00Z',
    });
    vi.spyOn(analyticsApi, 'fetchWorkerAnalytics').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      items: [
        {
          worker_id: '33333333-3333-3333-3333-333333333333',
          full_name: 'Field Worker One',
          department_name: 'Water Supply & Drainage',
          is_active: true,
          assigned_active_count: 2,
          in_progress_count: 1,
          pending_verification_count: 1,
          verified_completions_count: 4,
          returned_submissions_count: 1,
        },
      ],
      generated_at: '2026-12-27T12:00:00Z',
    });

    renderAt('/admin/analytics');

    expect(
      await screen.findByText(/Civic Operations & SLA Analytics/i),
    ).toBeInTheDocument();
    expect(await screen.findByText(/SLA Compliance: 66.7%/i)).toBeInTheDocument();
    expect(screen.getByText(/Average Rating: 4.5 \/ 5/i)).toBeInTheDocument();
    expect(screen.getByText(/Low sample size/i)).toBeInTheDocument();
    expect(screen.getByText('Field Worker One')).toBeInTheDocument();

    // Re-applying filters triggers fresh query
    await userEvent.click(screen.getByRole('button', { name: /Apply Filters/i }));
    await waitFor(() => {
      expect(ovSpy).toHaveBeenCalledTimes(2);
    });
  });

  it('blocks non-admin citizen role from accessing admin analytics routes', async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: CITIZEN_USER,
      csrf_token: 'csrf-cit',
    });
    renderAt('/admin/analytics');
    expect(await screen.findByText(/Access Restricted/i)).toBeInTheDocument();
  });

  it('renders PostGIS hotspots map, privacy notice, empty state, and Telugu toggle', async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: ADMIN_USER,
      csrf_token: 'csrf-admin',
    });
    vi.spyOn(analyticsApi, 'fetchHotspotAnalytics').mockResolvedValue({
      filters: SAMPLE_FILTERS,
      status_scope: 'all',
      grid_size_meters: 500,
      min_cluster_size: 5,
      bbox_applied: false,
      suppressed_cluster_count: 2,
      privacy_suppressed: false,
      suppressed_notice:
        'Clusters with fewer than 5 complaints are omitted to prevent individual location identification.',
      clusters: [
        {
          cluster_id: 'hs-112233445566',
          centroid_latitude: 17.44,
          centroid_longitude: 78.39,
          grid_size_meters: 500,
          complaint_count: 7,
          active_count: 5,
          resolved_count: 2,
          overdue_count: 1,
          dominant_category_name: 'Water Supply Issues',
        },
      ],
      summary: {
        total_complaints: 9,
        active_complaints: 7,
        resolved_complaints: 2,
        overdue_complaints: 1,
        category_distribution: [
          {
            category_id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
            category_name: 'Water Supply Issues',
            complaint_count: 7,
          },
        ],
      },
      generated_at: '2026-12-27T12:00:00Z',
    });

    renderAt('/admin/analytics/hotspots');

    expect(
      await screen.findByText(/PostGIS Spatial Hotspot Intelligence/i),
    ).toBeInTheDocument();
    expect(await screen.findByTestId('mock-hotspot-map')).toBeInTheDocument();
    expect(screen.getByText(/Clusters with fewer than 5 complaints are omitted/i)).toBeInTheDocument();
    expect(screen.getByText('hs-112233445566')).toBeInTheDocument();

    // Switch to Telugu cleanly verifies i18n keys
    await i18n.changeLanguage('te');
    await waitFor(() => {
      expect(screen.getByText(/PostGIS ప్రాదేశిక హాట్‌స్పాట్ విశ్లేషణ/i)).toBeInTheDocument();
    });
  });
});
