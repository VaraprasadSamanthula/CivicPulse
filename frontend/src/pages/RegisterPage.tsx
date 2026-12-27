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
import { Link as RouterLink, useNavigate } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { CivicPulseLogo } from '../components/CivicPulseLogo';
import { useAuth } from '../hooks/useAuth';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import { ROUTE_PATHS } from '../routes/routePaths';

export function RegisterPage() {
  const { t } = useTranslation();
  const { register } = useAuth();
  const isOnline = useOnlineStatus();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorMessage(null);

    const trimmedName = fullName.replace(/\s+/g, ' ').trim();
    const trimmedEmail = email.trim().toLowerCase();

    if (trimmedName.length < 2) {
      setErrorMessage(t('validation.fullNameMin'));
      return;
    }
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setErrorMessage(t('validation.emailInvalid'));
      return;
    }
    if (password.length < 15) {
      setErrorMessage(t('validation.passwordMin'));
      return;
    }
    if (password.length > 128) {
      setErrorMessage(t('validation.passwordMax'));
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage(t('validation.passwordMismatch'));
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
      });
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

            {errorMessage && (
              <Alert severity="error" variant="outlined">
                {errorMessage}
              </Alert>
            )}

            <Box component="form" onSubmit={(e) => void handleSubmit(e)} noValidate>
              <Stack spacing={2.5}>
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
                  helperText={t('auth.passwordHelp')}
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
