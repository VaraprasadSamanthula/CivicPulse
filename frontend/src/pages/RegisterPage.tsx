import { useEffect, useState, type FormEvent } from 'react';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import {
  Alert,
  AlertTitle,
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
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useNavigate } from 'react-router-dom';

import { fetchRegistrationConfig } from '../api/auth';
import { getApiErrorMessage } from '../api/client';
import { CivicPulseLogo } from '../components/CivicPulseLogo';
import { PasswordRequirementsChecklist } from '../components/PasswordRequirementsChecklist';
import { useAuth } from '../hooks/useAuth';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { RegistrationConfigResponse } from '../types/auth';
import { getPasswordValidationErrorKey, type PasswordPolicyKind } from '../utils/passwordPolicy';

export function RegisterPage() {
  const { t } = useTranslation();
  const { register } = useAuth();
  const isOnline = useOnlineStatus();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showInviteCode, setShowInviteCode] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [configState, setConfigState] = useState<{
    loading: boolean;
    hasError: boolean;
    config: RegistrationConfigResponse | null;
  }>({ loading: true, hasError: false, config: null });

  useEffect(() => {
    if (!isOnline) {
      return;
    }

    const controller = new AbortController();

    fetchRegistrationConfig(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setConfigState({ loading: false, hasError: false, config: data });
        }
      })
      .catch((error: unknown) => {
        if (
          controller.signal.aborted ||
          (axios.isAxiosError(error) && error.code === 'ERR_CANCELED')
        ) {
          return;
        }
        setConfigState({ loading: false, hasError: true, config: null });
      });

    return () => {
      controller.abort();
    };
  }, [isOnline]);

  const configLoading = isOnline ? configState.loading : false;
  const configError = !isOnline
    ? t('auth.offlineAuthBlocked')
    : configState.hasError
      ? t('auth.registrationConfigError')
      : null;
  const regConfig = isOnline ? configState.config : null;
  const isTestingMode = Boolean(
    regConfig?.registration_available &&
      !regConfig.invite_code_required &&
      regConfig.require_password_complexity,
  );
  const passwordPolicy: PasswordPolicyKind =
    regConfig && (regConfig.require_password_complexity ?? regConfig.invite_code_required)
      ? 'citizen_pilot'
      : 'privileged';

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);

    if (!regConfig?.registration_available) {
      setErrorMessage(t('auth.registrationUnavailableBody'));
      return;
    }

    const trimmedName = fullName.replace(/\s+/g, ' ').trim();
    const trimmedEmail = email.trim().toLowerCase();
    const trimmedInvite = inviteCode.trim();

    if (trimmedName.length < 2) {
      setErrorMessage(t('validation.fullNameMin'));
      return;
    }
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setErrorMessage(t('validation.emailInvalid'));
      return;
    }
    const passwordErrorKey = getPasswordValidationErrorKey(password, passwordPolicy);
    if (passwordErrorKey) {
      setErrorMessage(t(passwordErrorKey));
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage(t('validation.passwordMismatch'));
      return;
    }
    if (regConfig.invite_code_required && !trimmedInvite) {
      setErrorMessage(t('validation.inviteCodeRequired'));
      return;
    }
    if (!isOnline) {
      setErrorMessage(t('auth.offlineAuthBlocked'));
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: trimmedName,
        email: trimmedEmail,
        password,
        ...(regConfig.invite_code_required ? { invite_code: trimmedInvite } : {}),
      });
      setInviteCode('');
      navigate(ROUTE_PATHS.LOGIN, {
        replace: true,
        state: { registered: true },
      });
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
      <Card sx={{ maxWidth: 480, width: '100%' }}>
        <CardContent sx={{ p: { xs: 2.5, sm: 4 } }}>
          <Stack spacing={3}>
            <Box>
              <CivicPulseLogo compact />
              <Typography variant="h5" component="h1" sx={{ mt: 2, mb: 0.5 }}>
                {t('auth.registerTitle')}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t('auth.registerSubtitle')}
              </Typography>
            </Box>

            <Alert severity="info" variant="outlined">
              <AlertTitle>
                {isTestingMode
                  ? t('auth.testingModeNoticeTitle')
                  : t('auth.demoNoticeTitle')}
              </AlertTitle>
              {isTestingMode
                ? t('auth.testingModeNoticeBody')
                : t('auth.demoNoticeBody')}
            </Alert>

            {configLoading && (
              <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', py: 1 }}>
                <CircularProgress size={20} />
                <Typography variant="body2" color="text.secondary">
                  {t('common.loading')}
                </Typography>
              </Stack>
            )}

            {!configLoading && configError && (
              <Alert severity="error" variant="outlined">
                {configError}
              </Alert>
            )}

            {!configLoading && !configError && regConfig && !regConfig.registration_available && (
              <Alert severity="warning" variant="outlined">
                <AlertTitle>{t('auth.registrationUnavailableTitle')}</AlertTitle>
                {t('auth.registrationUnavailableBody')}
              </Alert>
            )}

            {errorMessage && (
              <Alert severity="error" variant="outlined">
                {errorMessage}
              </Alert>
            )}

            {!configLoading && !configError && regConfig?.registration_available && (
              <Box component="form" onSubmit={(e) => void handleSubmit(e)} noValidate>
                <Stack spacing={2.5}>
                  {regConfig.invite_code_required && (
                    <TextField
                      label={t('auth.inviteCodeLabel')}
                      type={showInviteCode ? 'text' : 'password'}
                      name="invite_code"
                      autoComplete="off"
                      required
                      fullWidth
                      value={inviteCode}
                      onChange={(e) => setInviteCode(e.target.value)}
                      helperText={t('auth.inviteCodeHelp')}
                      disabled={submitting}
                      slotProps={{
                        input: {
                          endAdornment: (
                            <InputAdornment position="end">
                              <IconButton
                                aria-label={
                                  showInviteCode
                                    ? t('auth.hideInviteCode')
                                    : t('auth.showInviteCode')
                                }
                                onClick={() => setShowInviteCode((prev) => !prev)}
                                edge="end"
                              >
                                {showInviteCode ? <VisibilityOff /> : <Visibility />}
                              </IconButton>
                            </InputAdornment>
                          ),
                        },
                      }}
                    />
                  )}

                  <TextField
                    label={t('auth.fullNameLabel')}
                    type="text"
                    name="full_name"
                    autoComplete="name"
                    required
                    fullWidth
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    disabled={submitting}
                  />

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
                    autoComplete="new-password"
                    required
                    fullWidth
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    helperText={
                      passwordPolicy === 'citizen_pilot'
                        ? t('auth.passwordPilotHelp')
                        : t('auth.passwordHelp')
                    }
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

                  <PasswordRequirementsChecklist
                    password={password}
                    policy={passwordPolicy}
                  />

                  <TextField
                    label={t('auth.confirmPasswordLabel')}
                    type={showPassword ? 'text' : 'password'}
                    name="confirm_password"
                    autoComplete="new-password"
                    required
                    fullWidth
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    disabled={submitting}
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
                    {submitting
                      ? t('auth.registeringButton')
                      : t('auth.registerButton')}
                  </Button>
                </Stack>
              </Box>
            )}

            <Typography variant="body2" color="text.secondary" sx={{ textAlign: 'center' }}>
              {t('auth.haveAccountPrompt')}{' '}
              <Link
                component={RouterLink}
                to={ROUTE_PATHS.LOGIN}
                underline="hover"
                sx={{ fontWeight: 600 }}
              >
                {t('auth.signInLink')}
              </Link>
            </Typography>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
