import { useState, type ReactNode } from 'react';
import AddCircleOutlinedIcon from '@mui/icons-material/AddCircleOutlined';
import BarChartOutlinedIcon from '@mui/icons-material/BarChartOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import CloseIcon from '@mui/icons-material/Close';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import ExploreOutlinedIcon from '@mui/icons-material/ExploreOutlined';
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted';
import GroupOutlinedIcon from '@mui/icons-material/GroupOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import HomeOutlinedIcon from '@mui/icons-material/HomeOutlined';
import LoginIcon from '@mui/icons-material/Login';
import LogoutIcon from '@mui/icons-material/Logout';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import MenuIcon from '@mui/icons-material/Menu';
import MoreHorizIcon from '@mui/icons-material/MoreHoriz';
import NotificationsOutlinedIcon from '@mui/icons-material/NotificationsOutlined';
import PersonAddOutlinedIcon from '@mui/icons-material/PersonAddOutlined';
import ThumbUpAltOutlinedIcon from '@mui/icons-material/ThumbUpAltOutlined';
import VerifiedOutlinedIcon from '@mui/icons-material/VerifiedOutlined';
import {
  AppBar,
  BottomNavigation,
  BottomNavigationAction,
  Box,
  Button,
  Chip,
  Container,
  Divider,
  Drawer,
  IconButton,
  Link,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Paper,
  Stack,
  Toolbar,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useLocation, useNavigate } from 'react-router-dom';

import { CivicPulseLogo } from '../components/CivicPulseLogo';
import { LanguageSelector } from '../components/LanguageSelector';
import { NotificationBell } from '../components/NotificationBell';
import { OfflineBanner } from '../components/OfflineBanner';
import { PwaInstallControl } from '../components/PwaInstallControl';
import { PwaUpdateNotification } from '../components/PwaUpdateNotification';
import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS } from '../routes/routePaths';

interface MainLayoutProps {
  children: ReactNode;
}

