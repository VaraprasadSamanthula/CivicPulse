import { CssBaseline, ThemeProvider } from '@mui/material';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import * as authApi from '../api/auth';
import * as complaintsApi from '../api/complaints';
import * as healthApi from '../api/health';
import * as phase5Api from '../api/phase5';
import { AuthProvider } from '../context/AuthContext';
import { ChangePasswordForm } from '../components/ChangePasswordForm';
import i18n from '../i18n';
import { AppRoutes } from '../routes/AppRoutes';
import { civicPulseTheme } from '../theme/theme';
import type { AuthUser } from '../types/auth';

const CITIZEN_USER: AuthUser = {
  id: '11111111-1111-1111-1111-111111111111',
  full_name: 'Asha Citizen',
  email: 'asha@example.com',
  role: 'citizen',
  department_id: null,
  is_active: true,
  created_at: '2026-12-27T00:00:00Z',
};

const ADMIN_USER: AuthUser = {
  ...CITIZEN_USER,
  id: '22222222-2222-2222-2222-222222222222',
  full_name: 'Civic Admin',
  email: 'admin@example.com',
  role: 'admin',
};

function renderApp(initialRoute = '/') {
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

describe('CivicPulse Authentication, RBAC & Multilingual UI', () => {
  beforeEach(async () => {
    vi.restoreAllMocks();
    window.localStorage.removeItem('civicpulse_language');
    await i18n.changeLanguage('en');
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });
    Object.defineProperty(window.navigator, 'onLine', {
      configurable: true,
      value: true,
    });
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));
  });

  it('redirects unauthenticated users from protected routes to /login and logs in to role portal', { timeout: 15000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );
    const loginSpy = vi.spyOn(authApi, 'loginUser').mockResolvedValue({
      user: CITIZEN_USER,
      csrf_token: 'session-csrf-token',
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

    const user = userEvent.setup();
    renderApp('/citizen');

    expect(
      await screen.findByRole('heading', { name: 'Sign In to CivicPulse' }),
    ).toBeInTheDocument();

    // Client validation check
    await user.click(screen.getByRole('button', { name: 'Sign In' }));
    expect(
      await screen.findByText(/Please enter a valid email address/i),
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Email Address/i), 'asha@example.com');
    const pwInput = screen.getByLabelText(/^Password/i);
    await user.type(pwInput, 'CivicPulse-Secure-Passphrase-2026!');

    // Toggle password visibility
    await user.click(screen.getByRole('button', { name: /Show password/i }));
    expect(pwInput).toHaveAttribute('type', 'text');

    await user.click(screen.getByRole('button', { name: 'Sign In' }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledWith({
        email: 'asha@example.com',
        password: 'CivicPulse-Secure-Passphrase-2026!',
      });
    });

    expect(
      await screen.findByRole('heading', { name: 'Welcome, Asha Citizen' }),
    ).toBeInTheDocument();
    expect(screen.getByText('asha@example.com')).toBeInTheDocument();
  });

  it('validates citizen registration and redirects to /login on success', { timeout: 15000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );
    vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
      registration_available: true,
      invite_code_required: false,
    });
    const registerSpy = vi.spyOn(authApi, 'registerCitizen').mockResolvedValue({
      user: CITIZEN_USER,
      message: 'Account created successfully.',
    });

    const user = userEvent.setup();
    renderApp('/register');

    expect(
      await screen.findByRole('heading', { name: 'Create Citizen Account' }),
    ).toBeInTheDocument();

    const fullNameInput = await screen.findByLabelText(/Full Name/i);
    await user.type(fullNameInput, 'Asha Citizen');
    await user.type(screen.getByLabelText(/Email Address/i), 'asha@example.com');
    await user.type(screen.getByLabelText(/^Password/i), 'short');
    await user.type(screen.getByLabelText(/Confirm Password/i), 'short');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));

    expect(
      await screen.findByText(/Password must be at least 15 characters long/i),
    ).toBeInTheDocument();
    expect(registerSpy).not.toHaveBeenCalled();

    const pwField = screen.getByLabelText(/^Password/i);
    const confirmField = screen.getByLabelText(/Confirm Password/i);
    await user.clear(pwField);
    await user.clear(confirmField);
    await user.type(pwField, 'CivicPulse-Secure-Passphrase-2026!');
    await user.type(confirmField, 'CivicPulse-Secure-Passphrase-2026!');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));

    await waitFor(() => {
      expect(registerSpy).toHaveBeenCalledTimes(1);
    });

    expect(
      await screen.findByText(/Account created successfully\. Please sign in/i),
    ).toBeInTheDocument();
  });

  it('enforces invite-code registration UI, demo notice, Telugu labels, and closed-registration state', { timeout: 15000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );
    window.localStorage.clear();
    window.sessionStorage.clear();

    const cfgSpy = vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
      registration_available: true,
      invite_code_required: true,
    });
    const registerSpy = vi
      .spyOn(authApi, 'registerCitizen')
      .mockRejectedValueOnce(new Error('Invalid or missing pilot invitation code.'))
      .mockResolvedValueOnce({
        user: CITIZEN_USER,
        message: 'Account created successfully.',
      });

    const user = userEvent.setup();
    const { unmount } = renderApp('/register');

    expect(
      await screen.findByText(/Controlled Demonstration Notice/i),
    ).toBeInTheDocument();
    const inviteInput = await screen.findByLabelText(/Pilot Invite Code/i);

    await user.type(screen.getByLabelText(/Full Name/i), 'Asha Citizen');
    await user.type(screen.getByLabelText(/Email Address/i), 'asha@example.com');
    await user.type(screen.getByLabelText(/^Password/i), 'CivicPulse-Secure-Passphrase-2026!');
    await user.type(screen.getByLabelText(/Confirm Password/i), 'CivicPulse-Secure-Passphrase-2026!');

    // Missing invite code triggers client-side required check
    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    expect(
      await screen.findByText(/Pilot invite code is required/i),
    ).toBeInTheDocument();
    expect(registerSpy).not.toHaveBeenCalled();

    // Incorrect invite code surfaces backend error feedback
    await user.type(inviteInput, 'wrong-invite-code');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    expect(
      await screen.findByText(/Invalid or missing pilot invitation code/i),
    ).toBeInTheDocument();

    // Valid invite code submits cleanly and is never persisted to browser storage
    await user.clear(inviteInput);
    await user.type(inviteInput, 'Test-Only-Pilot-Code-2026');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    await waitFor(() => {
      expect(registerSpy).toHaveBeenLastCalledWith({
        full_name: 'Asha Citizen',
        email: 'asha@example.com',
        password: 'CivicPulse-Secure-Passphrase-2026!',
        invite_code: 'Test-Only-Pilot-Code-2026',
      });
    });
    expect(window.localStorage.getItem('invite_code')).toBeNull();
    expect(window.sessionStorage.getItem('invite_code')).toBeNull();

    // Registration disabled hides registration form and translates to Telugu cleanly
    unmount();
    cfgSpy.mockResolvedValue({
      registration_available: false,
      invite_code_required: false,
    });
    renderApp('/register');
    expect(
      await screen.findByText(/Registration Temporarily Closed/i),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/Pilot Invite Code/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole('combobox', { name: 'Language' }));
    await user.click(await screen.findByRole('option', { name: /తెలుగు/i }));
    expect(
      await screen.findByText(/నమోదు ప్రస్తుతం మూసివేయబడింది/),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/నియంత్రిత ప్రదర్శన గమనిక/),
    ).toBeInTheDocument();

    // Reset language cleanly for subsequent tests
    window.localStorage.removeItem('civicpulse_language');
  });

  it('shows real-time green password checklist, blocks weak/incomplete passwords, and accepts valid pilot password', { timeout: 15000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );
    vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
      registration_available: true,
      invite_code_required: true,
      password_min_length: 8,
      require_password_complexity: true,
    });
    const registerSpy = vi.spyOn(authApi, 'registerCitizen').mockResolvedValue({
      user: CITIZEN_USER,
      message: 'Account created successfully.',
    });

    const user = userEvent.setup();
    renderApp('/register');

    const inviteInput = await screen.findByLabelText(/Pilot Invite Code/i);
    await user.type(inviteInput, 'Test-Only-Pilot-Code-2026');
    await user.type(screen.getByLabelText(/Full Name/i), 'Asha Citizen');
    await user.type(screen.getByLabelText(/Email Address/i), 'asha@example.com');

    const pwInput = screen.getByLabelText(/^Password/i);
    const confirmInput = screen.getByLabelText(/Confirm Password/i);

    //Checklist initially unmet
    expect(screen.getByText('At least 8 characters').closest('li')).toHaveAttribute('data-met', 'false');

    // Type lowercase-only <8 chars -> missing length/upper/number/special
    await user.type(pwInput, 'abc');
    expect(screen.getByText('At least one lowercase letter (a-z)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least 8 characters').closest('li')).toHaveAttribute('data-met', 'false');

    await user.type(confirmInput, 'abc');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    expect(await screen.findByText(/Password must be at least 8 characters long/i)).toBeInTheDocument();
    expect(registerSpy).not.toHaveBeenCalled();

    // Missing uppercase check
    await user.clear(pwInput);
    await user.clear(confirmInput);
    await user.type(pwInput, 'pilot#123');
    await user.type(confirmInput, 'pilot#123');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    expect(
      await screen.findByText('Password must include at least one uppercase letter.'),
    ).toBeInTheDocument();

    // Common weak password rejected with warning
    await user.clear(pwInput);
    await user.clear(confirmInput);
    await user.type(pwInput, 'Password@123');
    await user.type(confirmInput, 'Password@123');
    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    expect(screen.getAllByText(/too common or easily guessed/i).length).toBeGreaterThanOrEqual(1);
    expect(registerSpy).not.toHaveBeenCalled();

    // Valid citizen pilot password satisfies all 5 green checkmarks and submits cleanly
    await user.clear(pwInput);
    await user.clear(confirmInput);
    await user.type(pwInput, 'MyTown#26');
    await user.type(confirmInput, 'MyTown#26');

    expect(screen.getByText('At least 8 characters').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least one uppercase letter (A-Z)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least one lowercase letter (a-z)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least one number (0-9)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText(/At least one special character/i).closest('li')).toHaveAttribute('data-met', 'true');

    // Toggle password visibility remains functional
    await user.click(screen.getByRole('button', { name: /Show password/i }));
    expect(pwInput).toHaveAttribute('type', 'text');

    await user.click(screen.getByRole('button', { name: 'Create Account' }));
    await waitFor(() => {
      expect(registerSpy).toHaveBeenCalledWith({
        full_name: 'Asha Citizen',
        email: 'asha@example.com',
        password: 'MyTown#26',
        invite_code: 'Test-Only-Pilot-Code-2026',
      });
    });
  });

  it('restores authenticated session, blocks unauthorized role portal, and logs out cleanly', async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: CITIZEN_USER,
      csrf_token: 'csrf-123',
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
    const logoutSpy = vi.spyOn(authApi, 'logoutUser').mockResolvedValue({
      message: 'Signed out successfully.',
    });

    const user = userEvent.setup();
    renderApp('/admin');

    // Citizen attempting /admin is routed to /unauthorized
    expect(
      await screen.findByRole('heading', { name: 'Access Restricted' }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Go to My Portal' }));
    expect(
      await screen.findByRole('heading', { name: 'Welcome, Asha Citizen' }),
    ).toBeInTheDocument();

    // Sign out clears session and returns to login
    const signOutButtons = screen.getAllByRole('button', { name: 'Sign Out' });
    await user.click(signOutButtons[0]);

    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledTimes(1);
    });
    expect(
      await screen.findByRole('heading', { name: 'Sign In to CivicPulse' }),
    ).toBeInTheDocument();
  });

  it('redirects authenticated admin from /login directly to /admin', { timeout: 15000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({
      user: ADMIN_USER,
      csrf_token: 'csrf-admin',
    });
    vi.spyOn(phase5Api, 'fetchNotifications').mockResolvedValue({
      items: [],
      unread_count: 0,
      total: 0,
    });
    vi.spyOn(phase5Api, 'fetchAdminDashboard').mockResolvedValue({
      total_complaints: 0,
      reported_complaints: 0,
      awaiting_triage_complaints: 0,
      assigned_complaints: 0,
      in_progress_complaints: 0,
      pending_verification_complaints: 0,
      resolved_complaints: 0,
      reopened_complaints: 0,
      overdue_complaints: 0,
      high_priority_complaints: 0,
      active_field_workers: 0,
      department_workload: [],
      recent_complaints: [],
      priority_queue: [],
      verification_queue: [],
    });

    renderApp('/login');

    expect(
      await screen.findByRole('heading', { name: 'Admin Operations — Civic Admin' }),
    ).toBeInTheDocument();
  });

  it('switches between English and Telugu, updates document lang, and persists preference', async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );

    const user = userEvent.setup();
    renderApp('/');

    expect(document.documentElement.lang).toBe('en');

    const langSelect = screen.getByRole('combobox', { name: 'Language' });
    await user.click(langSelect);
    await user.click(await screen.findByRole('option', { name: /తెలుగు/i }));

    expect(
      await screen.findByText('స్మార్ట్ పౌర సమస్యల నిర్వహణ వేదిక'),
    ).toBeInTheDocument();
    expect(document.documentElement.lang).toBe('te');
    expect(window.localStorage.getItem('civicpulse_language')).toBe('te');
  });

  it('supports temporary testing mode without invite field, checks 8-char password, and translates notice to Telugu', { timeout: 15000 }, async () => {
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );
    vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
      registration_available: true,
      invite_code_required: false,
      password_min_length: 8,
      require_password_complexity: true,
    });
    const registerSpy = vi.spyOn(authApi, 'registerCitizen').mockResolvedValue({
      user: CITIZEN_USER,
      message: 'Account created successfully.',
    });

    const user = userEvent.setup();
    renderApp('/register');

    expect(
      await screen.findByText(/Temporary Testing Registration Active/i),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/Pilot Invite Code/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Controlled Demonstration Notice/i)).not.toBeInTheDocument();

    await user.type(await screen.findByLabelText(/Full Name/i), 'Testing Citizen');
    await user.type(screen.getByLabelText(/Email Address/i), 'testing@example.com');

    // Exactly 8 valid chars ("Town#26a") satisfies all 5 green checkmarks
    const pwInput = screen.getByLabelText(/^Password/i);
    const confirmInput = screen.getByLabelText(/Confirm Password/i);
    await user.type(pwInput, 'Town#26a');
    await user.type(confirmInput, 'Town#26a');

    expect(screen.getByText('At least 8 characters').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least one uppercase letter (A-Z)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least one lowercase letter (a-z)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText('At least one number (0-9)').closest('li')).toHaveAttribute('data-met', 'true');
    expect(screen.getByText(/At least one special character/i).closest('li')).toHaveAttribute('data-met', 'true');

    // Switch to Telugu cleanly before submitting to verify testing notice translation
    await user.click(screen.getByRole('combobox', { name: 'Language' }));
    await user.click(await screen.findByRole('option', { name: /తెలుగు/i }));
    expect(
      await screen.findByText(/తాత్కాలిక పరీక్షా నమోదు అందుబాటులో ఉంది/),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'ఖాతా సృష్టించండి' }));
    await waitFor(() => {
      expect(registerSpy).toHaveBeenCalledWith({
        full_name: 'Testing Citizen',
        email: 'testing@example.com',
        password: 'Town#26a',
      });
    });
  });

  it('enforces role and registration-mode password policies consistently in ChangePasswordForm', { timeout: 25000 }, async () => {
    function renderForm() {
      return render(
        <ThemeProvider theme={civicPulseTheme}>
          <CssBaseline />
          <MemoryRouter>
            <AuthProvider>
              <ChangePasswordForm />
            </AuthProvider>
          </MemoryRouter>
        </ThemeProvider>,
      );
    }

    const user = userEvent.setup();

    // 1. Citizen + testing mode -> 7-char rejected, exact 8-char accepted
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
    const pwSpy = vi.spyOn(authApi, 'changePassword').mockResolvedValue({
      message: 'Password updated successfully.',
    });

    const first = renderForm();
    expect(await screen.findByText('At least 8 characters')).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Current Password/i), 'OldPass#26');
    await user.type(screen.getByLabelText(/New Password/i), 'Town#2a');
    await user.type(screen.getByLabelText(/Confirm Password/i), 'Town#2a');
    await user.click(screen.getByRole('button', { name: /Save New Password/i }));
    expect(await screen.findByText(/Password must be at least 8 characters long/i)).toBeInTheDocument();
    expect(pwSpy).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText(/New Password/i));
    await user.clear(screen.getByLabelText(/Confirm Password/i));
    await user.type(screen.getByLabelText(/New Password/i), 'Town#26a');
    await user.type(screen.getByLabelText(/Confirm Password/i), 'Town#26a');
    await user.click(screen.getByRole('button', { name: /Save New Password/i }));
    await waitFor(() => expect(pwSpy).toHaveBeenCalledTimes(1));
    first.unmount();

    // 2. Citizen + open & disabled modes (15-char policy; disabled registration still allows existing password change; 14 rejected, exact 15 accepted)
    for (const regAvail of [true, false]) {
      pwSpy.mockClear();
      vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
        registration_available: regAvail,
        invite_code_required: false,
        password_min_length: 15,
        require_password_complexity: false,
      });
      const second = renderForm();
      expect(await screen.findByText(/Use 15 to 128 characters/i)).toBeInTheDocument();
      await user.type(screen.getByLabelText(/Current Password/i), 'OldPass#26');
      await user.type(screen.getByLabelText(/New Password/i), 'AdminPass2026!');
      await user.type(screen.getByLabelText(/Confirm Password/i), 'AdminPass2026!');
      await user.click(screen.getByRole('button', { name: /Save New Password/i }));
      expect(await screen.findByText(/Password must be at least 15 characters long/i)).toBeInTheDocument();
      expect(pwSpy).not.toHaveBeenCalled();

      await user.clear(screen.getByLabelText(/New Password/i));
      await user.clear(screen.getByLabelText(/Confirm Password/i));
      await user.type(screen.getByLabelText(/New Password/i), 'AdminPass2026!a');
      await user.type(screen.getByLabelText(/Confirm Password/i), 'AdminPass2026!a');
      await user.click(screen.getByRole('button', { name: /Save New Password/i }));
      await waitFor(() => expect(pwSpy).toHaveBeenCalledTimes(1));
      second.unmount();
    }

    // 3. Admin and Field Worker always require exact 15 chars even when registration mode is testing (8 chars)
    const workerUser: AuthUser = { ...CITIZEN_USER, id: '333', role: 'field_worker', email: 'w@example.com' };
    for (const privUser of [ADMIN_USER, workerUser]) {
      pwSpy.mockClear();
      vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue({ user: privUser, csrf_token: 'csrf-p' });
      vi.spyOn(authApi, 'fetchRegistrationConfig').mockResolvedValue({
        registration_available: true,
        invite_code_required: false,
        password_min_length: 8,
        require_password_complexity: true,
      });
      const v = renderForm();
      expect(await screen.findByText(/Use 15 to 128 characters/i)).toBeInTheDocument();
      await user.type(screen.getByLabelText(/Current Password/i), 'Current-Passphrase-2026!');
      await user.type(screen.getByLabelText(/New Password/i), 'AdminPass2026!');
      await user.type(screen.getByLabelText(/Confirm Password/i), 'AdminPass2026!');
      await user.click(screen.getByRole('button', { name: /Save New Password/i }));
      expect(await screen.findByText(/Password must be at least 15 characters long/i)).toBeInTheDocument();
      expect(pwSpy).not.toHaveBeenCalled();

      await user.clear(screen.getByLabelText(/New Password/i));
      await user.clear(screen.getByLabelText(/Confirm Password/i));
      await user.type(screen.getByLabelText(/New Password/i), 'AdminPass2026!a');
      await user.type(screen.getByLabelText(/Confirm Password/i), 'AdminPass2026!a');
      await user.click(screen.getByRole('button', { name: /Save New Password/i }));
      await waitFor(() => expect(pwSpy).toHaveBeenCalledTimes(1));
      v.unmount();
    }
  });
});
