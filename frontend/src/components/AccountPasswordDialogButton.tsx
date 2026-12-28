import { useState } from 'react';
import LockResetOutlinedIcon from '@mui/icons-material/LockResetOutlined';
import {
  Alert,
  Button,
  Dialog,
  DialogContent,
  DialogTitle,
  Snackbar,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { ChangePasswordForm } from './ChangePasswordForm';

export function AccountPasswordDialogButton() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  return (
    <>
      <Button
        size="small"
        variant="outlined"
        color="secondary"
        startIcon={<LockResetOutlinedIcon fontSize="small" />}
        onClick={() => setOpen(true)}
        sx={{ minHeight: 40 }}
      >
        {t('worker.changePasswordButton')}
      </Button>

      <Dialog open={open} onClose={() => setOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle>{t('account.changePasswordTitle')}</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
            {t('account.changePasswordSubtitle')}
          </Typography>
          <ChangePasswordForm
            onCancel={() => setOpen(false)}
            cancelLabel={t('account.cancelButton')}
            onSuccess={(msg) => {
              setOpen(false);
              setSuccessMsg(msg);
            }}
          />
        </DialogContent>
      </Dialog>

      <Snackbar
        open={Boolean(successMsg)}
        autoHideDuration={5000}
        onClose={() => setSuccessMsg(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert
          severity="success"
          variant="filled"
          onClose={() => setSuccessMsg(null)}
          sx={{ width: '100%' }}
        >
          {successMsg}
        </Alert>
      </Snackbar>
    </>
  );
}
