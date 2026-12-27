import { CssBaseline, ThemeProvider } from '@mui/material';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import * as authApi from '../api/auth';
import * as healthApi from '../api/health';
import { AuthProvider } from '../context/AuthContext';
import { AppRoutes } from '../routes/AppRoutes';
import { civicPulseTheme } from '../theme/theme';

function renderWithProviders(initialRoute = '/') {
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

describe('CivicPulse Frontend & PWA Foundation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(authApi, 'fetchCurrentUser').mockRejectedValue(
      new Error('Unauthenticated'),
    );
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

  it('renders the landing page and shows connected backend health status', async () => {
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValueOnce({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });

    renderWithProviders('/');

    expect(
      screen.getByRole('heading', { name: 'CivicPulse' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Citizens')).toBeInTheDocument();
    expect(screen.getByText('Government Authorities')).toBeInTheDocument();
    expect(screen.getByText('Field Workers')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Backend connected')).toBeInTheDocument();
    });
    expect(screen.getByText('healthy')).toBeInTheDocument();
    expect(screen.getByText('0.1.0')).toBeInTheDocument();
  });

  it('handles backend unavailability and recovers when the user retries', async () => {
    const fetchSpy = vi
      .spyOn(healthApi, 'fetchHealthStatus')
      .mockRejectedValueOnce(new Error('Network Error'))
      .mockResolvedValueOnce({
        name: 'CivicPulse',
        status: 'healthy',
        version: '0.1.0',
      });

    const user = userEvent.setup();
    renderWithProviders('/');

    await waitFor(() => {
      expect(screen.getByText('Backend unavailable')).toBeInTheDocument();
    });
    expect(screen.getByText(/Network Error/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Retry Connection/i }));

    await waitFor(() => {
      expect(screen.getByText('Backend connected')).toBeInTheDocument();
    });
    expect(fetchSpy).toHaveBeenCalledTimes(2);
  });

  it('renders the 404 page for unknown routes and allows returning home', async () => {
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });

    const user = userEvent.setup();
    renderWithProviders('/unknown-portal-route');

    expect(
      screen.getByRole('heading', { name: 'Page Not Found' }),
    ).toBeInTheDocument();
    expect(screen.getByText('/unknown-portal-route')).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /Return to Home/i }));

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'CivicPulse' }),
      ).toBeInTheDocument();
    });
  });

  it('shows PWA install instructions dialog and respects dismissal', async () => {
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });

    const user = userEvent.setup();
    renderWithProviders('/');

    await user.click(screen.getByRole('button', { name: /How to Install App/i }));
    expect(
      screen.getByRole('heading', { name: /Install CivicPulse App/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Android \(Google Chrome\)/i)).toBeInTheDocument();
    expect(screen.getByText(/iPhone & iPad \(Safari\)/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Got It/i }));
    await waitFor(() => {
      expect(
        screen.queryByRole('heading', { name: /Install CivicPulse App/i }),
      ).not.toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Dismiss/i }));
    expect(
      screen.queryByText(/Use on Web or Install as an App/i),
    ).not.toBeInTheDocument();
  });

  it('triggers native beforeinstallprompt when eligible and hides install UI in standalone mode', async () => {
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });

    const promptMock = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    renderWithProviders('/');

    const installEvent = new Event('beforeinstallprompt') as Event & {
      prompt: () => Promise<void>;
      userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
      platforms: string[];
    };
    installEvent.platforms = ['web'];
    installEvent.prompt = promptMock;
    installEvent.userChoice = Promise.resolve({
      outcome: 'accepted',
      platform: 'web',
    });

    act(() => {
      window.dispatchEvent(installEvent);
    });

    const installButtons = await screen.findAllByRole('button', {
      name: /Install CivicPulse/i,
    });
    await user.click(installButtons[0]);
    expect(promptMock).toHaveBeenCalledTimes(1);

    act(() => {
      window.dispatchEvent(new Event('appinstalled'));
    });

    await waitFor(() => {
      expect(
        screen.queryByRole('button', { name: /Install CivicPulse/i }),
      ).not.toBeInTheDocument();
      expect(
        screen.queryByRole('button', { name: /Install App/i }),
      ).not.toBeInTheDocument();
    });
  });

  it('displays an offline banner when browser connectivity is lost and opens mobile drawer', async () => {
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });

    const user = userEvent.setup();
    renderWithProviders('/');

    expect(
      screen.queryByText(/You are currently offline/i),
    ).not.toBeInTheDocument();

    act(() => {
      Object.defineProperty(window.navigator, 'onLine', {
        configurable: true,
        value: false,
      });
      window.dispatchEvent(new Event('offline'));
    });

    expect(
      await screen.findByText(/You are currently offline/i),
    ).toBeInTheDocument();

    act(() => {
      Object.defineProperty(window.navigator, 'onLine', {
        configurable: true,
        value: true,
      });
      window.dispatchEvent(new Event('online'));
    });

    await waitFor(() => {
      expect(
        screen.queryByText(/You are currently offline/i),
      ).not.toBeInTheDocument();
    });

    fireEvent.click(
      screen.getByRole('button', { name: /Open navigation menu/i, hidden: true }),
    );
    const closeDrawerBtn = await screen.findByRole('button', {
      name: /Close navigation menu/i,
    });
    expect(closeDrawerBtn).toBeInTheDocument();
    await user.click(closeDrawerBtn);
  });

  it('displays non-intrusive PWA update prompt and triggers updateServiceWorker on click', async () => {
    vi.spyOn(healthApi, 'fetchHealthStatus').mockResolvedValue({
      name: 'CivicPulse',
      status: 'healthy',
      version: '0.1.0',
    });

    const { mockTriggerNeedRefresh, mockUpdateServiceWorker } = await import(
      './mocks/pwaRegisterReact'
    );
    mockUpdateServiceWorker.mockClear();

    const user = userEvent.setup();
    renderWithProviders('/');

    act(() => {
      mockTriggerNeedRefresh.setter?.(true);
    });

    expect(
      await screen.findByText(/A newer version of CivicPulse is ready/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Update Now/i }));
    expect(mockUpdateServiceWorker).toHaveBeenCalledWith(true);
  });
});
