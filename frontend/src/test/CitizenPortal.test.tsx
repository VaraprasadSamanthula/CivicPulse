import { CssBaseline, ThemeProvider } from '@mui/material';
import { act, render, screen, waitFor } from '@testing-library/react';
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
  useMap: () => ({
    setView: vi.fn(),
    getZoom: () => 15,
  }),
  useMapEvents: () => null,
}));

import * as authApi from '../api/auth';
import * as complaintsApi from '../api/complaints';
import * as healthApi from '../api/health';
import { AuthProvider } from '../context/AuthContext';
import i18n from '../i18n';
import { AppRoutes } from '../routes/AppRoutes';
import { civicPulseTheme } from '../theme/theme';
import type { AuthUser } from '../types/auth';
import type {
  CategoryItem,
  CitizenDashboardData,
  ComplaintDetail,
} from '../types/complaints';

const CITIZEN_USER: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  full_name: 'Ravi Citizen',
  email: 'ravi@example.com',
  role: 'citizen',
  department_id: null,
  is_active: true,
  created_at: '2026-12-27T00:00:00Z',
};

const CATEGORIES: CategoryItem[] = [
  {
    id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    name: 'Potholes and Road Damage',
    description: 'Road potholes and surface damage',
    default_department_id: 'dddddddd-dddd-dddd-dddd-dddddddddddd',
    default_department_name: 'Roads & Infrastructure',
  },
];

const SAMPLE_DETAIL: ComplaintDetail = {
  id: 'cccccccc-cccc-cccc-cccc-cccccccccccc',
  reference_code: 'CP-2026-000101',
  title: 'Damaged main road curb',
  description: 'Broken curb stone blocking rainwater drainage along lane 2.',
  status: 'REPORTED',
  priority: 'MEDIUM',
  category_id: CATEGORIES[0].id,
  category_name: CATEGORIES[0].name,
  department_id: CATEGORIES[0].default_department_id,
  department_name: 'Roads & Infrastructure',
  address_text: 'Main Avenue Bus Bay',
  is_community_visible: true,
  support_count: 2,
  image_count: 0,
  latitude: 17.385,
  longitude: 78.4867,
  duplicate_of_id: null,
  images: [],
  status_history: [
    {
      id: 'hhhhhhhh-hhhh-hhhh-hhhh-hhhhhhhhhhhh',
      previous_status: null,
      new_status: 'REPORTED',
      remarks: 'Complaint submitted by citizen.',
      created_at: '2026-12-27T10:00:00Z',
    },
  ],
  created_at: '2026-12-27T10:00:00Z',
  updated_at: '2026-12-27T10:00:00Z',
  resolved_at: null,
};

