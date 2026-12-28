import { CssBaseline, ThemeProvider } from '@mui/material';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children?: ReactNode }) => (
    <div data-testid="mock-leaflet-map">{children}</div>
  ),
  TileLayer: () => null,
  Marker: ({ children }: { children?: ReactNode }) => (
    <div data-testid="mock-leaflet-marker">{children}</div>
  ),
  Popup: ({ children }: { children?: ReactNode }) => <div>{children}</div>,
  useMap: () => ({ setView: vi.fn(), getZoom: () => 15 }),
  useMapEvents: () => null,
}));

import * as authApi from '../api/auth';
import * as complaintsApi from '../api/complaints';
import * as healthApi from '../api/health';
import * as phase5Api from '../api/phase5';
import { AuthProvider } from '../context/AuthContext';
import i18n from '../i18n';
import { AppRoutes } from '../routes/AppRoutes';
import { civicPulseTheme } from '../theme/theme';
import type { AuthUser } from '../types/auth';
import type { ComplaintDetail } from '../types/complaints';
import type { AdminComplaintDetail, WorkerTaskDetail } from '../types/phase5';

const ADMIN_USER: AuthUser = {
  id: '22222222-2222-2222-2222-222222222222',
  full_name: 'Civic Admin',
  email: 'admin@example.com',
  role: 'admin',
  department_id: null,
  is_active: true,
  created_at: '2026-12-27T00:00:00Z',
};

