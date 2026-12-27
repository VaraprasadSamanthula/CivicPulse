import { useEffect, useState, type FormEvent } from 'react';
import AddCircleOutlinedIcon from '@mui/icons-material/AddCircleOutlined';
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
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { getApiErrorMessage } from '../api/client';
import {
  createAdminDepartment,
  fetchAdminDepartments,
  updateAdminDepartment,
} from '../api/phase5';
import type { DepartmentManageItem } from '../types/phase5';

export function AdminDepartmentsPage() {
  const { t } = useTranslation();
  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [busy, setBusy] = useState(false);

  const reload = async () => {
    try {
      setDepartments(await fetchAdminDepartments());
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  useEffect(() => {
    let active = true;
    fetchAdminDepartments()
      .then((res) => {
        if (active) setDepartments(res);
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

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      await createAdminDepartment({ name: name.trim(), description: description.trim() });
      setName('');
      setDescription('');
      setSuccess(t('admin.departments.createdSuccess'));
      await reload();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleToggleActive = async (dept: DepartmentManageItem) => {
    setError(null);
    setSuccess(null);
    try {
      await updateAdminDepartment(dept.id, { is_active: !dept.is_active });
      await reload();
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4" component="h1" gutterBottom>
          {t('admin.departments.pageTitle')}
        </Typography>
        <Typography variant="body1" color="text.secondary">
          {t('admin.departments.pageSubtitle')}
        </Typography>
      </Box>

      {error && <Alert severity="error">{error}</Alert>}
      {success && <Alert severity="success">{success}</Alert>}

      <Card>
        <CardContent>
          <Stack
            component="form"
            onSubmit={(e) => void handleCreate(e)}
            spacing={2}
          >
            <Typography variant="h6">{t('admin.departments.createHeading')}</Typography>
            <Divider />
            <TextField
              label={t('admin.departments.nameLabel')}
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              fullWidth
            />
            <TextField
              label={t('admin.departments.descriptionLabel')}
              required
              multiline
              minRows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              fullWidth
            />
            <Box>
              <Button
                type="submit"
                variant="contained"
                startIcon={<AddCircleOutlinedIcon />}
                disabled={busy}
              >
                {t('admin.departments.createButton')}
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
          {departments.map((dept) => (
            <Card key={dept.id}>
              <CardContent>
                <Stack
                  direction={{ xs: 'column', sm: 'row' }}
                  spacing={1.5}
                  sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                >
                  <Box>
                    <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                      {dept.name}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {dept.description}
                    </Typography>
                    <Stack direction="row" spacing={1} sx={{ mt: 1, flexWrap: 'wrap' }}>
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${t('admin.metrics.activeWorkers')}: ${dept.active_workers_count}`}
                      />
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${t('admin.metrics.openComplaints')}: ${dept.open_complaints_count}`}
                      />
                    </Stack>
                  </Box>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                    <Typography variant="caption">
                      {dept.is_active ? t('portals.active') : t('portals.inactive')}
                    </Typography>
                    <Switch
                      checked={dept.is_active}
                      onChange={() => void handleToggleActive(dept)}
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
