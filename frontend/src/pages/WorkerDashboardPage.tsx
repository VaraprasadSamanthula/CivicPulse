import { useEffect, useState } from 'react';
import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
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
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { fetchWorkerDashboard } from '../api/phase5';
import { AccountPasswordDialogButton } from '../components/AccountPasswordDialogButton';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { PasswordRotationPrompt } from '../components/PasswordRotationPrompt';
import { useAuth } from '../hooks/useAuth';
import { ROUTE_PATHS, buildWorkerTaskDetailPath } from '../routes/routePaths';
import type { WorkerDashboardData } from '../types/phase5';

export function WorkerDashboardPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [data, setData] = useState<WorkerDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchWorkerDashboard()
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
        { label: t('worker.metrics.assigned'), value: data.assigned_complaints },
        { label: t('worker.metrics.pending'), value: data.pending_tasks },
        { label: t('worker.metrics.inProgress'), value: data.in_progress_tasks },
        {
          label: t('worker.metrics.awaitingVerification'),
          value: data.awaiting_verification_tasks,
        },
        { label: t('worker.metrics.completed'), value: data.completed_tasks },
        { label: t('worker.metrics.overdue'), value: data.overdue_tasks },
      ]
    : [];

  return (
    <Stack spacing={3}>
      <Card>
        <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
          <Stack
            direction={{ xs: 'column', sm: 'row' }}
            spacing={2}
            sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
          >
            <Stack spacing={1}>
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                <Chip
                  size="small"
                  color="primary"
                  variant="outlined"
                  label={t('portals.field_worker.title')}
                />
                {data?.department_name && (
                  <Chip size="small" variant="outlined" label={data.department_name} />
                )}
                {user?.email && <Chip size="small" variant="outlined" label={user.email} />}
              </Stack>
              <Typography variant="h4" component="h1">
                {t('worker.dashboard.welcome', { name: user?.full_name ?? '' })}
              </Typography>
              <Typography variant="body1" color="text.secondary">
                {t('worker.dashboard.subtitle')}
              </Typography>
            </Stack>

            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ flexWrap: 'wrap' }}>
              {!user?.must_change_password && <AccountPasswordDialogButton />}
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.WORKER_TASKS}
                variant="contained"
                startIcon={<AssignmentOutlinedIcon />}
                sx={{ minHeight: 46 }}
              >
                {t('worker.nav.tasks')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.WORKER_HISTORY}
                variant="outlined"
                startIcon={<HistoryOutlinedIcon />}
                sx={{ minHeight: 46 }}
              >
                {t('worker.nav.history')}
              </Button>
            </Stack>
          </Stack>
        </CardContent>
      </Card>

      <PasswordRotationPrompt />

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
              <Grid key={item.label} size={{ xs: 6, sm: 4, md: 2 }}>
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

          <Card>
            <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
              <Stack spacing={2}>
                <Typography variant="h6">{t('worker.dashboard.activeQueue')}</Typography>
                <Divider />
                {data.active_tasks.length === 0 ? (
                  <Alert severity="info">{t('worker.tasks.emptyActive')}</Alert>
                ) : (
                  <Stack spacing={1.5}>
                    {data.active_tasks.map((task) => (
                      <Card key={task.assignment_id} variant="outlined">
                        <CardContent>
                          <Stack spacing={1.25}>
                            <Stack
                              direction={{ xs: 'column', sm: 'row' }}
                              spacing={1}
                              sx={{
                                justifyContent: 'space-between',
                                alignItems: { sm: 'center' },
                              }}
                            >
                              <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                                {task.reference_code} • {task.title}
                              </Typography>
                              <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                                <ComplaintStatusChip status={task.status} />
                                <Chip
                                  size="small"
                                  variant="outlined"
                                  label={t(`priority.${task.priority}`, task.priority)}
                                />
                                {task.is_overdue && (
                                  <Chip
                                    size="small"
                                    color="error"
                                    icon={<WarningAmberOutlinedIcon />}
                                    label={t('citizen.detail.overdueBadge')}
                                  />
                                )}
                              </Stack>
                            </Stack>

                            <Typography variant="body2" color="text.secondary">
                              {task.category_name}
                              {task.address_text ? ` • ${task.address_text}` : ''}
                            </Typography>

                            {task.notes && (
                              <Alert severity="info" sx={{ py: 0.5 }}>
                                <strong>{t('worker.tasks.instructionsLabel')}:</strong>{' '}
                                {task.notes}
                              </Alert>
                            )}

                            <Stack
                              direction={{ xs: 'column', sm: 'row' }}
                              spacing={1}
                              sx={{
                                justifyContent: 'space-between',
                                alignItems: { sm: 'center' },
                              }}
                            >
                              <Typography variant="caption" color="text.secondary">
                                {task.due_at
                                  ? `${t('citizen.detail.targetDueLabel')}: ${new Date(task.due_at).toLocaleString()}`
                                  : ''}
                              </Typography>
                              <Button
                                component={RouterLink}
                                to={buildWorkerTaskDetailPath(task.complaint_id)}
                                variant="contained"
                                size="medium"
                                sx={{ minHeight: 44 }}
                              >
                                {t('worker.tasks.openTask')}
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
        </>
      ) : null}
    </Stack>
  );
}
