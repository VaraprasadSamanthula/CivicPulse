import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import axios from 'axios';

import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerCitizen,
} from '../api/auth';
import { clearCsrfToken, registerUnauthorizedHandler } from '../api/client';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import type {
  AuthUser,
  LoginPayload,
  RegisterPayload,
  RegisterResponse,
} from '../types/auth';
import {
  AuthContext,
  type AuthContextValue,
  type AuthStatus,
} from './authContextValue';

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const isOnline = useOnlineStatus();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>(() =>
    typeof navigator !== 'undefined' && !navigator.onLine
      ? 'unauthenticated'
      : 'loading',
  );
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const handleUnauthorized = useCallback(() => {
    clearCsrfToken();
    setUser(null);
    setStatus('unauthenticated');
    setSessionNotice('session_expired');
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(handleUnauthorized);
    return () => {
      registerUnauthorizedHandler(null);
    };
  }, [handleUnauthorized]);

  useEffect(() => {
    if (!isOnline) {
      clearCsrfToken();
      return;
    }

    const controller = new AbortController();

    fetchCurrentUser(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setUser(data.user);
          setStatus('authenticated');
        }
      })
      .catch((error: unknown) => {
        if (
          controller.signal.aborted ||
          (axios.isAxiosError(error) && error.code === 'ERR_CANCELED')
        ) {
          return;
        }
        clearCsrfToken();
        setUser(null);
        setStatus('unauthenticated');
      });

    return () => {
      controller.abort();
    };
  }, [isOnline]);

  const login = useCallback(async (payload: LoginPayload): Promise<AuthUser> => {
    const data = await loginUser(payload);
    setUser(data.user);
    setStatus('authenticated');
    setSessionNotice(null);
    return data.user;
  }, []);

  const register = useCallback(
    async (payload: RegisterPayload): Promise<RegisterResponse> => {
      return registerCitizen(payload);
    },
    [],
  );

  const logout = useCallback(async (): Promise<void> => {
    try {
      await logoutUser();
    } finally {
      clearCsrfToken();
      setUser(null);
      setStatus('unauthenticated');
    }
  }, []);

  const refreshSession = useCallback(async (): Promise<void> => {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      clearCsrfToken();
      setUser(null);
      setStatus('unauthenticated');
      return;
    }
    try {
      const data = await fetchCurrentUser();
      setUser(data.user);
      setStatus('authenticated');
    } catch {
      clearCsrfToken();
      setUser(null);
      setStatus('unauthenticated');
    }
  }, []);

  const clearSessionNotice = useCallback(() => {
    setSessionNotice(null);
  }, []);

  const effectiveUser = isOnline ? user : null;
  const effectiveStatus: AuthStatus = !isOnline ? 'unauthenticated' : status;

  const value = useMemo<AuthContextValue>(
    () => ({
      user: effectiveUser,
      status: effectiveStatus,
      sessionNotice,
      clearSessionNotice,
      login,
      register,
      logout,
      refreshSession,
    }),
    [
      effectiveUser,
      effectiveStatus,
      sessionNotice,
      clearSessionNotice,
      login,
      register,
      logout,
      refreshSession,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
