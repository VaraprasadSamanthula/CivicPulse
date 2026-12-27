import WifiOffOutlinedIcon from '@mui/icons-material/WifiOffOutlined';
import { Alert, AlertTitle } from '@mui/material';
import { useTranslation } from 'react-i18next';

import { useOnlineStatus } from '../hooks/useOnlineStatus';

export function OfflineBanner() {
  const isOnline = useOnlineStatus();
  const { t } = useTranslation();

  if (isOnline) {
    return null;
  }

  return (
    <Alert
      severity="warning"
      variant="outlined"
      icon={<WifiOffOutlinedIcon />}
      role="status"
      sx={{ mb: 3, bgcolor: 'background.paper' }}
    >
      <AlertTitle>{t('offline.title')}</AlertTitle>
      {t('offline.message')}
    </Alert>
  );
}
