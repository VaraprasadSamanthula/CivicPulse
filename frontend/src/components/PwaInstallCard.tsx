import { useState } from 'react';
import DevicesOutlinedIcon from '@mui/icons-material/DevicesOutlined';
import GetAppOutlinedIcon from '@mui/icons-material/GetAppOutlined';
import { Box, Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

import { PwaInstallGuideDialog } from './PwaInstallControl';
import { usePwaInstall } from '../hooks/usePwaInstall';

export function PwaInstallCard() {
  const { t } = useTranslation();
  const {
    canPromptInstall,
    isStandalone,
    isDismissed,
    isIos,
    isAndroid,
    promptInstall,
    dismissInstallNotice,
  } = usePwaInstall();
  const [guideOpen, setGuideOpen] = useState(false);

  if (isStandalone || (isDismissed && !canPromptInstall)) {
    return null;
  }

  const handleInstallClick = async () => {
    if (canPromptInstall) {
      await promptInstall();
      return;
    }
    setGuideOpen(true);
  };

  return (
    <>
      <Card
        component="section"
        aria-label="Cross-platform installation"
        sx={{ bgcolor: 'background.paper' }}
      >
        <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
          <Stack
            direction={{ xs: 'column', md: 'row' }}
            spacing={2.5}
            sx={{
              alignItems: { xs: 'flex-start', md: 'center' },
              justifyContent: 'space-between',
            }}
          >
            <Stack direction="row" spacing={2} sx={{ alignItems: 'flex-start' }}>
              <Box
                sx={{
                  width: 42,
                  height: 42,
                  borderRadius: 2,
                  bgcolor: 'background.default',
                  border: '1px solid',
                  borderColor: 'divider',
                  color: 'primary.main',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                <DevicesOutlinedIcon fontSize="small" />
              </Box>
              <Box>
                <Typography variant="subtitle1" component="h2" sx={{ fontWeight: 600 }}>
                  {t('pwa.cardTitle')}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {t('pwa.cardDescription')}
                </Typography>
              </Box>
            </Stack>

            <Box
              sx={{
                display: 'flex',
                flexWrap: 'wrap',
                gap: 1.5,
                alignItems: 'center',
                flexShrink: 0,
              }}
            >
              <Button
                variant="contained"
                color="primary"
                startIcon={<GetAppOutlinedIcon />}
                onClick={() => {
                  void handleInstallClick();
                }}
                sx={{ minHeight: 44 }}
              >
                {canPromptInstall ? t('pwa.installButton') : t('pwa.howToInstallButton')}
              </Button>
              <Button
                variant="text"
                color="secondary"
                size="small"
                onClick={dismissInstallNotice}
                sx={{ minHeight: 44 }}
              >
                {t('pwa.dismiss')}
              </Button>
            </Box>
          </Stack>
        </CardContent>
      </Card>

      <PwaInstallGuideDialog
        open={guideOpen}
        onClose={() => setGuideOpen(false)}
        isIos={isIos}
        isAndroid={isAndroid}
      />
    </>
  );
}
