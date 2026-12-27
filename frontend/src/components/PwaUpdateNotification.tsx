import SystemUpdateAltOutlinedIcon from '@mui/icons-material/SystemUpdateAltOutlined';
import { Alert, Button, Snackbar, Stack } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { useRegisterSW } from 'virtual:pwa-register/react';

export function PwaUpdateNotification() {
  const { t } = useTranslation();
  const {
    needRefresh: [needRefresh, setNeedRefresh],
    updateServiceWorker,
  } = useRegisterSW();

  if (!needRefresh) {
    return null;
  }

  return (
    <Snackbar
      open={needRefresh}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      sx={{ mb: 'env(safe-area-inset-bottom)' }}
    >
      <Alert
        severity="info"
        variant="filled"
        icon={<SystemUpdateAltOutlinedIcon />}
        action={
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <Button
              color="inherit"
              size="small"
              onClick={() => {
                setNeedRefresh(false);
              }}
            >
              {t('pwa.updateLater')}
            </Button>
            <Button
              variant="outlined"
              color="inherit"
              size="small"
              onClick={() => {
                void updateServiceWorker(true);
              }}
            >
              {t('pwa.updateNow')}
            </Button>
          </Stack>
        }
      >
        {t('pwa.updateMessage')}
      </Alert>
    </Snackbar>
  );
}
