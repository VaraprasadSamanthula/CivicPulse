import { useEffect, useState, type FormEvent } from 'react';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import {
  Alert,
  Button,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { changePassword, fetchRegistrationConfig } from '../api/auth';
import { getApiErrorMessage } from '../api/client';
import { useAuth } from '../hooks/useAuth';
import {
  getPasswordValidationErrorKey,
  type PasswordPolicyKind,
} from '../utils/passwordPolicy';
import { PasswordRequirementsChecklist } from './PasswordRequirementsChecklist';

interface ChangePasswordFormProps {
  onSuccess?: (message: string) => void;
  onCancel?: () => void;
  cancelLabel?: string;
}

export function ChangePasswordForm({
  onSuccess,
  onCancel,
  cancelLabel,
}: ChangePasswordFormProps) {
  const { t } = useTranslation();
  const { user, refreshSession } = useAuth();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPasswords, setShowPasswords] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [citizenUsesPrivilegedPolicy, setCitizenUsesPrivilegedPolicy] = useState(false);

  useEffect(() => {
    if (user?.role !== 'citizen') {
      return;
    }
    const controller = new AbortController();
    fetchRegistrationConfig(controller.signal)
      .then((cfg) => {
        if (!controller.signal.aborted && (cfg.password_min_length ?? 8) >= 15) {
          setCitizenUsesPrivilegedPolicy(true);
        }
      })
      .catch(() => {
        // Keep safe citizen_pilot default when config endpoint cannot be reached.
      });
    return () => controller.abort();
  }, [user?.role]);

  const passwordPolicy: PasswordPolicyKind =
    user?.role === 'citizen' && !citizenUsesPrivilegedPolicy
      ? 'citizen_pilot'
      : 'privileged';

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const pwErrorKey = getPasswordValidationErrorKey(newPassword, passwordPolicy);
    if (pwErrorKey) {
      setError(t(pwErrorKey));
      return;
    }
    if (newPassword !== confirmPassword) {
      setError(t('validation.passwordMismatch'));
      return;
    }
    setSubmitting(true);
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      await refreshSession();
      onSuccess?.(t('worker.passwordUpdated'));
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Stack
      component="form"
      onSubmit={(e) => void handleSubmit(e)}
      spacing={1.5}
      sx={{ pt: 1 }}
    >
      {error && <Alert severity="error">{error}</Alert>}
      <TextField
        label={t('worker.currentPasswordLabel')}
        type={showPasswords ? 'text' : 'password'}
        size="small"
        required
        autoComplete="current-password"
        value={currentPassword}
        onChange={(e) => setCurrentPassword(e.target.value)}
        slotProps={{
          input: {
            endAdornment: (
              <InputAdornment position="end">
                <IconButton
                  aria-label={
                    showPasswords ? t('auth.hidePassword') : t('auth.showPassword')
                  }
                  onClick={() => setShowPasswords((prev) => !prev)}
                  edge="end"
                >
                  {showPasswords ? <VisibilityOff /> : <Visibility />}
                </IconButton>
              </InputAdornment>
            ),
          },
        }}
      />
      <TextField
        label={t('worker.newPasswordLabel')}
        type={showPasswords ? 'text' : 'password'}
        size="small"
        required
        autoComplete="new-password"
        helperText={
          passwordPolicy === 'citizen_pilot'
            ? t('auth.passwordPilotHelp')
            : t('auth.passwordHelp')
        }
        value={newPassword}
        onChange={(e) => setNewPassword(e.target.value)}
      />
      <PasswordRequirementsChecklist password={newPassword} policy={passwordPolicy} />
      <TextField
        label={t('auth.confirmPasswordLabel')}
        type={showPasswords ? 'text' : 'password'}
        size="small"
        required
        autoComplete="new-password"
        value={confirmPassword}
        onChange={(e) => setConfirmPassword(e.target.value)}
      />
      <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end' }}>
        {onCancel && (
          <Button type="button" variant="text" onClick={onCancel} disabled={submitting}>
            {cancelLabel ?? t('nav.closeMenu')}
          </Button>
        )}
        <Button type="submit" variant="contained" disabled={submitting}>
          {t('worker.savePasswordButton')}
        </Button>
      </Stack>
    </Stack>
  );
}
