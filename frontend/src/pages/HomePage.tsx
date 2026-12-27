import AccountBalanceOutlinedIcon from '@mui/icons-material/AccountBalanceOutlined';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import EngineeringOutlinedIcon from '@mui/icons-material/EngineeringOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import LayersOutlinedIcon from '@mui/icons-material/LayersOutlined';
import LocationOnOutlinedIcon from '@mui/icons-material/LocationOnOutlined';
import LoginIcon from '@mui/icons-material/Login';
import PersonAddOutlinedIcon from '@mui/icons-material/PersonAddOutlined';
import TrackChangesOutlinedIcon from '@mui/icons-material/TrackChangesOutlined';
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  Grid,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { BackendStatusCard } from '../components/BackendStatusCard';
import { PwaInstallCard } from '../components/PwaInstallCard';
import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS } from '../routes/routePaths';
import { ROLE_HOME_PATH } from '../types/auth';

export function HomePage() {
  const { t } = useTranslation();
  const { user, status } = useAuth();

  const userRoles = [
    {
      title: t('home.roles.citizenTitle'),
      description: t('home.roles.citizenDescription'),
      icon: GroupsOutlinedIcon,
    },
    {
      title: t('home.roles.adminTitle'),
      description: t('home.roles.adminDescription'),
      icon: AccountBalanceOutlinedIcon,
    },
    {
      title: t('home.roles.workerTitle'),
      description: t('home.roles.workerDescription'),
      icon: EngineeringOutlinedIcon,
    },
  ] as const;

  const plannedCapabilities = [
    {
      title: t('home.capabilities.reportingTitle'),
      detail: t('home.capabilities.reportingDetail'),
      icon: LocationOnOutlinedIcon,
    },
    {
      title: t('home.capabilities.duplicateTitle'),
      detail: t('home.capabilities.duplicateDetail'),
      icon: LayersOutlinedIcon,
    },
    {
      title: t('home.capabilities.trackingTitle'),
      detail: t('home.capabilities.trackingDetail'),
      icon: TrackChangesOutlinedIcon,
    },
  ] as const;

  return (
    <Stack spacing={{ xs: 4, sm: 5, md: 6 }}>
      {/* Hero & Live Connectivity */}
      <Grid container spacing={{ xs: 3, md: 4 }} sx={{ alignItems: 'stretch' }}>
        <Grid size={{ xs: 12, md: 7 }}>
          <Card sx={{ height: '100%', bgcolor: 'background.paper' }}>
            <CardContent
              sx={{
                p: { xs: 2.5, sm: 4 },
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'center',
                height: '100%',
              }}
            >
              <Box sx={{ mb: 2 }}>
                <Chip
                  label={t('home.badge')}
                  size="small"
                  color="primary"
                  variant="outlined"
                  sx={{ height: 'auto', '& .MuiChip-label': { whiteSpace: 'normal', py: 0.5 } }}
                />
              </Box>
              <Typography
                variant="h3"
                component="h1"
                sx={{
                  fontSize: { xs: '1.65rem', sm: '2.25rem', md: '2.6rem' },
                  mb: 0.75,
                }}
              >
                {t('common.appName')}
              </Typography>
              <Typography
                variant="subtitle1"
                color="primary"
                sx={{ fontWeight: 600, mb: 1.5 }}
              >
                {t('common.appTagline')}
              </Typography>
              <Typography
                variant="body1"
                color="text.secondary"
                sx={{ fontSize: { xs: '0.975rem', sm: '1.075rem' }, mb: 2.5 }}
              >
                {t('home.heroDescription')}
              </Typography>

              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1.5}
                sx={{ mb: 2.5 }}
              >
                {status === 'authenticated' && user ? (
                  <Button
                    component={RouterLink}
                    to={ROLE_HOME_PATH[user.role]}
                    variant="contained"
                    startIcon={<DashboardOutlinedIcon />}
                    sx={{ minHeight: 44 }}
                  >
                    {t('home.ctaGoToPortal')}
                  </Button>
                ) : (
                  <>
                    <Button
                      component={RouterLink}
                      to={ROUTE_PATHS.LOGIN}
                      variant="contained"
                      startIcon={<LoginIcon />}
                      sx={{ minHeight: 44 }}
                    >
                      {t('home.ctaSignIn')}
                    </Button>
                    <Button
                      component={RouterLink}
                      to={ROUTE_PATHS.REGISTER}
                      variant="outlined"
                      startIcon={<PersonAddOutlinedIcon />}
                      sx={{ minHeight: 44 }}
                    >
                      {t('home.ctaRegister')}
                    </Button>
                  </>
                )}
              </Stack>

              <Divider sx={{ mb: 2 }} />
              <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                <strong>{t('home.foundationNoteLabel')}</strong> {t('home.foundationNote')}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                <strong>{t('home.demoNoticeLabel')}</strong> {t('home.demoNotice')}
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 5 }}>
          <BackendStatusCard />
        </Grid>
      </Grid>

      {/* Installable Cross-Platform PWA Card */}
      <PwaInstallCard />

      {/* Intended Purpose & User Roles */}
      <Box component="section" aria-labelledby="intended-users-heading">
        <Stack spacing={1} sx={{ mb: 3 }}>
          <Typography variant="overline" color="primary" sx={{ fontWeight: 700 }}>
            {t('home.purposeOverline')}
          </Typography>
          <Typography id="intended-users-heading" variant="h5" component="h2">
            {t('home.purposeHeading')}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 680 }}>
            {t('home.purposeSubheading')}
          </Typography>
        </Stack>

        <Grid container spacing={3}>
          {userRoles.map(({ title, description, icon: Icon }) => (
            <Grid key={title} size={{ xs: 12, sm: 6, md: 4 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
                  <Box
                    sx={{
                      width: 42,
                      height: 42,
                      borderRadius: 2,
                      bgcolor: 'primary.main',
                      color: 'primary.contrastText',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      mb: 2,
                    }}
                  >
                    <Icon fontSize="small" />
                  </Box>
                  <Typography variant="h6" component="h3" sx={{ mb: 1 }}>
                    {title}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {description}
                  </Typography>
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Box>

      {/* Planned Capabilities Roadmap Overview */}
      <Box component="section" aria-labelledby="planned-architecture-heading">
        <Stack spacing={1} sx={{ mb: 3 }}>
          <Typography variant="overline" color="secondary" sx={{ fontWeight: 700 }}>
            {t('home.plannedOverline')}
          </Typography>
          <Typography id="planned-architecture-heading" variant="h5" component="h2">
            {t('home.plannedHeading')}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 680 }}>
            {t('home.plannedSubheading')}
          </Typography>
        </Stack>

        <Grid container spacing={3}>
          {plannedCapabilities.map(({ title, detail, icon: Icon }) => (
            <Grid key={title} size={{ xs: 12, md: 4 }}>
              <Card sx={{ height: '100%', bgcolor: 'background.paper' }}>
                <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
                  <Stack
                    direction="row"
                    spacing={1.5}
                    sx={{ mb: 1.5, alignItems: 'center' }}
                  >
                    <Icon color="primary" fontSize="small" />
                    <Typography
                      variant="subtitle1"
                      component="h3"
                      sx={{ fontWeight: 600 }}
                    >
                      {title}
                    </Typography>
                  </Stack>
                  <Typography variant="body2" color="text.secondary">
                    {detail}
                  </Typography>
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Box>
    </Stack>
  );
}
