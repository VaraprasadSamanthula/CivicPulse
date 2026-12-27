export type UserRole = 'citizen' | 'admin' | 'field_worker';

export type PortalKey = 'citizen' | 'admin' | 'worker';

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  department_id: string | null;
  is_active: boolean;
  must_change_password?: boolean;
  created_at: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export interface CsrfTokenResponse {
  csrf_token: string;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
  invite_code?: string;
}

export interface RegistrationConfigResponse {
  registration_available: boolean;
  invite_code_required: boolean;
  password_min_length?: number;
  require_password_complexity?: boolean;
}

export interface RegisterResponse {
  user: AuthUser;
  message: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface AuthSessionResponse {
  user: AuthUser;
  csrf_token: string;
}

export interface LogoutResponse {
  message: string;
}

export interface PortalAccessResponse {
  portal: string;
  message: string;
  user: AuthUser;
}

export const ROLE_HOME_PATH: Record<UserRole, string> = {
  citizen: '/citizen',
  admin: '/admin',
  field_worker: '/worker',
};
