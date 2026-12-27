import { apiClient, clearCsrfToken, setCsrfToken } from './client';
import type {
  AuthSessionResponse,
  ChangePasswordPayload,
  CsrfTokenResponse,
  LoginPayload,
  LogoutResponse,
  PortalAccessResponse,
  PortalKey,
  RegisterPayload,
  RegisterResponse,
  RegistrationConfigResponse,
} from '../types/auth';

export async function fetchPreAuthCsrfToken(): Promise<string> {
  const response = await apiClient.get<CsrfTokenResponse>('/auth/csrf');
  setCsrfToken(response.data.csrf_token);
  return response.data.csrf_token;
}

export async function fetchRegistrationConfig(
  signal?: AbortSignal,
): Promise<RegistrationConfigResponse> {
  const response = await apiClient.get<RegistrationConfigResponse>(
    '/auth/registration-config',
    { signal },
  );
  return response.data;
}

export async function registerCitizen(
  payload: RegisterPayload,
): Promise<RegisterResponse> {
  await fetchPreAuthCsrfToken();
  const response = await apiClient.post<RegisterResponse>('/auth/register', payload);
  return response.data;
}

export async function loginUser(
  payload: LoginPayload,
): Promise<AuthSessionResponse> {
  await fetchPreAuthCsrfToken();
  const response = await apiClient.post<AuthSessionResponse>('/auth/login', payload);
  setCsrfToken(response.data.csrf_token);
  return response.data;
}

export async function logoutUser(): Promise<LogoutResponse> {
  try {
    const response = await apiClient.post<LogoutResponse>('/auth/logout', {});
    return response.data;
  } finally {
    clearCsrfToken();
  }
}

export async function fetchCurrentUser(
  signal?: AbortSignal,
): Promise<AuthSessionResponse> {
  const response = await apiClient.get<AuthSessionResponse>('/auth/me', {
    signal,
  });
  setCsrfToken(response.data.csrf_token);
  return response.data;
}

export async function verifyPortalAccess(
  portal: PortalKey,
  signal?: AbortSignal,
): Promise<PortalAccessResponse> {
  const response = await apiClient.get<PortalAccessResponse>(`/portals/${portal}`, {
    signal,
  });
  return response.data;
}

export async function changePassword(
  payload: ChangePasswordPayload,
): Promise<LogoutResponse> {
  const response = await apiClient.post<LogoutResponse>('/auth/change-password', payload);
  return response.data;
}
