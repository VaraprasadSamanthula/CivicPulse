import { useState, type FormEvent } from 'react';
import {
  Alert,
  Button,
  Card,
  CardContent,
  Collapse,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { changePassword } from '../api/auth';
import { getApiErrorMessage } from '../api/client';
import { useAuth } from '../hooks/useAuth';

export function PasswordRotationPrompt() {
  const { t } = useTranslation();
  const { user, refreshSession } = useAuth();
  const [open, setOpen] = useState(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  if (!user?.must_change_password) {
    return null;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (newPassword.length < 15) {
      setError(t('validation.passwordMin'));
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
      setSuccess(t('worker.passwordUpdated'));
      setOpen(false);
      await refreshSession();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card variant="outlined" sx={{ borderColor: 'warning.main', bgcolor: '#FFFBEB' }}>
      <CardContent>
        <Stack spacing={1.5}>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1.5}
            sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
          >
            <Typography variant="body2" sx={{ fontWeight: 600 }}>
              {t('worker.mustChangePasswordNotice')}
            </Typography>
            <Button
              size="small"
              variant="outlined"
              onClick={() => setOpen((prev) => !prev)}
            >
              {t('worker.changePasswordButton')}
            </Button>
          </Stack>

          {success && <Alert severity="success">{success}</Alert>}

          <Collapse in={open}>
            <Stack
              component="form"
              onSubmit={(e) => void handleSubmit(e)}
              spacing={1.5}
              sx={{ pt: 1 }}
            >
              {error && <Alert severity="error">{error}</Alert>}
              <TextField
                label={t('worker.currentPasswordLabel')}
                type="password"
                size="small"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
              />
              <TextField
                label={t('worker.newPasswordLabel')}
                type="password"
                size="small"
                required
                helperText={t('auth.passwordHelp')}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <TextField
                label={t('auth.confirmPasswordLabel')}
                type="password"
                size="small"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
              <Button type="submit" variant="contained" disabled={submitting}>
                {t('worker.savePasswordButton')}
              </Button>
            </Stack>
          </Collapse>
        </Stack>
      </CardContent>
    </Card>
  );
}
