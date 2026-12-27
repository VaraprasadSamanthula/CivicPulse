import { useState } from 'react';
import CloseIcon from '@mui/icons-material/Close';
import GetAppOutlinedIcon from '@mui/icons-material/GetAppOutlined';
import InstallMobileOutlinedIcon from '@mui/icons-material/InstallMobileOutlined';
import IosShareIcon from '@mui/icons-material/IosShare';
import LaptopMacOutlinedIcon from '@mui/icons-material/LaptopMacOutlined';
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { usePwaInstall } from '../hooks/usePwaInstall';

interface PwaInstallGuideDialogProps {
  open: boolean;
  onClose: () => void;
  isIos: boolean;
  isAndroid: boolean;
}

export function PwaInstallGuideDialog({
  open,
  onClose,
  isIos,
  isAndroid,
}: PwaInstallGuideDialogProps) {
  const { t } = useTranslation();

  return (
    <Dialog
      open={open}
      onClose={onClose}
      aria-labelledby="pwa-install-guide-title"
      fullWidth
      maxWidth="sm"
    >
      <DialogTitle
        id="pwa-install-guide-title"
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          pr: 1.5,
        }}
      >
        {t('pwa.dialogTitle')}
        <IconButton
          aria-label="Close install instructions"
          onClick={onClose}
          sx={{ minWidth: 44, minHeight: 44 }}
        >
          <CloseIcon />
        </IconButton>
      </DialogTitle>

      <DialogContent dividers>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          {t('pwa.dialogIntro')}
        </Typography>

        <List disablePadding>
          <ListItem alignItems="flex-start" sx={{ px: 0 }}>
            <ListItemIcon sx={{ minWidth: 36, mt: 0.5 }}>
              <InstallMobileOutlinedIcon color="primary" fontSize="small" />
            </ListItemIcon>
            <ListItemText
              primary={isAndroid ? t('pwa.androidYourDevice') : t('pwa.androidTitle')}
              secondary={t('pwa.androidSteps')}
            />
          </ListItem>

          <ListItem alignItems="flex-start" sx={{ px: 0 }}>
            <ListItemIcon sx={{ minWidth: 36, mt: 0.5 }}>
              <IosShareIcon color="primary" fontSize="small" />
            </ListItemIcon>
            <ListItemText
              primary={isIos ? t('pwa.iosYourDevice') : t('pwa.iosTitle')}
              secondary={t('pwa.iosSteps')}
            />
          </ListItem>

          <ListItem alignItems="flex-start" sx={{ px: 0 }}>
            <ListItemIcon sx={{ minWidth: 36, mt: 0.5 }}>
              <LaptopMacOutlinedIcon color="primary" fontSize="small" />
            </ListItemIcon>
            <ListItemText
              primary={t('pwa.desktopTitle')}
              secondary={t('pwa.desktopSteps')}
            />
          </ListItem>
        </List>

        <Alert severity="info" variant="outlined" sx={{ mt: 2 }}>
          {t('pwa.httpsNotice')}
        </Alert>
      </DialogContent>

      <DialogActions sx={{ px: 3, py: 2 }}>
        <Button onClick={onClose} variant="contained" sx={{ minHeight: 44 }}>
          {t('pwa.gotIt')}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

interface PwaInstallControlProps {
  onActionComplete?: () => void;
}

export function PwaInstallControl({ onActionComplete }: PwaInstallControlProps) {
  const { t } = useTranslation();
  const {
    canPromptInstall,
    isStandalone,
    isIos,
    isAndroid,
    promptInstall,
  } = usePwaInstall();
  const [guideOpen, setGuideOpen] = useState(false);

  if (isStandalone) {
    return null;
  }

  const handleInstallClick = async () => {
    if (canPromptInstall) {
      await promptInstall();
      onActionComplete?.();
      return;
    }
    setGuideOpen(true);
  };

  return (
    <>
      <Button
        variant={canPromptInstall ? 'contained' : 'outlined'}
        color="primary"
        size="small"
        startIcon={<GetAppOutlinedIcon />}
        onClick={() => {
          void handleInstallClick();
        }}
        sx={{ minHeight: 40, whiteSpace: 'nowrap' }}
      >
        {canPromptInstall ? t('pwa.installButton') : t('pwa.installAppShort')}
      </Button>

      <PwaInstallGuideDialog
        open={guideOpen}
        onClose={() => {
          setGuideOpen(false);
          onActionComplete?.();
        }}
        isIos={isIos}
        isAndroid={isAndroid}
      />
    </>
  );
}
