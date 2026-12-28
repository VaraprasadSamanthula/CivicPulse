import { useEffect, useState } from 'react';
import BarChartOutlinedIcon from '@mui/icons-material/BarChartOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import CategoryOutlinedIcon from '@mui/icons-material/CategoryOutlined';
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted';
import GroupOutlinedIcon from '@mui/icons-material/GroupOutlined';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import VerifiedOutlinedIcon from '@mui/icons-material/VerifiedOutlined';
import WarningAmberOutlinedIcon from '@mui/icons-material/WarningAmberOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  Grid,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { fetchAdminDashboard } from '../api/phase5';
import { AccountPasswordDialogButton } from '../components/AccountPasswordDialogButton';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS, buildAdminComplaintDetailPath } from '../routes/routePaths';
import type { AdminDashboardData } from '../types/phase5';

export function AdminDashboardPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchAdminDashboard()
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(getApiErrorMessage(err));
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const metricCards = data
    ? [
        { label: t('admin.metrics.total'), value: data.total_complaints },
        { label: t('admin.metrics.newlySubmitted'), value: data.reported_complaints },
        { label: t('admin.metrics.awaitingTriage'), value: data.awaiting_triage_complaints },
        { label: t('admin.metrics.assigned'), value: data.assigned_complaints },
        { label: t('admin.metrics.inProgress'), value: data.in_progress_complaints },
        {
          label: t('admin.metrics.awaitingVerification'),
          value: data.pending_verification_complaints,
        },
        { label: t('admin.metrics.resolved'), value: data.resolved_complaints },
        { label: t('admin.metrics.reopened'), value: data.reopened_complaints },
        { label: t('admin.metrics.overdue'), value: data.overdue_complaints },
        { label: t('admin.metrics.highPriority'), value: data.high_priority_complaints },
        { label: t('admin.metrics.activeWorkers'), value: data.active_field_workers },
      ]
    : [];

  return (
    <Stack spacing={3}>
      <Card>
        <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
          <Stack
            direction={{ xs: 'column', md: 'row' }}
            spacing={2}
            sx={{ justifyContent: 'space-between', alignItems: { md: 'center' } }}
          >
            <Stack spacing={1}>
              <Chip
                size="small"
                color="primary"
                variant="outlined"
                label={t('portals.admin.title')}
                sx={{ alignSelf: 'flex-start' }}
              />
              <Typography variant="h4" component="h1">
                {t('admin.dashboard.welcome', { name: user?.full_name ?? '' })}
              </Typography>
              <Typography variant="body1" color="text.secondary">
                {t('admin.dashboard.subtitle')}
              </Typography>
            </Stack>

            <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_COMPLAINTS}
                variant="contained"
                startIcon={<FormatListBulletedIcon />}
              >
                {t('admin.nav.complaints')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_VERIFICATION}
                variant="outlined"
                startIcon={<VerifiedOutlinedIcon />}
              >
                {t('admin.nav.verification')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_DEPARTMENTS}
                variant="outlined"
                startIcon={<BusinessOutlinedIcon />}
              >
                {t('admin.nav.departments')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_CATEGORIES}
                variant="outlined"
                startIcon={<CategoryOutlinedIcon />}
              >
                {t('admin.nav.categories')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_WORKERS}
                variant="outlined"
                startIcon={<GroupOutlinedIcon />}
              >
                {t('admin.nav.workers')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_ANALYTICS}
                variant="outlined"
                startIcon={<BarChartOutlinedIcon />}
              >
                {t('admin.nav.analytics')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_ANALYTICS_HOTSPOTS}
                variant="outlined"
                startIcon={<MapOutlinedIcon />}
              >
                {t('admin.nav.hotspots')}
              </Button>
              <AccountPasswordDialogButton />
            </Stack>
          </Stack>
        </CardContent>
      </Card>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert severity="error">{error}</Alert>
      ) : data ? (
        <>
          <Grid container spacing={2}>
            {metricCards.map((item) => (
              <Grid key={item.label} size={{ xs: 6, sm: 4, md: 3, lg: 2 }}>
                <Card sx={{ height: '100%' }}>
                  <CardContent>
                    <Typography variant="h4" component="p">
                      {item.value}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {item.label}
                    </Typography>
                  </CardContent>
                </Card>
              </Grid>
            ))}
          </Grid>

          <Grid container spacing={3}>
            {/* Priority Queue */}
            <Grid size={{ xs: 12, lg: 6 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent>
                  <Stack spacing={2}>
                    <Typography variant="h6">
                      {t('admin.dashboard.priorityQueueHeading')}
                    </Typography>
                    <Divider />
                    {data.priority_queue.length === 0 ? (
                      <Alert severity="info">{t('admin.dashboard.emptyQueue')}</Alert>
                    ) : (
                      <Stack spacing={1.5}>
                        {data.priority_queue.map((c) => (
                          <Card key={c.id} variant="outlined">
                            <CardContent sx={{ py: 1.5, '&:last-child': { pb: 1.5 } }}>
                              <Stack spacing={1}>
                                <Stack
                                  direction="row"
                                  spacing={1}
                                  sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                                >
                                  <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                                    {c.reference_code} • {c.title}
                                  </Typography>
                                  <Chip
                                    size="small"
                                    color={
                                      c.priority === 'CRITICAL' || c.priority === 'HIGH'
                                        ? 'error'
                                        : 'default'
                                    }
                                    label={t(`priority.${c.priority}`, c.priority)}
                                  />
                                </Stack>
                                <Stack
                                  direction="row"
                                  spacing={1}
                                  sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                                >
                                  <ComplaintStatusChip status={c.status} />
                                  <Button
                                    component={RouterLink}
                                    to={buildAdminComplaintDetailPath(c.id)}
                                    size="small"
                                  >
                                    {t('admin.actions.manage')}
                                  </Button>
                                </Stack>
                              </Stack>
                            </CardContent>
                          </Card>
                        ))}
                      </Stack>
                    )}
                  </Stack>
                </CardContent>
              </Card>
            </Grid>

            {/* Verification Queue */}
            <Grid size={{ xs: 12, lg: 6 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent>
                  <Stack spacing={2}>
                    <Typography variant="h6">
                      {t('admin.dashboard.verificationQueueHeading')}
                    </Typography>
                    <Divider />
                    {data.verification_queue.length === 0 ? (
                      <Alert severity="info">
                        {t('admin.dashboard.emptyVerification')}
                      </Alert>
                    ) : (
                      <Stack spacing={1.5}>
                        {data.verification_queue.map((c) => (
                          <Card key={c.id} variant="outlined">
                            <CardContent sx={{ py: 1.5, '&:last-child': { pb: 1.5 } }}>
                              <Stack
                                direction="row"
                                spacing={1}
                                sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                              >
                                <Box sx={{ minWidth: 0 }}>
                                  <Typography variant="subtitle2" noWrap sx={{ fontWeight: 700 }}>
                                    {c.reference_code} • {c.title}
                                  </Typography>
                                  <Typography variant="caption" color="text.secondary">
                                    {c.department_name ?? t('citizen.unassignedDepartment')}
                                  </Typography>
                                </Box>
                                <Button
                                  component={RouterLink}
                                  to={buildAdminComplaintDetailPath(c.id)}
                                  size="small"
                                  variant="outlined"
                                >
                                  {t('admin.actions.verify')}
                                </Button>
                              </Stack>
                            </CardContent>
                          </Card>
                        ))}
                      </Stack>
                    )}
                  </Stack>
                </CardContent>
              </Card>
            </Grid>
          </Grid>

          {/* Department Workload Summary */}
          <Card>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">
                  {t('admin.dashboard.departmentWorkloadHeading')}
                </Typography>
                <Divider />
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>{t('admin.departments.nameLabel')}</TableCell>
                        <TableCell align="right">{t('admin.metrics.openComplaints')}</TableCell>
                        <TableCell align="right">{t('admin.metrics.overdue')}</TableCell>
                        <TableCell align="right">{t('admin.metrics.activeWorkers')}</TableCell>
                        <TableCell align="right">{t('citizen.statusLabel')}</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {data.department_workload.map((dept) => (
                        <TableRow key={dept.department_id}>
                          <TableCell sx={{ fontWeight: 600 }}>
                            {dept.department_name}
                          </TableCell>
                          <TableCell align="right">{dept.open_complaints}</TableCell>
                          <TableCell align="right">
                            {dept.overdue_complaints > 0 ? (
                              <Chip
                                size="small"
                                color="error"
                                icon={<WarningAmberOutlinedIcon />}
                                label={dept.overdue_complaints}
                              />
                            ) : (
                              0
                            )}
                          </TableCell>
                          <TableCell align="right">{dept.active_workers}</TableCell>
                          <TableCell align="right">
                            <Chip
                              size="small"
                              label={
                                dept.is_active
                                  ? t('portals.active')
                                  : t('portals.inactive')
                              }
                              color={dept.is_active ? 'success' : 'default'}
                              variant="outlined"
                            />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </Stack>
            </CardContent>
          </Card>
        </>
      ) : null}
    </Stack>
  );
}