export function MainLayout({ children }: MainLayoutProps) {
  const { t } = useTranslation();
  const { user, status, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isCitizen = status === 'authenticated' && user?.role === 'citizen';
  const isAdmin = status === 'authenticated' && user?.role === 'admin';
  const isWorker = status === 'authenticated' && user?.role === 'field_worker';
  const hasBottomNav = isCitizen || isAdmin || isWorker;

  const handleSignOut = async () => {
    setMobileMenuOpen(false);
    await logout();
    navigate(ROUTE_PATHS.LOGIN, { replace: true });
  };

  const activeBottomTab = (() => {
    if (isCitizen) {
      if (location.pathname === ROUTE_PATHS.CITIZEN_REPORT) return ROUTE_PATHS.CITIZEN_REPORT;
      if (location.pathname.startsWith(ROUTE_PATHS.CITIZEN_COMPLAINTS)) return ROUTE_PATHS.CITIZEN_COMPLAINTS;
      if (location.pathname === ROUTE_PATHS.CITIZEN_NEARBY) return ROUTE_PATHS.CITIZEN_NEARBY;
      if (location.pathname === ROUTE_PATHS.CITIZEN) return ROUTE_PATHS.CITIZEN;
      return 'more';
    }
    if (isAdmin) {
      if (location.pathname === ROUTE_PATHS.ADMIN_VERIFICATION) return ROUTE_PATHS.ADMIN_VERIFICATION;
      if (location.pathname.startsWith(ROUTE_PATHS.ADMIN_COMPLAINTS)) return ROUTE_PATHS.ADMIN_COMPLAINTS;
      if (location.pathname === ROUTE_PATHS.ADMIN_NOTIFICATIONS) return ROUTE_PATHS.ADMIN_NOTIFICATIONS;
      if (location.pathname === ROUTE_PATHS.ADMIN) return ROUTE_PATHS.ADMIN;
      return 'more';
    }
    if (isWorker) {
      if (location.pathname === ROUTE_PATHS.WORKER_HISTORY) return ROUTE_PATHS.WORKER_HISTORY;
      if (location.pathname.startsWith(ROUTE_PATHS.WORKER_TASKS)) return ROUTE_PATHS.WORKER_TASKS;
      if (location.pathname === ROUTE_PATHS.WORKER_NOTIFICATIONS) return ROUTE_PATHS.WORKER_NOTIFICATIONS;
      if (location.pathname === ROUTE_PATHS.WORKER) return ROUTE_PATHS.WORKER;
      return 'more';
    }
    return 'more';
  })();

  return (
    <Box
      sx={{
        minHeight: '100dvh',
        display: 'flex',
        flexDirection: 'column',
        bgcolor: 'background.default',
      }}
    >
      <AppBar
        position="sticky"
        sx={{
          pt: 'env(safe-area-inset-top)',
          pl: 'env(safe-area-inset-left)',
          pr: 'env(safe-area-inset-right)',
        }}
      >
        <Container maxWidth="lg">
          <Toolbar
            disableGutters
            sx={{
              justifyContent: 'space-between',
              minHeight: { xs: 64, sm: 72 },
              gap: 1.5,
            }}
          >
            <Link
              component={RouterLink}
              to={ROUTE_PATHS.HOME}
              underline="none"
              aria-label="CivicPulse Home"
              sx={{ display: 'inline-flex', alignItems: 'center', minWidth: 0 }}
            >
              <CivicPulseLogo />
            </Link>

            {/* Desktop & Tablet Navigation */}
            <Stack
              direction="row"
              spacing={1}
              sx={{
                alignItems: 'center',
                display: { xs: 'none', md: 'flex' },
                flexWrap: 'wrap',
              }}
            >
              <Link
                component={RouterLink}
                to={ROUTE_PATHS.HOME}
                underline="hover"
                color="text.primary"
                sx={{ fontSize: '0.925rem', fontWeight: 600, px: 1 }}
              >
                {t('nav.overview')}
              </Link>

              {isCitizen && (
                <>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.CITIZEN}
                    variant={location.pathname === ROUTE_PATHS.CITIZEN ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('citizen.nav.home')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.CITIZEN_REPORT}
                    variant={location.pathname === ROUTE_PATHS.CITIZEN_REPORT ? 'contained' : 'outlined'}
                    size="small"
                    startIcon={<AddCircleOutlinedIcon />}
                    sx={{ minHeight: 40 }}
                  >
                    {t('citizen.nav.reportIssue')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.CITIZEN_COMPLAINTS}
                    variant={location.pathname.startsWith(ROUTE_PATHS.CITIZEN_COMPLAINTS) ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('citizen.nav.myIssues')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.CITIZEN_NEARBY}
                    variant={location.pathname === ROUTE_PATHS.CITIZEN_NEARBY ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('citizen.nav.nearbyIssues')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.CITIZEN_SUPPORTED}
                    variant={location.pathname === ROUTE_PATHS.CITIZEN_SUPPORTED ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('citizen.nav.supportedIssues')}
                  </Button>
                </>
              )}

              {isAdmin && (
                <>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN}
                    variant={location.pathname === ROUTE_PATHS.ADMIN ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.dashboard')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN_COMPLAINTS}
                    variant={location.pathname.startsWith(ROUTE_PATHS.ADMIN_COMPLAINTS) ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.complaints')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN_VERIFICATION}
                    variant={location.pathname === ROUTE_PATHS.ADMIN_VERIFICATION ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.verification')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN_DEPARTMENTS}
                    variant={location.pathname === ROUTE_PATHS.ADMIN_DEPARTMENTS ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.departments')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN_CATEGORIES}
                    variant={location.pathname === ROUTE_PATHS.ADMIN_CATEGORIES ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.categories')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN_WORKERS}
                    variant={location.pathname === ROUTE_PATHS.ADMIN_WORKERS ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.workers')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.ADMIN_ANALYTICS}
                    variant={location.pathname.startsWith(ROUTE_PATHS.ADMIN_ANALYTICS) ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('admin.nav.analytics')}
                  </Button>
                </>
              )}

              {isWorker && (
                <>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.WORKER}
                    variant={location.pathname === ROUTE_PATHS.WORKER ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('worker.nav.dashboard')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.WORKER_TASKS}
                    variant={location.pathname.startsWith(ROUTE_PATHS.WORKER_TASKS) ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('worker.nav.tasks')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.WORKER_HISTORY}
                    variant={location.pathname === ROUTE_PATHS.WORKER_HISTORY ? 'contained' : 'text'}
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('worker.nav.history')}
                  </Button>
                </>
              )}

              {status === 'authenticated' && user ? (
                <>
                  <NotificationBell />
                  <Button
                    variant="text"
                    color="secondary"
                    size="small"
                    startIcon={<LogoutIcon />}
                    onClick={() => void handleSignOut()}
                    sx={{ minHeight: 40 }}
                  >
                    {t('nav.signOut')}
                  </Button>
                </>
              ) : (
                <>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.LOGIN}
                    variant="outlined"
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('nav.signIn')}
                  </Button>
                  <Button
                    component={RouterLink}
                    to={ROUTE_PATHS.REGISTER}
                    variant="contained"
                    size="small"
                    sx={{ minHeight: 40 }}
                  >
                    {t('nav.register')}
                  </Button>
                </>
              )}

              <LanguageSelector />
              <PwaInstallControl />
            </Stack>

            {/* Mobile Triggers */}
            <Stack
              direction="row"
              spacing={0.5}
              sx={{
                alignItems: 'center',
                display: { xs: 'flex', md: 'none' },
              }}
            >
              {status === 'authenticated' && <NotificationBell />}
              <IconButton
                aria-label={t('nav.openMenu')}
                color="inherit"
                edge="end"
                onClick={() => setMobileMenuOpen(true)}
              >
                <MenuIcon />
              </IconButton>
            </Stack>
          </Toolbar>
        </Container>
      </AppBar>

      {/* Mobile Navigation Drawer */}
      <Drawer
        anchor="right"
        open={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
        slotProps={{
          paper: {
            sx: {
              width: { xs: 'min(85vw, 320px)' },
              pt: 'env(safe-area-inset-top)',
              pb: 'env(safe-area-inset-bottom)',
            },
          },
        }}
      >
        <Box sx={{ p: 2, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <CivicPulseLogo compact />
          <IconButton aria-label={t('nav.closeMenu')} onClick={() => setMobileMenuOpen(false)}>
            <CloseIcon />
          </IconButton>
        </Box>
        <Divider />
        <List sx={{ px: 1, py: 1.5 }}>
          <ListItemButton
            component={RouterLink}
            to={ROUTE_PATHS.HOME}
            onClick={() => setMobileMenuOpen(false)}
            sx={{ borderRadius: 2, minHeight: 48 }}
          >
            <ListItemIcon sx={{ minWidth: 38 }}>
              <HomeOutlinedIcon color="primary" fontSize="small" />
            </ListItemIcon>
            <ListItemText primary={t('nav.overview')} />
          </ListItemButton>

          {isCitizen && (
            <>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.CITIZEN} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><DashboardOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('citizen.nav.home')} secondary={user?.email} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.CITIZEN_REPORT} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><AddCircleOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('citizen.nav.reportIssue')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.CITIZEN_COMPLAINTS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><FormatListBulletedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('citizen.nav.myIssues')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.CITIZEN_NEARBY} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><ExploreOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('citizen.nav.nearbyIssues')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.CITIZEN_SUPPORTED} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><ThumbUpAltOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('citizen.nav.supportedIssues')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.CITIZEN_NOTIFICATIONS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><NotificationsOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('notifications.title')} />
              </ListItemButton>
            </>
          )}

          {isAdmin && (
            <>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><DashboardOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.dashboard')} secondary={user?.email} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_COMPLAINTS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><FormatListBulletedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.complaints')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_VERIFICATION} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><VerifiedOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.verification')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_DEPARTMENTS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><BusinessOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.departments')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_CATEGORIES} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><CategoryOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.categories')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_WORKERS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><GroupOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.workers')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_ANALYTICS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><BarChartOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.analytics')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_ANALYTICS_HOTSPOTS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><MapOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('admin.nav.hotspots')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.ADMIN_NOTIFICATIONS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><NotificationsOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('notifications.title')} />
              </ListItemButton>
            </>
          )}

          {isWorker && (
            <>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.WORKER} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><DashboardOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('worker.nav.dashboard')} secondary={user?.email} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.WORKER_TASKS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><FormatListBulletedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('worker.nav.tasks')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.WORKER_HISTORY} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><HistoryOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('worker.nav.history')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.WORKER_NOTIFICATIONS} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><NotificationsOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('notifications.title')} />
              </ListItemButton>
            </>
          )}

          {status === 'authenticated' && user ? (
            <ListItemButton onClick={() => void handleSignOut()} sx={{ borderRadius: 2, minHeight: 48 }}>
              <ListItemIcon sx={{ minWidth: 38 }}><LogoutIcon color="secondary" fontSize="small" /></ListItemIcon>
              <ListItemText primary={t('nav.signOut')} />
            </ListItemButton>
          ) : (
            <>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.LOGIN} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><LoginIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('nav.signIn')} />
              </ListItemButton>
              <ListItemButton component={RouterLink} to={ROUTE_PATHS.REGISTER} onClick={() => setMobileMenuOpen(false)} sx={{ borderRadius: 2, minHeight: 48 }}>
                <ListItemIcon sx={{ minWidth: 38 }}><PersonAddOutlinedIcon color="primary" fontSize="small" /></ListItemIcon>
                <ListItemText primary={t('nav.register')} />
              </ListItemButton>
            </>
          )}
        </List>
        <Divider />
        <Stack spacing={2} sx={{ p: 2.5 }}>
          <LanguageSelector fullWidth />
          <PwaInstallControl onActionComplete={() => setMobileMenuOpen(false)} />
          <Box>
            <Chip label={t('nav.phaseBadge')} size="small" variant="outlined" color="primary" />
          </Box>
          <Typography variant="caption" color="text.secondary">
            {t('nav.drawerNote')}
          </Typography>
        </Stack>
      </Drawer>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          py: { xs: 3, sm: 4, md: 6 },
          pl: 'env(safe-area-inset-left)',
          pr: 'env(safe-area-inset-right)',
        }}
      >
        <Container maxWidth="lg">
          <OfflineBanner />
          {children}
        </Container>
      </Box>

      <Box
        component="footer"
        sx={{
          borderTop: '1px solid',
          borderColor: 'divider',
          bgcolor: 'background.paper',
          py: 3,
          pb: hasBottomNav
            ? {
                xs: 'calc(84px + env(safe-area-inset-bottom))',
                md: 'calc(24px + env(safe-area-inset-bottom))',
              }
            : 'calc(24px + env(safe-area-inset-bottom))',
          pl: 'env(safe-area-inset-left)',
          pr: 'env(safe-area-inset-right)',
        }}
      >
        <Container maxWidth="lg">
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={1.5}
            sx={{
              justifyContent: 'space-between',
              alignItems: { xs: 'flex-start', sm: 'center' },
            }}
          >
            <CivicPulseLogo compact />
            <Typography variant="body2" color="text.secondary">
              {t('footer.tagline')}
            </Typography>
          </Stack>
        </Container>
      </Box>

      {hasBottomNav && (
        <Paper
          elevation={3}
          sx={{
            display: { xs: 'block', md: 'none' },
            position: 'fixed',
            bottom: 0,
            left: 0,
            right: 0,
            zIndex: 1100,
            pb: 'env(safe-area-inset-bottom)',
            borderTop: '1px solid',
            borderColor: 'divider',
          }}
        >
          {isCitizen && (
            <BottomNavigation
              showLabels
              value={activeBottomTab}
              onChange={(_e, nextValue: string) => {
                if (nextValue === 'more') setMobileMenuOpen(true);
                else navigate(nextValue);
              }}
            >
              <BottomNavigationAction label={t('citizen.nav.home')} value={ROUTE_PATHS.CITIZEN} icon={<HomeOutlinedIcon />} />
              <BottomNavigationAction label={t('citizen.nav.reportShort')} value={ROUTE_PATHS.CITIZEN_REPORT} icon={<AddCircleOutlinedIcon />} />
              <BottomNavigationAction label={t('citizen.nav.myIssues')} value={ROUTE_PATHS.CITIZEN_COMPLAINTS} icon={<FormatListBulletedIcon />} />
              <BottomNavigationAction label={t('citizen.nav.nearbyShort')} value={ROUTE_PATHS.CITIZEN_NEARBY} icon={<ExploreOutlinedIcon />} />
              <BottomNavigationAction label={t('citizen.nav.more')} value="more" icon={<MoreHorizIcon />} />
            </BottomNavigation>
          )}
          {isAdmin && (
            <BottomNavigation
              showLabels
              value={activeBottomTab}
              onChange={(_e, nextValue: string) => {
                if (nextValue === 'more') setMobileMenuOpen(true);
                else navigate(nextValue);
              }}
            >
              <BottomNavigationAction label={t('admin.nav.dashboard')} value={ROUTE_PATHS.ADMIN} icon={<DashboardOutlinedIcon />} />
              <BottomNavigationAction label={t('admin.nav.complaints')} value={ROUTE_PATHS.ADMIN_COMPLAINTS} icon={<FormatListBulletedIcon />} />
              <BottomNavigationAction label={t('admin.nav.verificationShort')} value={ROUTE_PATHS.ADMIN_VERIFICATION} icon={<VerifiedOutlinedIcon />} />
              <BottomNavigationAction label={t('notifications.shortTitle')} value={ROUTE_PATHS.ADMIN_NOTIFICATIONS} icon={<NotificationsOutlinedIcon />} />
              <BottomNavigationAction label={t('citizen.nav.more')} value="more" icon={<MoreHorizIcon />} />
            </BottomNavigation>
          )}
          {isWorker && (
            <BottomNavigation
              showLabels
              value={activeBottomTab}
              onChange={(_e, nextValue: string) => {
                if (nextValue === 'more') setMobileMenuOpen(true);
                else navigate(nextValue);
              }}
            >
              <BottomNavigationAction label={t('worker.nav.dashboard')} value={ROUTE_PATHS.WORKER} icon={<DashboardOutlinedIcon />} />
              <BottomNavigationAction label={t('worker.nav.tasks')} value={ROUTE_PATHS.WORKER_TASKS} icon={<FormatListBulletedIcon />} />
              <BottomNavigationAction label={t('worker.nav.history')} value={ROUTE_PATHS.WORKER_HISTORY} icon={<HistoryOutlinedIcon />} />
              <BottomNavigationAction label={t('notifications.shortTitle')} value={ROUTE_PATHS.WORKER_NOTIFICATIONS} icon={<NotificationsOutlinedIcon />} />
              <BottomNavigationAction label={t('citizen.nav.more')} value="more" icon={<MoreHorizIcon />} />
            </BottomNavigation>
          )}
        </Paper>
      )}

      <PwaUpdateNotification />
    </Box>
  );
}
