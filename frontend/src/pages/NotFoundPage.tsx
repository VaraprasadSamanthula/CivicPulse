import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import SearchOffIcon from '@mui/icons-material/SearchOff';
import { Box, Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useLocation } from 'react-router-dom';

import { ROUTE_PATHS } from '../routes/routePaths';

export function NotFoundPage() {
  const location = useLocation();
  const { t } = useTranslation();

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
                color: 'primary.main',
              }}
            >
              <SearchOffIcon fontSize="large" />
            </Box>

            <Typography variant="overline" color="primary" sx={{ fontWeight: 700 }}>
              {t('notFound.overline')}
            </Typography>
            <Typography variant="h4" component="h1">
              {t('notFound.title')}
            </Typography>
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ overflowWrap: 'anywhere' }}
            >
              {t('notFound.messagePrefix')} <code>{location.pathname}</code>{' '}
              {t('notFound.messageSuffix')}
            </Typography>

            <Button
              component={RouterLink}
              to={ROUTE_PATHS.HOME}
              variant="contained"
              startIcon={<ArrowBackIcon />}
              sx={{ mt: 1, minHeight: 44 }}
            >
              {t('notFound.returnHome')}
            </Button>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  );
}