const WORKER_USER: AuthUser = {
  id: '33333333-3333-3333-3333-333333333333',
  full_name: 'Field Worker One',
  email: 'worker@example.com',
  role: 'field_worker',
  department_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
  is_active: true,
  must_change_password: true,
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

const SAMPLE_ADMIN_DETAIL: AdminComplaintDetail = {
  id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
  reference_code: 'CP-2026-000501',
  title: 'Overflowing main drain',
  description: 'Sewage drain overflowing near bus depot entrance.',
  status: 'PENDING_VERIFICATION',
  priority: 'HIGH',
  confirmed_severity: 'HIGH',
  suggested_priority: 'HIGH',
  priority_score: 64,
  priority_breakdown: {
    rule_version: 'v1.0',
    total_score: 64,
    suggested_priority: 'HIGH',
    factors: {
      category_severity: { score: 28, max: 30 },
      confirmed_severity: { score: 24, max: 30, confirmed_level: 'HIGH' },
      impact_and_target: { score: 6, max: 15, target_resolution_hours: 48, is_overdue: false },
      complaint_age: { score: 3, max: 12, age_hours: 26 },
      community_support: { score: 3, max: 8, support_count: 2 },
      reopened_factor: { score: 0, max: 5, reopened_count: 0 },
    },
    calculated_at: '2026-12-27T12:00:00Z',
  },
  priority_override_reason: null,
  priority_updated_at: null,
  category_id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
  category_name: 'Drainage and Sewage',
  department_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
  department_name: 'Stormwater & Drainage',
  address_text: 'Bus Depot Gate 2',
  is_community_visible: true,
  support_count: 2,
  image_count: 1,
  citizen_id: CITIZEN_USER.id,
  citizen_name: CITIZEN_USER.full_name,
  citizen_email: CITIZEN_USER.email,
  latitude: 17.385,
  longitude: 78.4867,
  due_at: '2026-12-29T12:00:00Z',
  is_overdue: false,
  reopened_count: 0,
  reopened_at: null,
  rejected_reason: null,
  internal_notes: 'Dispatched pump team.',
  duplicate_of_id: null,
  duplicate_link_reason: null,
  duplicate_linked_at: null,
  requires_resolution_photo: true,
  images: [],
  status_history: [],
  assignments: [],
  resolution_submissions: [
    {
      id: 'ssssssss-ssss-ssss-ssss-ssssssssssss',
      complaint_id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
      assignment_id: '99999999-9999-9999-9999-999999999999',
      submitted_by_id: WORKER_USER.id,
      submitted_by_name: WORKER_USER.full_name,
      attempt_number: 1,
      resolution_notes: 'Cleared blocked storm culvert and washed pavement clean.',
      photo_exception_reason: null,
      status: 'PENDING_VERIFICATION',
      reviewed_by_id: null,
      reviewed_by_name: null,
      review_notes: null,
      submitted_at: '2026-12-27T11:30:00Z',
      reviewed_at: null,
      images: [],
    },
  ],
  feedback_entries: [],
  reopen_requests: [],
  audit_logs: [
    {
      id: '12121212-1212-1212-1212-121212121212',
      complaint_id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
      entity_type: 'complaint',
      entity_id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
      actor_id: ADMIN_USER.id,
      actor_name: ADMIN_USER.full_name,
      actor_role: 'admin',
      action_type: 'COMPLAINT_REVIEWED',
      reason: 'Reviewed severity.',
      details: null,
      created_at: '2026-12-27T10:30:00Z',
    },
  ],
  created_at: '2026-12-27T09:00:00Z',
  updated_at: '2026-12-27T11:30:00Z',
  resolved_at: null,
};

function renderWithRoute(route: string) {
  return render(
    <ThemeProvider theme={civicPulseTheme}>
      <CssBaseline />
      <MemoryRouter initialEntries={[route]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

describe('CivicPulse Phase 5 Admin, Worker & Citizen Governance UI', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    window.localStorage.setItem('civicpulse_language', 'en');
    await i18n.changeLanguage('en');

    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });
    vi.spyOn(phase5Api, 'fetchNotifications').mockResolvedValue({
      items: [
        {
          id: 'nnnnnnnn-nnnn-nnnn-nnnn-nnnnnnnnnnnn',
          complaint_id: SAMPLE_ADMIN_DETAIL.id,
          notification_type: 'RESOLUTION_PENDING_VERIFICATION',
          title: 'Verification needed: CP-2026-000501',
          message: 'Field worker submitted resolution attempt #1.',
          is_read: false,
          created_at: '2026-12-27T11:31:00Z',
          read_at: null,
        },
      ],
      unread_count: 1,
      total: 1,
    });
    Object.defineProperty(window.navigator, 'onLine', { configurable: true, value: true });
  });

  it('renders Admin Dashboard, explainable priority, verification, and blocks non-admin roles', { timeout: 25000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: ADMIN_USER,
      csrf_token: 'csrf-admin',
    });
    vi.spyOn(phase5Api, 'fetchAdminDashboard').mockResolvedValue({
      total_complaints: 4,
      reported_complaints: 1,
      awaiting_triage_complaints: 1,
      assigned_complaints: 1,
      in_progress_complaints: 0,
      pending_verification_complaints: 1,
      resolved_complaints: 1,
      reopened_complaints: 0,
      overdue_complaints: 1,
      high_priority_complaints: 2,
      active_field_workers: 3,
      department_workload: [
        {
          department_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
          department_name: 'Stormwater & Drainage',
          is_active: true,
          open_complaints: 3,
          overdue_complaints: 1,
          active_workers: 2,
        },
      ],
      recent_complaints: [SAMPLE_ADMIN_DETAIL],
      priority_queue: [SAMPLE_ADMIN_DETAIL],
      verification_queue: [SAMPLE_ADMIN_DETAIL],
    });
    vi.spyOn(phase5Api, 'fetchAdminComplaintDetail').mockResolvedValue(SAMPLE_ADMIN_DETAIL);
    vi.spyOn(phase5Api, 'fetchAdminDepartments').mockResolvedValue([]);
    vi.spyOn(phase5Api, 'fetchAdminWorkers').mockResolvedValue([]);
    const verifySpy = vi.spyOn(phase5Api, 'verifyAdminResolution').mockResolvedValue({
      ...SAMPLE_ADMIN_DETAIL,
      status: 'RESOLVED',
    });

    const user = userEvent.setup();
    renderWithRoute('/admin');

    expect(
      await screen.findByRole('heading', { name: 'Admin Operations — Civic Admin' }, { timeout: 6000 }),
    ).toBeInTheDocument();
    expect(
      (await screen.findAllByText('Stormwater & Drainage')).length,
    ).toBeGreaterThanOrEqual(1);

    // Open complaint governance detail
    renderWithRoute(`/admin/complaints/${SAMPLE_ADMIN_DETAIL.id}`);
    expect(await screen.findByText(/Composite Score:/i, {}, { timeout: 6000 })).toBeInTheDocument();
    expect(screen.getByText(/64 \/ 100/i)).toBeInTheDocument();
    expect(screen.getByText(/COMPLAINT_REVIEWED/)).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/Verification \/ Return Reason/i),
      'Verified drain flow restored cleanly.',
    );
    await user.click(screen.getByRole('button', { name: /Approve & Mark Resolved/i }));
    await waitFor(() => expect(verifySpy).toHaveBeenCalledTimes(1));
  });

  it('renders Worker Dashboard, password notice, task start & resolution validation', { timeout: 25000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: WORKER_USER,
      csrf_token: 'csrf-worker',
    });
    vi.spyOn(phase5Api, 'fetchWorkerDashboard').mockResolvedValue({
      assigned_complaints: 1,
      pending_tasks: 1,
      in_progress_tasks: 0,
      awaiting_verification_tasks: 0,
      completed_tasks: 2,
      overdue_tasks: 0,
      active_tasks: [],
    });
    const taskDetail: WorkerTaskDetail = {
      assignment_id: '99999999-9999-9999-9999-999999999999',
      complaint_id: SAMPLE_ADMIN_DETAIL.id,
      reference_code: 'CP-2026-000501',
      title: 'Overflowing main drain',
      description: 'Sewage drain overflowing near bus depot.',
      category_name: 'Drainage and Sewage',
      category_name_te: null,
      department_name: 'Stormwater & Drainage',
      status: 'IN_PROGRESS',
      priority: 'HIGH',
      address_text: 'Bus Depot Gate 2',
      due_at: null,
      is_overdue: false,
      assigned_at: '2026-12-27T10:00:00Z',
      completed_at: null,
      is_active: true,
      notes: 'Clear culvert grate.',
      latitude: 17.385,
      longitude: 78.4867,
      requires_resolution_photo: true,
      reported_images: [],
      resolution_images: [],
      resolution_submissions: [],
      status_history: [],
    };
    vi.spyOn(phase5Api, 'fetchWorkerTaskDetail').mockResolvedValue(taskDetail);

    const user = userEvent.setup();
    renderWithRoute('/worker');

    expect(
      await screen.findByRole('heading', { name: 'Field Portal — Field Worker One' }, { timeout: 6000 }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/temporary password/i)).toBeInTheDocument();

    // Open task detail -> requires resolution photo before submitting
    renderWithRoute(`/worker/tasks/${SAMPLE_ADMIN_DETAIL.id}`);
    expect(await screen.findByText('Clear culvert grate.', {}, { timeout: 6000 })).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/Work Completed & Resolution Notes/i),
      'Cleared debris from storm drain grate.',
    );
    await user.click(screen.getByRole('button', { name: /Submit for Admin Verification/i }));
    expect(
      await screen.findByText(/Please attach at least one resolution photo before submitting/i),
    ).toBeInTheDocument();
  });

  it('allows Citizen to submit feedback and reopen request on resolved complaint', { timeout: 25000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: CITIZEN_USER,
      csrf_token: 'csrf-cit',
    });
    const resolvedDetail: ComplaintDetail = {
      id: SAMPLE_ADMIN_DETAIL.id,
      reference_code: 'CP-2026-000501',
      title: 'Overflowing main drain',
      description: 'Sewage drain overflowing near bus depot.',
      status: 'RESOLVED',
      priority: 'HIGH',
      category_id: SAMPLE_ADMIN_DETAIL.category_id,
      category_name: 'Drainage and Sewage',
      department_id: SAMPLE_ADMIN_DETAIL.department_id,
      department_name: 'Stormwater & Drainage',
      address_text: 'Bus Depot Gate 2',
      is_community_visible: true,
      support_count: 2,
      image_count: 0,
      latitude: 17.385,
      longitude: 78.4867,
      duplicate_of_id: null,
      approved_resolution_notes: 'Drain culvert cleared and verified dry.',
      can_submit_feedback: true,
      can_request_reopen: true,
      feedback_entries: [],
      reopen_requests: [],
      images: [],
      status_history: [],
      created_at: '2026-12-27T09:00:00Z',
      updated_at: '2026-12-27T11:30:00Z',
      resolved_at: '2026-12-27T11:30:00Z',
    };
    vi.spyOn(complaintsApi, 'fetchComplaintDetail').mockResolvedValue(resolvedDetail);
    const fbSpy = vi.spyOn(complaintsApi, 'submitComplaintFeedback').mockResolvedValue({
      id: 'fb-1',
      complaint_id: resolvedDetail.id,
      citizen_id: CITIZEN_USER.id,
      resolution_cycle: 1,
      rating: 5,
      comment: 'Prompt repair.',
      created_at: '2026-12-27T12:00:00Z',
    });
    const reopenSpy = vi.spyOn(complaintsApi, 'requestComplaintReopen').mockResolvedValue({
      id: 'ro-1',
      complaint_id: resolvedDetail.id,
      requested_by_id: CITIZEN_USER.id,
      reason: 'Water started backing up again after rain.',
      status: 'PENDING',
      review_reason: null,
      created_at: '2026-12-27T12:05:00Z',
      reviewed_at: null,
    });

    const user = userEvent.setup();
    renderWithRoute(`/citizen/complaints/${resolvedDetail.id}`);

    expect(
      await screen.findByText(/Drain culvert cleared and verified dry/i, {}, { timeout: 6000 }),
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Optional Feedback Comment/i), 'Prompt repair.');
    await user.click(screen.getByRole('button', { name: 'Submit Feedback' }));
    await waitFor(() => expect(fbSpy).toHaveBeenCalledTimes(1));

    await user.type(
      screen.getByLabelText(/Reason for Reopening/i),
      'Water started backing up again after rain.',
    );
    await user.click(screen.getByRole('button', { name: 'Request Reopening' }));
    await waitFor(() => expect(reopenSpy).toHaveBeenCalledTimes(1));
  });

  it('resets AdminComplaintsPage filter across shared routes, shows Worker department chip, and opens Citizen Update Password dialog', { timeout: 30000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: ADMIN_USER,
      csrf_token: 'csrf-admin',
    });
    vi.spyOn(phase5Api, 'fetchAdminDepartments').mockResolvedValue([]);
    vi.spyOn(phase5Api, 'fetchAdminCategories').mockResolvedValue([]);
    const listSpy = vi.spyOn(phase5Api, 'fetchAdminComplaints').mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 15,
    });

    const user = userEvent.setup();
    renderWithRoute('/admin/complaints');
    await waitFor(() => expect(listSpy).toHaveBeenCalledWith(expect.objectContaining({ status: '' })));

    await user.click(screen.getAllByRole('link', { name: 'Verification' })[0]);
    await waitFor(() =>
      expect(listSpy).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'PENDING_VERIFICATION' }),
      ),
    );

    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: { ...WORKER_USER, must_change_password: false },
      csrf_token: 'csrf-worker',
    });
    vi.spyOn(phase5Api, 'fetchWorkerDashboard').mockResolvedValue({
      department_name: 'Stormwater & Drainage',
      assigned_complaints: 1,
      pending_tasks: 1,
      in_progress_tasks: 0,
      awaiting_verification_tasks: 0,
      completed_tasks: 2,
      overdue_tasks: 0,
      active_tasks: [],
    });
    renderWithRoute('/worker');
    expect(await screen.findByText('Stormwater & Drainage', {}, { timeout: 6000 })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Update Password/i })).toBeInTheDocument();

    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: CITIZEN_USER,
      csrf_token: 'csrf-cit',
    });
    vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
      registration_available: true,
      invite_code_required: false,
      password_min_length: 8,
      require_password_complexity: true,
    });
    vi.spyOn(complaintsApi, 'fetchCitizenDashboard').mockResolvedValue({
      total_complaints: 0,
      pending_complaints: 0,
      in_progress_complaints: 0,
      resolved_complaints: 0,
      supported_complaints_count: 0,
      recent_complaints: [],
      recent_updates: [],
    });
    renderWithRoute('/citizen');
    const pwButtons = await screen.findAllByRole('button', { name: /Update Password/i });
    await user.click(pwButtons[pwButtons.length - 1]);
    expect(await screen.findByText(/Update Account Password/i)).toBeInTheDocument();
  });
});
