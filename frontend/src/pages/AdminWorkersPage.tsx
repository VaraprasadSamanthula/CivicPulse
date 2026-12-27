import { useEffect, useState, type FormEvent } from 'react';
import PersonAddOutlinedIcon from '@mui/icons-material/PersonAddOutlined';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  IconButton,
  InputAdornment,
  MenuItem,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { getApiErrorMessage } from '../api/client';
import { PasswordRequirementsChecklist } from '../components/PasswordRequirementsChecklist';
import {
  fetchAdminDepartments,
  fetchAdminWorkers,
  provisionAdminWorker,
  updateAdminWorker,
} from '../api/phase5';
import type { DepartmentManageItem, FieldWorkerManageItem } from '../types/phase5';
import { getPasswordValidationErrorKey } from '../utils/passwordPolicy';

export function AdminWorkersPage() {
  const { t } = useTranslation();
  const [workers, setWorkers] = useState<FieldWorkerManageItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [initialPassword, setInitialPassword] = useState('');
  const [showInitialPassword, setShowInitialPassword] = useState(false);
  const [busy, setBusy] = useState(false);

  const reload = async () => {
    try {
      setWorkers(await fetchAdminWorkers());
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  useEffect(() => {
    let active = true;
    Promise.all([fetchAdminWorkers(), fetchAdminDepartments()])
      .then(([wList, dList]) => {
        if (active) {
          setWorkers(wList);
          const activeDepts = dList.filter((d) => d.is_active);
          setDepartments(activeDepts);
          if (activeDepts.length > 0) setDepartmentId(activeDepts[0].id);
        }
      })
      .catch((err) => {
        if (active) setError(getApiErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleProvision = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    const pwErrorKey = getPasswordValidationErrorKey(initialPassword, 'privileged');
    if (pwErrorKey) {
      setError(t(pwErrorKey));
      return;
    }
    setBusy(true);
    try {
      await provisionAdminWorker({
        full_name: fullName.trim(),
        email: email.trim(),
        department_id: departmentId,
        initial_password: initialPassword,
      });
      setFullName('');
      setEmail('');
      setInitialPassword('');
      setSuccess(t('admin.workers.provisionSuccess'));
      await reload();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleToggleActive = async (worker: FieldWorkerManageItem) => {
    setError(null);
    setSuccess(null);
    try {
      await updateAdminWorker(worker.id, { is_active: !worker.is_active });
      await reload();
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4" component="h1" gutterBottom>
          {t('admin.workers.pageTitle')}
        </Typography>
        <Typography variant="body1" color="text.secondary">
          {t('admin.workers.pageSubtitle')}
        </Typography>
      </Box>

      {error && <Alert severity="error">{error}</Alert>}
      {success && <Alert severity="success">{success}</Alert>}

      <Card>
        <CardContent>
          <Stack
            component="form"
            onSubmit={(e) => void handleProvision(e)}
            spacing={2}
          >
            <Typography variant="h6">{t('admin.workers.provisionHeading')}</Typography>
            <Divider />
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
              <TextField
                label={t('auth.fullNameLabel')}
                required
                fullWidth
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
              <TextField
                label={t('auth.emailLabel')}
                type="email"
                required
                fullWidth
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </Stack>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
              <TextField
                select
                required
                fullWidth
                label={t('citizen.reportForm.routedDepartment')}
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
              >
                {departments.map((d) => (
                  <MenuItem key={d.id} value={d.id}>
                    {d.name}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                label={t('admin.workers.initialPasswordLabel')}
                type={showInitialPassword ? 'text' : 'password'}
                required
                fullWidth
                helperText={t('auth.passwordHelp')}
                value={initialPassword}
                onChange={(e) => setInitialPassword(e.target.value)}
                slotProps={{
                  input: {
                    endAdornment: (
                      <InputAdornment position="end">
                        <IconButton
                          aria-label={
                            showInitialPassword
                              ? t('auth.hidePassword')
                              : t('auth.showPassword')
                          }
                          onClick={() => setShowInitialPassword((prev) => !prev)}
                          edge="end"
                        >
                          {showInitialPassword ? <VisibilityOff /> : <Visibility />}
                        </IconButton>
                      </InputAdornment>
                    ),
                  },
                }}
              />
            </Stack>
            <PasswordRequirementsChecklist password={initialPassword} policy="privileged" />
            <Box>
              <Button
                type="submit"
                variant="contained"
                startIcon={<PersonAddOutlinedIcon />}
                disabled={busy}
              >
                {t('admin.workers.provisionButton')}
              </Button>
            </Box>
          </Stack>
        </CardContent>
      </Card>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
          <CircularProgress />
        </Box>
      ) : (
        <Stack spacing={2}>
          {workers.map((w) => (
            <Card key={w.id}>
              <CardContent>
                <Stack
                  direction={{ xs: 'column', sm: 'row' }}
                  spacing={1.5}
                  sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                >
                  <Box>
                    <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                      {w.full_name}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {w.email} • {w.department_name ?? '-'}
                    </Typography>
                    <Stack direction="row" spacing={1} useFlexGap sx={{ mt: 1, flexWrap: 'wrap' }}>
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${t('admin.workers.activeTasks')}: ${w.active_task_count}`}
                      />
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${t('admin.workers.completedTasks')}: ${w.completed_task_count}`}
                      />
                      {w.must_change_password && (
                        <Chip
                          size="small"
                          color="warning"
                          label={t('admin.workers.passwordChangePending')}
                        />
                      )}
                    </Stack>
                  </Box>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                    <Typography variant="caption">
                      {w.is_active ? t('portals.active') : t('portals.inactive')}
                    </Typography>
                    <Switch
                      checked={w.is_active}
                      onChange={() => void handleToggleActive(w)}
                    />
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
