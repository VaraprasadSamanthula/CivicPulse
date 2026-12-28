import { useCallback, useEffect, useState } from 'react';
import AddCircleOutlinedIcon from '@mui/icons-material/AddCircleOutlined';
import AssignmentTurnedInOutlinedIcon from '@mui/icons-material/AssignmentTurnedInOutlined';
import ExploreOutlinedIcon from '@mui/icons-material/ExploreOutlined';
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted';
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined';
import RefreshIcon from '@mui/icons-material/Refresh';
import SyncOutlinedIcon from '@mui/icons-material/SyncOutlined';
import TaskAltOutlinedIcon from '@mui/icons-material/TaskAltOutlined';
import ThumbUpAltOutlinedIcon from '@mui/icons-material/ThumbUpAltOutlined';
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
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { fetchCitizenDashboard } from '../api/complaints';
import { AccountPasswordDialogButton } from '../components/AccountPasswordDialogButton';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS, buildComplaintDetailPath } from '../routes/routePaths';
import type { CitizenDashboardData } from '../types/complaints';

export function CitizenDashboardPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [data, setData] = useState<CitizenDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [refreshTick, setRefreshTick] = useState(0);

  const handleRetry = useCallback(() => {
    setLoading(true);
    setError(null);
    setRefreshTick((tick) => tick + 1);
  }, []);

  useEffect(() => {
    let active = true;
    fetchCitizenDashboard()
      .then((response) => {
        if (active) {
          setData(response);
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
  }, [refreshTick]);

  const metricCards = data
    ? [
        {
          label: t('citizen.dashboard.totalMetric'),
          value: data.total_complaints,
          icon: <AssignmentTurnedInOutlinedIcon color="primary" />,
        },
        {
          label: t('citizen.dashboard.pendingMetric'),
          value: data.pending_complaints,
          icon: <PendingActionsOutlinedIcon color="warning" />,
        },
        {
          label: t('citizen.dashboard.inProgressMetric'),
          value: data.in_progress_complaints,
          icon: <SyncOutlinedIcon color="secondary" />,
        },
        {
          label: t('citizen.dashboard.resolvedMetric'),
          value: data.resolved_complaints,
          icon: <TaskAltOutlinedIcon color="success" />,
        },
        {
          label: t('citizen.dashboard.supportedMetric'),
          value: data.supported_complaints_count,
          icon: <ThumbUpAltOutlinedIcon color="primary" />,
        },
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
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                <Chip
                  size="small"
                  color="primary"
                  variant="outlined"
                  label={t('portals.citizen.title')}
                />
                <Chip size="small" label={user?.email} variant="outlined" />
              </Stack>
              <Typography variant="h4" component="h1">
                {t('citizen.dashboard.welcome', { name: user?.full_name ?? '' })}
              </Typography>
              <Typography variant="body1" color="text.secondary">
                {t('citizen.dashboard.subtitle')}
              </Typography>
            </Stack>

            <Stack
              direction={{ xs: 'column', sm: 'row' }}
              spacing={1.5}
              sx={{ alignItems: { sm: 'center' }, flexShrink: 0 }}
            >
              <AccountPasswordDialogButton />
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.CITIZEN_REPORT}
                variant="contained"
                size="large"
                startIcon={<AddCircleOutlinedIcon />}
                sx={{ minHeight: 48, flexShrink: 0 }}
              >
                {t('citizen.nav.reportIssue')}
              </Button>
            </Stack>
          </Stack>
        </CardContent>
      </Card>

      {/* Quick Actions */}
      <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: 'wrap' }}>
        <Button
          component={RouterLink}
          to={ROUTE_PATHS.CITIZEN_COMPLAINTS}
          variant="outlined"
          startIcon={<FormatListBulletedIcon />}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.nav.myIssues')}
        </Button>
        <Button
          component={RouterLink}
          to={ROUTE_PATHS.CITIZEN_NEARBY}
          variant="outlined"
          startIcon={<ExploreOutlinedIcon />}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.nav.nearbyIssues')}
        </Button>
        <Button
          component={RouterLink}
          to={ROUTE_PATHS.CITIZEN_SUPPORTED}
          variant="outlined"
          startIcon={<ThumbUpAltOutlinedIcon />}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.nav.supportedIssues')}
        </Button>
      </Stack>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              startIcon={<RefreshIcon />}
              onClick={handleRetry}
            >
              {t('status.retry')}
            </Button>
          }
        >
          {error}
        </Alert>
      ) : data ? (
        <>
          <Grid container spacing={2}>
            {metricCards.map((card) => (
              <Grid key={card.label} size={{ xs: 6, sm: 4, md: 2.4 }}>
                <Card sx={{ height: '100%' }}>
                  <CardContent>
                    <Stack spacing={1}>
                      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                        {card.icon}
                        <Typography variant="h4" component="p">
                          {card.value}
                        </Typography>
                      </Stack>
                      <Typography variant="body2" color="text.secondary">
                        {card.label}
                      </Typography>
                    </Stack>
                  </CardContent>
                </Card>
              </Grid>
            ))}
          </Grid>

          <Grid container spacing={3}>
            <Grid size={{ xs: 12, lg: 7 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
                  <Stack spacing={2}>
                    <Stack
                      direction="row"
                      sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                    >
                      <Typography variant="h6">
                        {t('citizen.dashboard.recentComplaintsHeading')}
                      </Typography>
                      <Button
                        component={RouterLink}
                        to={ROUTE_PATHS.CITIZEN_COMPLAINTS}
                        size="small"
                      >
                        {t('citizen.dashboard.viewAll')}
                      </Button>
                    </Stack>
                    <Divider />

                    {data.recent_complaints.length === 0 ? (
                      <Alert severity="info">
                        {t('citizen.dashboard.emptyComplaints')}
                      </Alert>
                    ) : (
                      <Stack spacing={1.5}>
                        {data.recent_complaints.map((item) => (
                          <Card key={item.id} variant="outlined">
                            <CardContent sx={{ py: 1.75, '&:last-child': { pb: 1.75 } }}>
                              <Stack spacing={1}>
                                <Stack
                                  direction={{ xs: 'column', sm: 'row' }}
                                  spacing={1}
                                  sx={{
                                    justifyContent: 'space-between',
                                    alignItems: { sm: 'center' },
                                  }}
                                >
                                  <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                                    {item.reference_code} • {item.title}
                                  </Typography>
                                  <ComplaintStatusChip status={item.status} />
                                </Stack>

                                <Stack
                                  direction="row"
                                  spacing={1.5}
                                  sx={{
                                    justifyContent: 'space-between',
                                    alignItems: 'center',
                                    flexWrap: 'wrap',
                                  }}
                                >
                                  <Typography variant="caption" color="text.secondary">
                                    {item.category_name}
                                    {item.department_name ? ` • ${item.department_name}` : ''}
                                  </Typography>
                                  <Button
                                    component={RouterLink}
                                    to={buildComplaintDetailPath(item.id)}
                                    size="small"
                                  >
                                    {t('citizen.dashboard.trackDetails')}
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

            <Grid size={{ xs: 12, lg: 5 }}>
              <Card sx={{ height: '100%' }}>
                <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
                  <Stack spacing={2}>
                    <Typography variant="h6">
                      {t('citizen.dashboard.recentUpdatesHeading')}
                    </Typography>
                    <Divider />
                    {data.recent_updates.length === 0 ? (
                      <Alert severity="info">
                        {t('citizen.dashboard.emptyUpdates')}
                      </Alert>
                    ) : (
                      <Stack spacing={1.5}>
                        {data.recent_updates.map((upd, idx) => (
                          <Box
                            key={`${upd.complaint_id}-${upd.created_at}-${idx}`}
                            sx={{
                              p: 1.5,
                              borderRadius: 1.5,
                              border: '1px solid',
                              borderColor: 'divider',
                            }}
                          >
                            <Stack spacing={0.75}>
                              <Stack
                                direction="row"
                                spacing={1}
                                sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                              >
                                <Typography variant="caption" sx={{ fontWeight: 700 }}>
                                  {upd.reference_code}
                                </Typography>
                                <ComplaintStatusChip status={upd.new_status} />
                              </Stack>
                              <Typography variant="body2" noWrap>
                                {upd.complaint_title}
                              </Typography>
                              {upd.remarks && (
                                <Typography variant="caption" color="text.secondary">
                                  {upd.remarks}
                                </Typography>
                              )}
                              <Typography variant="caption" color="text.secondary">
                                {new Date(upd.created_at).toLocaleString()}
                              </Typography>
                            </Stack>
                          </Box>
                        ))}
                      </Stack>
                    )}
                  </Stack>
                </CardContent>
              </Card>
            </Grid>
          </Grid>
        </>
      ) : null}
    </Stack>
  );
}