function renderCitizenApp(initialRoute = '/citizen') {
  return render(
    <ThemeProvider theme={civicPulseTheme}>
      <CssBaseline />
      <MemoryRouter initialEntries={[initialRoute]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

describe('CivicPulse Phase 4 Citizen Portal UI', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    window.localStorage.setItem('civicpulse_language', 'en');
    await i18n.changeLanguage('en');

    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: CITIZEN_USER,
      csrf_token: 'csrf-phase4',
    });

    Object.defineProperty(window.navigator, 'onLine', {
      configurable: true,
      value: true,
    });
    if (!URL.createObjectURL) {
      Object.defineProperty(URL, 'createObjectURL', {
        configurable: true,
        value: vi.fn(() => 'blob:mock-preview'),
      });
    } else {
      vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-preview');
    }
    if (!URL.revokeObjectURL) {
      Object.defineProperty(URL, 'revokeObjectURL', {
        configurable: true,
        value: vi.fn(),
      });
    }
  });

  it('renders citizen dashboard with real metrics and recent activity', async () => {
    const dashboardData: CitizenDashboardData = {
      total_complaints: 3,
      pending_complaints: 1,
      in_progress_complaints: 1,
      resolved_complaints: 1,
      supported_complaints_count: 2,
      recent_complaints: [SAMPLE_DETAIL],
      recent_updates: [
        {
          complaint_id: SAMPLE_DETAIL.id,
          reference_code: SAMPLE_DETAIL.reference_code,
          complaint_title: SAMPLE_DETAIL.title,
          previous_status: null,
          new_status: 'REPORTED',
          remarks: 'Complaint submitted by citizen.',
          created_at: '2026-12-27T10:00:00Z',
        },
      ],
    };
    vi.spyOn(complaintsApi, 'fetchCitizenDashboard').mockResolvedValue(dashboardData);

    renderCitizenApp('/citizen');

    expect(
      await screen.findByRole('heading', { name: 'Welcome, Ravi Citizen' }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/CP-2026-000101 • Damaged main road curb/)).toBeInTheDocument();
    expect(screen.getByText('Total Submitted')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
  });

  it('handles report validation, geolocation denial, duplicate check, photo preview, and submission', { timeout: 30000 }, async () => {
    vi.spyOn(complaintsApi, 'fetchCategories').mockResolvedValue(CATEGORIES);
    const dupSpy = vi.spyOn(complaintsApi, 'checkDuplicateSuggestions').mockResolvedValue({
      radius_meters: 50,
      lookback_days: 90,
      suggestions: [
        {
          complaint_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
          category_id: CATEGORIES[0].id,
          category_name: CATEGORIES[0].name,
          status: 'REPORTED',
          support_count: 4,
          distance_meters: 18,
          distance_range_label: 'Within 30 m',
          approx_area_label: 'Same block (~17.385, 78.487)',
          reason: 'Same category reported within 30 m.',
          similarity_score: 0.4,
          is_own_complaint: false,
          viewer_has_supported: false,
          can_support: true,
          created_at: '2026-12-27T09:00:00Z',
        },
      ],
    });
    const supportSpy = vi.spyOn(complaintsApi, 'supportComplaint').mockResolvedValue({
      complaint_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
      support_count: 5,
      viewer_has_supported: true,
    });
    const createSpy = vi.spyOn(complaintsApi, 'createComplaint').mockResolvedValue(SAMPLE_DETAIL);
    const uploadSpy = vi.spyOn(complaintsApi, 'uploadComplaintImage').mockResolvedValue({
      id: '99999999-9999-9999-9999-999999999999',
      complaint_id: SAMPLE_DETAIL.id,
      content_type: 'image/jpeg',
      file_size_bytes: 1024,
      width: 64,
      height: 64,
      purpose: 'REPORTED_EVIDENCE',
      image_url: '/api/complaints/c/images/9',
      created_at: '2026-12-27T10:01:00Z',
    });

    Object.defineProperty(window.navigator, 'geolocation', {
      configurable: true,
      value: {
        getCurrentPosition: (_ok: unknown, errCb: (err: { code: number; PERMISSION_DENIED: number }) => void) => {
          errCb({ code: 1, PERMISSION_DENIED: 1 });
        },
      },
    });

    const user = userEvent.setup();
    renderCitizenApp('/citizen/report');

    expect(
      await screen.findByRole(
        'heading',
        { name: 'Report a Civic Issue' },
        { timeout: 6000 },
      ),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Roads & Infrastructure/)).toBeInTheDocument();

    // Trigger validation failure when empty
    await user.click(screen.getByRole('button', { name: /Review & Check Nearby Issues/i }));
    expect(
      await screen.findByText(/Issue title must be at least 5 characters/i),
    ).toBeInTheDocument();

    // Fill details
    await user.type(screen.getByLabelText(/Issue Title/i), 'Damaged main road curb');
    const descInput = screen.getByLabelText(/Detailed Description/i);
    await user.click(descInput);
    await user.paste(
      'Broken curb stone blocking rainwater drainage along lane 2.',
    );

    // Geolocation denied fallback message
    await user.click(screen.getByRole('button', { name: /Use My Location/i }));
    expect(await screen.findByText(/Location permission was denied/i)).toBeInTheDocument();

    // Manual coordinate entry + confirmation
    await user.type(screen.getByLabelText(/^Latitude/i), '17.385');
    await user.type(screen.getByLabelText(/^Longitude/i), '78.4867');
    await user.click(screen.getByRole('button', { name: /Confirm Location/i }));
    expect(screen.getByRole('button', { name: /Location Confirmed/i })).toBeInTheDocument();

    // Attach photo & verify preview appears
    const galleryInput = screen.getByLabelText(/Choose from Gallery/i);
    const mockFile = new File(['mock-jpeg'], 'pothole.jpg', { type: 'image/jpeg' });
    await user.upload(galleryInput, mockFile);
    expect(await screen.findByText('pothole.jpg')).toBeInTheDocument();

    // Run duplicate check
    await user.click(screen.getByRole('button', { name: /Review & Check Nearby Issues/i }));
    await waitFor(() => expect(dupSpy).toHaveBeenCalledTimes(1));

    expect(
      await screen.findByText(/Possible Similar Community Issues Within 50 m/i),
    ).toBeInTheDocument();

    // Support existing duplicate suggestion
    await user.click(screen.getByRole('button', { name: /Support Existing Issue/i }));
    await waitFor(() => expect(supportSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByText(/5 supporter/i)).toBeInTheDocument();

    // Continue separate complaint submission
    await user.click(
      screen.getByRole('button', { name: /Continue Submitting Separate Complaint/i }),
    );
    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(uploadSpy).toHaveBeenCalledTimes(1));

    expect(
      await screen.findByRole('heading', { name: 'Complaint Submitted Successfully' }),
    ).toBeInTheDocument();
    expect(screen.getByText(/CP-2026-000101/)).toBeInTheDocument();
  });

  it('supports nearby community issue exploration, complaint tracking, and support withdrawal', { timeout: 15000 }, async () => {
    vi.spyOn(complaintsApi, 'fetchCategories').mockResolvedValue(CATEGORIES);
    vi.spyOn(complaintsApi, 'fetchNearbyCommunityIssues').mockResolvedValue({
      radius_meters: 2000,
      total: 1,
      items: [
        {
          complaint_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
          category_id: CATEGORIES[0].id,
          category_name: CATEGORIES[0].name,
          status: 'REPORTED',
          support_count: 1,
          distance_meters: 120,
          coarse_latitude: 17.385,
          coarse_longitude: 78.487,
          approx_area_label: 'Immediate vicinity (~17.385, 78.487)',
          is_own_complaint: false,
          viewer_has_supported: false,
          can_support: true,
          created_at: '2026-12-27T08:00:00Z',
        },
      ],
    });
    vi.spyOn(complaintsApi, 'supportComplaint').mockResolvedValue({
      complaint_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
      support_count: 2,
      viewer_has_supported: true,
    });
    vi.spyOn(complaintsApi, 'fetchComplaintDetail').mockResolvedValue(SAMPLE_DETAIL);
    vi.spyOn(complaintsApi, 'fetchSupportedIssues').mockResolvedValue([
      {
        complaint_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
        category_id: CATEGORIES[0].id,
        category_name: CATEGORIES[0].name,
        status: 'REPORTED',
        support_count: 2,
        approx_area_label: 'Zone (~17.385, 78.487)',
        can_withdraw: true,
        supported_at: '2026-12-27T10:15:00Z',
        complaint_created_at: '2026-12-27T08:00:00Z',
      },
    ]);
    const withdrawSpy = vi.spyOn(complaintsApi, 'withdrawComplaintSupport').mockResolvedValue({
      complaint_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
      support_count: 1,
      viewer_has_supported: false,
    });

    const user = userEvent.setup();
    renderCitizenApp('/citizen/nearby');

    expect(
      await screen.findByRole('heading', { name: 'Nearby Community Issues' }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Immediate vicinity/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Support Issue' }));
    expect(await screen.findByRole('button', { name: 'Withdraw Support' })).toBeInTheDocument();

    // Switch to map view cleanly
    await user.click(screen.getByRole('button', { name: 'Map' }));
    expect(await screen.findByTestId('mock-leaflet-map')).toBeInTheDocument();

    // Render Complaint Detail page
    renderCitizenApp(`/citizen/complaints/${SAMPLE_DETAIL.id}`);
    expect(await screen.findByText('CP-2026-000101')).toBeInTheDocument();
    expect(screen.getByText('Complaint submitted by citizen.')).toBeInTheDocument();

    // Render Supported Issues and withdraw support
    renderCitizenApp('/citizen/supported');
    expect(
      await screen.findByRole('heading', { name: 'Issues You Support' }),
    ).toBeInTheDocument();
    const withdrawButtons = await screen.findAllByRole('button', {
      name: 'Withdraw Support',
    });
    await user.click(withdrawButtons[withdrawButtons.length - 1]);
    await waitFor(() => expect(withdrawSpy).toHaveBeenCalledTimes(1));
  });

  it('provides advisory category suggestions, voice input states (unsupported, transcript, permission error), and duplicate match reasons', { timeout: 20000 }, async () => {
    const secondCategory: CategoryItem = {
      id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
      name: 'Water Supply Issues',
      name_te: 'త్రాగునీటి సరఫరా సమస్యలు',
      description: 'Leaking mains or drinking water disruption',
      default_department_id: 'eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee',
      default_department_name: 'Water Supply & Distribution',
    };
    vi.spyOn(complaintsApi, 'fetchCategories').mockResolvedValue([CATEGORIES[0], secondCategory]);
    const suggestSpy = vi.spyOn(complaintsApi, 'fetchCategorySuggestions').mockResolvedValue({
      top_category_id: secondCategory.id,
      is_uncertain: false,
      status_message: 'Suggested category: Water Supply Issues (advisory only — please confirm).',
      status_message_te: 'సూచించబడిన వర్గం: త్రాగునీటి సరఫరా సమస్యలు.',
      model_version: 'lexicon-tfidf-v1',
      suggestions: [
        {
          category_id: secondCategory.id,
          category_name: secondCategory.name,
          category_name_te: secondCategory.name_te,
          department_id: secondCategory.default_department_id,
          department_name: secondCategory.default_department_name,
          confidence: 0.82,
          confidence_band: 'high',
          matched_signals: ['water', 'pipeline', 'leaking'],
          explanation: 'Matched cues (water, pipeline, leaking) pointing to Water Supply Issues.',
          explanation_te: 'గుర్తించిన అంశాలు ఆధారంగా సూచించబడింది.',
        },
      ],
    });
    vi.spyOn(complaintsApi, 'checkDuplicateSuggestions').mockResolvedValue({
      radius_meters: 50,
      lookback_days: 90,
      suggestions: [
        {
          complaint_id: '99999999-9999-9999-9999-999999999999',
          category_id: CATEGORIES[0].id,
          category_name: CATEGORIES[0].name,
          status: 'REPORTED',
          support_count: 2,
          distance_meters: 15,
          distance_range_label: 'Within 15 m',
          approx_area_label: 'Same block (~17.385, 78.487)',
          reason: 'Related category (Potholes and Road Damage), within 15 m, with 55% TF-IDF text match.',
          similarity_score: 0.55,
          match_score: 0.72,
          category_match: false,
          match_reasons: ['Within 15 m', 'TF-IDF text similarity 55% (water, pipeline)'],
          is_own_complaint: false,
          viewer_has_supported: false,
          can_support: true,
          created_at: '2026-12-28T08:00:00Z',
        },
      ],
    });

    // 1. Unsupported browser voice fallback keeps manual input working seamlessly
    const winAny = window as unknown as Record<string, unknown>;
    delete winAny.SpeechRecognition;
    delete winAny.webkitSpeechRecognition;

    const user = userEvent.setup();
    const firstView = renderCitizenApp('/citizen/report');

    expect(
      await screen.findByText(/Browser voice recognition is unavailable in this browser/i),
    ).toBeInTheDocument();

    // Typing complaint triggers advisory suggestion without auto-overwriting default category
    await user.type(screen.getByLabelText(/Issue Title/i), 'Water pipeline leaking');
    await user.type(
      screen.getByLabelText(/Detailed Description/i),
      'Drinking water pipe burst flooding lane cleanly.',
    );

    await waitFor(() => expect(suggestSpy).toHaveBeenCalled());
    expect(await screen.findByText(/High Confidence \(82%\)/i)).toBeInTheDocument();

    // Explicit Apply switches category cleanly; never auto-submits
    await user.click(screen.getByRole('button', { name: /Apply Suggestion/i }));
    expect(await screen.findByRole('button', { name: /Applied/i })).toBeInTheDocument();

    // Run duplicate check -> verifies enhanced TF-IDF badge & Related Category badge
    await user.type(screen.getByLabelText(/^Latitude/i), '17.385');
    await user.type(screen.getByLabelText(/^Longitude/i), '78.4867');
    await user.click(screen.getByRole('button', { name: /Confirm Location/i }));
    await user.click(screen.getByRole('button', { name: /Review & Check Nearby Issues/i }));
    expect(await screen.findByText('Related Category')).toBeInTheDocument();
    expect(await screen.findByText(/Text Match: 55%/i)).toBeInTheDocument();
    firstView.unmount();

    // 2. Supported SpeechRecognition mock -> Start Voice, transcript append, permission denied recovery
    type MockSpeechShape = {
      lang: string;
      continuous: boolean;
      interimResults: boolean;
      onstart?: () => void;
      onresult?: (e: unknown) => void;
      onerror?: (e: { error: string }) => void;
      onend?: () => void;
      start: () => void;
      stop: () => void;
      abort: () => void;
    };
    const createdRecognizers: MockSpeechShape[] = [];
    const MockSpeechRecognition = vi.fn(function MockSpeechCtor() {
      const rec: MockSpeechShape = {
        lang: 'en-IN',
        continuous: true,
        interimResults: true,
        start: vi.fn(() => {
          rec.onstart?.();
        }),
        stop: vi.fn(() => {
          rec.onend?.();
        }),
        abort: vi.fn(),
      };
      createdRecognizers.push(rec);
      return rec;
    });
    winAny.webkitSpeechRecognition = MockSpeechRecognition;

    renderCitizenApp('/citizen/report');
    const voiceBtn = await screen.findByRole('button', { name: /Start Voice Input/i });
    await user.click(voiceBtn);
    expect(createdRecognizers.length).toBeGreaterThanOrEqual(1);
    const activeRec = createdRecognizers[createdRecognizers.length - 1];
    act(() => {
      activeRec.onresult?.({
        resultIndex: 0,
        results: [{ isFinal: true, 0: { transcript: 'Sewage water overflowing' } }],
      });
    });
    expect(
      await screen.findByDisplayValue(/Sewage water overflowing/i),
    ).toBeInTheDocument();

    act(() => {
      activeRec.onerror?.({ error: 'not-allowed' });
    });
    expect(
      await screen.findByText(/Microphone permission was denied/i),
    ).toBeInTheDocument();
    delete winAny.webkitSpeechRecognition;
  });
});
