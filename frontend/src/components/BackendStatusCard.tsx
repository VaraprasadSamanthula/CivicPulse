import { useEffect, useState } from 'react';
import CheckCircleOutlinedIcon from '@mui/icons-material/CheckCircleOutlined';
import ErrorOutlinedIcon from '@mui/icons-material/ErrorOutlined';
import RefreshIcon from '@mui/icons-material/Refresh';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  Stack,
  Typography,
} from '@mui/material';
import axios from 'axios';
import { useTranslation } from 'react-i18next';

import { getApiErrorMessage } from '../api/client';
import { fetchHealthStatus } from '../api/health';
import type { ConnectionState, HealthStatusResponse } from '../types/health';

export function BackendStatusCard() {
  const { t } = useTranslation();
  const [connectionState, setConnectionState] =
    useState<ConnectionState>('checking');
  const [healthData, setHealthData] = useState<HealthStatusResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [checkAttempt, setCheckAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    fetchHealthStatus(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setHealthData(data);
          setErrorMessage(null);
          setConnectionState('connected');
        }
      })
      .catch((error: unknown) => {
        if (
          controller.signal.aborted ||
          (axios.isAxiosError(error) && error.code === 'ERR_CANCELED')
        ) {
          return;
        }
        setHealthData(null);
        setErrorMessage(getApiErrorMessage(error));
        setConnectionState('unavailable');
      });

    return () => {
      controller.abort();
    };
  }, [checkAttempt]);

  const handleRetry = () => {
    setConnectionState('checking');
    setErrorMessage(null);
    setCheckAttempt((prev) => prev + 1);
  };

  const statusChip = (() => {
    if (connectionState === 'checking') {
      return (
        <Chip
          size="small"
          label={t('status.checking')}
          color="default"
          variant="outlined"
        />
      );
    }
    if (connectionState === 'connected') {
      return (
        <Chip
          size="small"
          icon={<CheckCircleOutlinedIcon />}
          label={t('status.connected')}
          color="success"
        />
      );
    }
    return (
      <Chip
        size="small"
        icon={<ErrorOutlinedIcon />}
        label={t('status.unavailable')}
        color="error"
      />
    );
  })();

  return (
    <Card
      component="section"
      aria-label="Backend connectivity status"
      sx={{ height: '100%', bgcolor: 'background.paper' }}
    >
      <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
        <Stack
          direction="row"
          spacing={1.5}
          sx={{
            mb: 2,
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            rowGap: 1,
          }}
        >
          <Box>
            <Typography variant="overline" color="text.secondary" sx={{ fontWeight: 700 }}>
              {t('status.overline')}
            </Typography>
            <Typography variant="h6" component="h2">
              {t('status.heading')}
            </Typography>
          </Box>
          {statusChip}
        </Stack>

        <Divider sx={{ mb: 2.5 }} />

        {connectionState === 'checking' && (
          <Stack
            direction="row"
            spacing={2}
            sx={{ py: 1.5, alignItems: 'center' }}
          >
            <CircularProgress size={22} aria-label={t('status.checking')} />
            <Typography variant="body2" color="text.secondary">
              {t('status.checkingDetail')}
            </Typography>
          </Stack>
        )}

        {connectionState === 'connected' && healthData && (
          <Stack spacing={2}>
            <Alert severity="success" variant="outlined">
              {t('status.connectedAlert')}
            </Alert>
            <Box
              sx={{
                display: 'grid',
                gridTemplateColumns: { xs: '1fr', sm: 'repeat(3, 1fr)' },
                gap: 1.5,
                p: 1.5,
                borderRadius: 2,
                bgcolor: 'background.default',
                border: '1px solid',
                borderColor: 'divider',
              }}
            >
              <Box>
                <Typography variant="caption" color="text.secondary">
                  {t('status.service')}
                </Typography>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  {healthData.name}
                </Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">
                  {t('status.status')}
                </Typography>
                <Typography
                  variant="body2"
                  color="success.main"
                  sx={{ fontWeight: 600 }}
                >
                  {healthData.status}
                </Typography>
              </Box>
              <Box>
                <Typography variant="caption" color="text.secondary">
                  {t('status.apiVersion')}
                </Typography>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  {healthData.version}
                </Typography>
              </Box>
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
              <Button
                variant="outlined"
                size="small"
                startIcon={<RefreshIcon />}
                onClick={handleRetry}
                sx={{ minHeight: { xs: 44, sm: 36 } }}
              >
                {t('status.recheck')}
              </Button>
            </Box>
          </Stack>
        )}

        {connectionState === 'unavailable' && (
          <Stack spacing={2}>
            <Alert severity="error" variant="outlined">
              {errorMessage ?? t('status.unavailable')}
            </Alert>
            <Typography variant="body2" color="text.secondary">
              {t('status.offlineFallback')}
            </Typography>
            <Box>
              <Button
                variant="contained"
                color="primary"
                startIcon={<RefreshIcon />}
                onClick={handleRetry}
                sx={{ minHeight: 44 }}
              >
                {t('status.retry')}
              </Button>
            </Box>
          </Stack>
        )}
      </CardContent>
    </Card>
  );
}
