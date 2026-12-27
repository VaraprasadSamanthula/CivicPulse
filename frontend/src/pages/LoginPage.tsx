import { useState, type FormEvent } from 'react';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  IconButton,
  InputAdornment,
  Link,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useLocation, useNavigate } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { CivicPulseLogo } from '../components/CivicPulseLogo';
import { useAuth } from '../hooks/useAuth';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import { ROUTE_PATHS } from '../routes/routePaths';
import { ROLE_HOME_PATH } from '../types/auth';

interface LoginLocationState {
  from?: string;
  registered?: boolean;
}

export function LoginPage() {
  const { t } = useTranslation();
  const { login, sessionNotice, clearSessionNotice } = useAuth();
  const isOnline = useOnlineStatus();
  const navigate = useNavigate();
  const location = useLocation();
  const locationState = (location.state as LoginLocationState | null) ?? null;

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);
    clearSessionNotice();

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setErrorMessage(t('validation.emailInvalid'));
      return;
    }
    if (!password) {
      setErrorMessage(t('validation.passwordRequired'));
      return;
    }
    if (!isOnline) {
      setErrorMessage(t('auth.offlineAuthBlocked'));
      return;
    }

    setSubmitting(true);
    try {
      const authenticatedUser = await login({
        email: trimmedEmail,
        password,
      });
      const fallbackPath = ROLE_HOME_PATH[authenticatedUser.role];
      const requestedFrom = locationState?.from;
      const targetPath =
        requestedFrom && requestedFrom !== ROUTE_PATHS.LOGIN
          ? requestedFrom
          : fallbackPath;
      navigate(targetPath, { replace: true });
    } catch (error) {
      setErrorMessage(getApiErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'flex-start',
        py: { xs: 2, sm: 4 },
      }}
    >
      <Card sx={{ maxWidth: 460, width: '100%' }}>
        <CardContent sx={{ p: { xs: 2.5, sm: 4 } }}>
          <Stack spacing={3}>
            <Box>
              <CivicPulseLogo compact />
              <Typography variant="h5" component="h1" sx={{ mt: 2, mb: 0.5 }}>
                {t('auth.loginTitle')}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t('auth.loginSubtitle')}
              </Typography>
            </Box>

            {locationState?.registered && (
              <Alert severity="success" variant="outlined">
                {t('auth.registerSuccess')}
              </Alert>
            )}

            {sessionNotice === 'session_expired' && (
              <Alert severity="warning" variant="outlined">
                {t('auth.sessionExpired')}
              </Alert>
            )}

            {errorMessage && (
              <Alert severity="error" variant="outlined">
                {errorMessage}
              </Alert>
            )}

            <Box component="form" onSubmit={(e) => void handleSubmit(e)} noValidate>
              <Stack spacing={2.5}>
                <TextField
                  label={t('auth.emailLabel')}
                  type="email"
                  name="email"
                  autoComplete="email"
                  required
                  fullWidth
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={submitting}
                />

                <TextField
                  label={t('auth.passwordLabel')}
                  type={showPassword ? 'text' : 'password'}
                  name="password"
                  autoComplete="current-password"
                  required
                  fullWidth
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={submitting}
                  slotProps={{
                    input: {
                      endAdornment: (
                        <InputAdornment position="end">
                          <IconButton
                            aria-label={
                              showPassword
                                ? t('auth.hidePassword')
                                : t('auth.showPassword')
                            }
                            onClick={() => setShowPassword((prev) => !prev)}
                            edge="end"
                          >
                            {showPassword ? <VisibilityOff /> : <Visibility />}
                          </IconButton>
                        </InputAdornment>
                      ),
                    },
                  }}
                />

                <Button
                  type="submit"
                  variant="contained"
                  color="primary"
                  fullWidth
                  disabled={submitting}
                  startIcon={
                    submitting ? (
                      <CircularProgress size={18} color="inherit" />
                    ) : undefined
                  }
                  sx={{ minHeight: 46 }}
                >
                  {submitting ? t('auth.signingInButton') : t('auth.signInButton')}
                </Button>
              </Stack>
            </Box>

            <Typography variant="body2" color="text.secondary" sx={{ textAlign: 'center' }}>
              {t('auth.noAccountPrompt')}{' '}
              <Link
                component={RouterLink}
                to={ROUTE_PATHS.REGISTER}
                underline="hover"
                sx={{ fontWeight: 600 }}
              >
                {t('auth.createAccountLink')}
              </Link>
            </Typography>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
