import { useState } from 'react';
import {
  Alert,
  Button,
  Card,
  CardContent,
  Collapse,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { useAuth } from '../hooks/useAuth';
import { ChangePasswordForm } from './ChangePasswordForm';

export function PasswordRotationPrompt() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  if (!user?.must_change_password) {
    return null;
  }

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
            <ChangePasswordForm
              onSuccess={(msg) => {
                setSuccess(msg);
                setOpen(false);
              }}
            />
          </Collapse>
        </Stack>
      </CardContent>
    </Card>
  );
}
