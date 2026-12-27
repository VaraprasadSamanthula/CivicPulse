import { useEffect, useState } from 'react';
import LogoutIcon from '@mui/icons-material/Logout';
import VerifiedUserOutlinedIcon from '@mui/icons-material/VerifiedUserOutlined';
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
import { useNavigate } from 'react-router-dom';

import { verifyPortalAccess } from '../api/auth';
import { getApiErrorMessage } from '../api/client';
import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { PortalAccessResponse, PortalKey } from '../types/auth';

interface PortalShellPageProps {
  portal: PortalKey;
}

export function PortalShellPage({ portal }: PortalShellPageProps) {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [portalData, setPortalData] = useState<PortalAccessResponse | null>(null);
  const [verifying, setVerifying] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    verifyPortalAccess(portal, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setPortalData(data);
          setErrorMessage(null);
          setVerifying(false);
        }
      })
      .catch((error: unknown) => {
        if (
          controller.signal.aborted ||
          (axios.isAxiosError(error) && error.code === 'ERR_CANCELED')
        ) {
          return;
        }
        if (axios.isAxiosError(error) && error.response?.status === 403) {
          navigate(ROUTE_PATHS.UNAUTHORIZED, { replace: true });
          return;
        }
        setErrorMessage(getApiErrorMessage(error));
        setVerifying(false);
      });

    return () => {
      controller.abort();
    };
  }, [portal, navigate]);

  const handleLogout = async () => {
    setLoggingOut(true);
    try {
      await logout();
      navigate(ROUTE_PATHS.LOGIN, { replace: true });
    } finally {
      setLoggingOut(false);
    }
  };

  const roleTranslationKey =
    portal === 'worker' ? 'portals.field_worker' : `portals.${portal}`;
  const displayUser = portalData?.user ?? user;

  return (
    <Stack spacing={3}>
      <Card>
        <CardContent sx={{ p: { xs: 2.5, sm: 4 } }}>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={2}
            sx={{
              justifyContent: 'space-between',
              alignItems: { xs: 'flex-start', sm: 'center' },
              mb: 2,
            }}
          >
            <Box>
              <Typography variant="h4" component="h1" sx={{ mb: 0.5 }}>
                {t(`${roleTranslationKey}.title`)}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t(`${roleTranslationKey}.subtitle`)}
              </Typography>
            </Box>

            <Button
              variant="outlined"
              color="secondary"
              startIcon={<LogoutIcon />}
              disabled={loggingOut}
              onClick={() => void handleLogout()}
              sx={{ minHeight: 44 }}
            >
              {t('nav.signOut')}
            </Button>
          </Stack>

          <Divider sx={{ my: 2.5 }} />

          {verifying && (
            <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', py: 1 }}>
              <CircularProgress size={20} />
              <Typography variant="body2" color="text.secondary">
                {t('portals.verifyingPortal')}
              </Typography>
            </Stack>
          )}

          {errorMessage && (
            <Alert severity="error" variant="outlined" sx={{ mb: 2 }}>
              {errorMessage}
            </Alert>
          )}

          {!verifying && portalData && (
            <Alert
              severity="success"
              variant="outlined"
              icon={<VerifiedUserOutlinedIcon />}
              sx={{ mb: 3 }}
            >
              {t('portals.backendVerified')}
            </Alert>
          )}

          {displayUser && (
            <Box
              sx={{
                p: { xs: 2, sm: 2.5 },
                borderRadius: 2,
                bgcolor: 'background.default',
                border: '1px solid',
                borderColor: 'divider',
              }}
            >
              <Typography variant="subtitle2" sx={{ mb: 2, fontWeight: 700 }}>
                {t('portals.accountSection')}
              </Typography>
              <Box
                sx={{
                  display: 'grid',
                  gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)' },
                  gap: 2,
                }}
              >
                <Box>
                  <Typography variant="caption" color="text.secondary">
                    {t('portals.name')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {displayUser.full_name}
                  </Typography>
                </Box>
                <Box>
                  <Typography variant="caption" color="text.secondary">
                    {t('portals.email')}
                  </Typography>
                  <Typography
                    variant="body2"
                    sx={{ fontWeight: 600, overflowWrap: 'anywhere' }}
                  >
                    {displayUser.email}
                  </Typography>
                </Box>
                <Box>
                  <Typography variant="caption" color="text.secondary">
                    {t('portals.role')}
                  </Typography>
                  <Box sx={{ mt: 0.5 }}>
                    <Chip label={displayUser.role} size="small" color="primary" />
                  </Box>
                </Box>
                <Box>
                  <Typography variant="caption" color="text.secondary">
                    {t('portals.status')}
                  </Typography>
                  <Typography
                    variant="body2"
                    color={displayUser.is_active ? 'success.main' : 'error.main'}
                    sx={{ fontWeight: 600 }}
                  >
                    {displayUser.is_active
                      ? t('portals.active')
                      : t('portals.inactive')}
                  </Typography>
                </Box>
              </Box>
            </Box>
          )}

          <Typography variant="body2" color="text.secondary" sx={{ mt: 2.5 }}>
            {t('portals.phaseNotice')}
          </Typography>
        </CardContent>
      </Card>
    </Stack>
  );
}
