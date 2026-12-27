import { useEffect, useState } from 'react';
import WarningAmberOutlinedIcon from '@mui/icons-material/WarningAmberOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { fetchWorkerTasks } from '../api/phase5';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { buildWorkerTaskDetailPath } from '../routes/routePaths';
import type { WorkerTaskSummary } from '../types/phase5';

interface WorkerTasksPageProps {
  defaultMode?: 'active' | 'history';
}

export function WorkerTasksPage({ defaultMode = 'active' }: WorkerTasksPageProps) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<'active' | 'history'>(defaultMode);
  const [tasks, setTasks] = useState<WorkerTaskSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchWorkerTasks(mode === 'history')
      .then((res) => {
        if (active) {
          setTasks(res);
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
  }, [mode]);

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={2}
        sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
      >
        <Box>
          <Typography variant="h4" component="h1">
            {mode === 'history'
              ? t('worker.tasks.historyTitle')
              : t('worker.tasks.activeTitle')}
          </Typography>
          <Typography variant="body1" color="text.secondary">
            {t('worker.tasks.subtitle')}
          </Typography>
        </Box>

        <ToggleButtonGroup
          exclusive
          value={mode}
          size="small"
          onChange={(_e, nextMode) => {
            if (nextMode) {
              setLoading(true);
              setMode(nextMode);
            }
          }}
        >
          <ToggleButton value="active">{t('worker.nav.tasks')}</ToggleButton>
          <ToggleButton value="history">{t('worker.nav.history')}</ToggleButton>
        </ToggleButtonGroup>
      </Stack>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert severity="error">{error}</Alert>
      ) : tasks.length === 0 ? (
        <Alert severity="info">
          {mode === 'history'
            ? t('worker.tasks.emptyHistory')
            : t('worker.tasks.emptyActive')}
        </Alert>
      ) : (
        <Stack spacing={2}>
          {tasks.map((task) => (
            <Card key={task.assignment_id}>
              <CardContent>
                <Stack spacing={1.25}>
                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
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
                      {!task.is_active && (
                        <Chip
                          size="small"
                          variant="outlined"
                          label={t('worker.tasks.closedAssignment')}
                        />
                      )}
                    </Stack>
                  </Stack>

                  <Typography variant="body2" color="text.secondary">
                    {task.category_name} • {task.department_name}
                    {task.address_text ? ` • ${task.address_text}` : ''}
                  </Typography>

                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="caption" color="text.secondary">
                      {t('worker.tasks.assignedOn')}:{' '}
                      {new Date(task.assigned_at).toLocaleString()}
                    </Typography>
                    {task.is_active && (
                      <Button
                        component={RouterLink}
                        to={buildWorkerTaskDetailPath(task.complaint_id)}
                        variant="contained"
                        sx={{ minHeight: 44 }}
                      >
                        {t('worker.tasks.openTask')}
                      </Button>
                    )}
                  </Stack>
                </Stack>
              </CardContent>
            </Card>
          ))}
        </Stack>
      )}
    </Stack>
  );
}
