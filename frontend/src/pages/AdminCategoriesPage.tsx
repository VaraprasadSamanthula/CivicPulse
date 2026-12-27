import { useEffect, useState, type FormEvent } from 'react';
import AddCircleOutlinedIcon from '@mui/icons-material/AddCircleOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  CircularProgress,
  Divider,
  FormControlLabel,
  MenuItem,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { getApiErrorMessage } from '../api/client';
import {
  createAdminCategory,
  fetchAdminCategories,
  fetchAdminDepartments,
  updateAdminCategory,
} from '../api/phase5';
import type { CategoryManageItem, DepartmentManageItem } from '../types/phase5';

export function AdminCategoriesPage() {
  const { t } = useTranslation();
  const [categories, setCategories] = useState<CategoryManageItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [name, setName] = useState('');
  const [nameTe, setNameTe] = useState('');
  const [description, setDescription] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [weight, setWeight] = useState(20);
  const [targetHours, setTargetHours] = useState(72);
  const [requiresPhoto, setRequiresPhoto] = useState(true);
  const [busy, setBusy] = useState(false);

  const reload = async () => {
    try {
      setCategories(await fetchAdminCategories());
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  useEffect(() => {
    let active = true;
    Promise.all([fetchAdminCategories(), fetchAdminDepartments()])
      .then(([cats, depts]) => {
        if (active) {
          setCategories(cats);
          setDepartments(depts.filter((d) => d.is_active));
          const firstActive = depts.find((d) => d.is_active);
          if (firstActive) setDepartmentId(firstActive.id);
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

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      await createAdminCategory({
        name: name.trim(),
        name_te: nameTe.trim() || null,
        description: description.trim(),
        default_department_id: departmentId,
        default_severity_weight: Number(weight),
        target_resolution_hours: Number(targetHours),
        requires_resolution_photo: requiresPhoto,
      });
      setName('');
      setNameTe('');
      setDescription('');
      setSuccess(t('admin.categories.createdSuccess'));
      await reload();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleToggleActive = async (cat: CategoryManageItem) => {
    setError(null);
    try {
      await updateAdminCategory(cat.id, { is_active: !cat.is_active });
      await reload();
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4" component="h1" gutterBottom>
          {t('admin.categories.pageTitle')}
        </Typography>
        <Typography variant="body1" color="text.secondary">
          {t('admin.categories.pageSubtitle')}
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
            <Typography variant="h6">{t('admin.categories.createHeading')}</Typography>
            <Divider />
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
              <TextField
                label={t('admin.categories.nameEnLabel')}
                required
                fullWidth
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <TextField
                label={t('admin.categories.nameTeLabel')}
                fullWidth
                value={nameTe}
                onChange={(e) => setNameTe(e.target.value)}
              />
            </Stack>
            <TextField
              label={t('admin.departments.descriptionLabel')}
              required
              multiline
              minRows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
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
                label={t('admin.categories.severityWeightLabel')}
                type="number"
                fullWidth
                slotProps={{ htmlInput: { min: 0, max: 30 } }}
                value={weight}
                onChange={(e) => setWeight(Number(e.target.value))}
              />
              <TextField
                label={t('admin.categories.targetHoursLabel')}
                type="number"
                fullWidth
                slotProps={{ htmlInput: { min: 1, max: 720 } }}
                value={targetHours}
                onChange={(e) => setTargetHours(Number(e.target.value))}
              />
            </Stack>
            <FormControlLabel
              control={
                <Checkbox
                  checked={requiresPhoto}
                  onChange={(e) => setRequiresPhoto(e.target.checked)}
                />
              }
              label={t('admin.categories.requiresPhotoLabel')}
            />
            <Box>
              <Button
                type="submit"
                variant="contained"
                startIcon={<AddCircleOutlinedIcon />}
                disabled={busy}
              >
                {t('admin.categories.createButton')}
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
          {categories.map((cat) => (
            <Card key={cat.id}>
              <CardContent>
                <Stack
                  direction={{ xs: 'column', sm: 'row' }}
                  spacing={1.5}
                  sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                >
                  <Box>
                    <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                      {cat.name}
                      {cat.name_te ? ` (${cat.name_te})` : ''}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {cat.description}
                    </Typography>
                    <Stack direction="row" spacing={1} useFlexGap sx={{ mt: 1, flexWrap: 'wrap' }}>
                      <Chip
                        size="small"
                        variant="outlined"
                        label={cat.default_department_name ?? '-'}
                      />
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${t('admin.categories.severityWeightLabel')}: ${cat.default_severity_weight}/30`}
                      />
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${t('admin.categories.targetHoursLabel')}: ${cat.target_resolution_hours}h`}
                      />
                    </Stack>
                  </Box>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                    <Typography variant="caption">
                      {cat.is_active ? t('portals.active') : t('portals.inactive')}
                    </Typography>
                    <Switch
                      checked={cat.is_active}
                      onChange={() => void handleToggleActive(cat)}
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
