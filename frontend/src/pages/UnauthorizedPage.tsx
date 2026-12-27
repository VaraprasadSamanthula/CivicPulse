import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import { Box, Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS } from '../routes/routePaths';
import { ROLE_HOME_PATH } from '../types/auth';

export function UnauthorizedPage() {
  const { t } = useTranslation();
  const { user } = useAuth();

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        py: { xs: 4, md: 8 },
      }}
    >
      <Card sx={{ maxWidth: 520, width: '100%' }}>
        <CardContent sx={{ p: { xs: 3, sm: 4 }, textAlign: 'center' }}>
          <Stack spacing={2} sx={{ alignItems: 'center' }}>
            <Box
              sx={{
                width: 56,
                height: 56,
                borderRadius: '50%',
                bgcolor: 'background.default',
                border: '1px solid',
                borderColor: 'divider',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'error.main',
              }}
            >
              <LockOutlinedIcon fontSize="large" />
            </Box>

            <Typography variant="overline" color="error" sx={{ fontWeight: 700 }}>
              {t('unauthorized.overline')}
            </Typography>
            <Typography variant="h4" component="h1">
              {t('unauthorized.title')}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {t('unauthorized.message')}
            </Typography>

            <Stack
              direction={{ xs: 'column', sm: 'row' }}
              spacing={1.5}
              sx={{ pt: 1 }}
            >
              {user && (
                <Button
                  component={RouterLink}
                  to={ROLE_HOME_PATH[user.role]}
                  variant="contained"
                  sx={{ minHeight: 44 }}
                >
                  {t('unauthorized.goToMyPortal')}
                </Button>
              )}
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.HOME}
                variant={user ? 'outlined' : 'contained'}
                startIcon={<ArrowBackIcon />}
                sx={{ minHeight: 44 }}
              >
                {t('unauthorized.returnHome')}
              </Button>
            </Stack>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
