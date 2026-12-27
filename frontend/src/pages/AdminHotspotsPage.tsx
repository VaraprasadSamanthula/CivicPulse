import { useCallback, useEffect, useState } from 'react';
import BarChartOutlinedIcon from '@mui/icons-material/BarChartOutlined';
import RefreshIcon from '@mui/icons-material/Refresh';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControl,
  Grid,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { fetchHotspotAnalytics, type HotspotQueryParams } from '../api/analytics';
import { getApiErrorMessage } from '../api/client';
import { fetchAdminCategories, fetchAdminDepartments } from '../api/phase5';
import { HotspotMap } from '../components/HotspotMap';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { HotspotAnalyticsData, HotspotStatusScope } from '../types/analytics';
import type { CategoryManageItem, DepartmentManageItem } from '../types/phase5';

function defaultRange(): { from: string; to: string } {
  const now = new Date();
  const to = now.toISOString().slice(0, 10);
  const fromDate = new Date(now.getTime() - 29 * 86_400_000);
  return { from: fromDate.toISOString().slice(0, 10), to };
}

export function AdminHotspotsPage() {
  const { t, i18n } = useTranslation();
  const initialRange = defaultRange();

  const [dateFrom, setDateFrom] = useState(initialRange.from);
  const [dateTo, setDateTo] = useState(initialRange.to);
  const [statusScope, setStatusScope] = useState<HotspotStatusScope>('all');
  const [gridMeters, setGridMeters] = useState<number>(500);
  const [departmentId, setDepartmentId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [useMetroBbox, setUseMetroBbox] = useState(false);

  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [categories, setCategories] = useState<CategoryManageItem[]>([]);

  const [data, setData] = useState<HotspotAnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetchAdminDepartments(), fetchAdminCategories()])
      .then(([depts, cats]) => {
        setDepartments(depts);
        setCategories(cats);
      })
      .catch(() => {
        // Ignore dropdown load failure
      });
  }, []);

  const loadHotspots = useCallback(
    async (overrides?: Partial<HotspotQueryParams> & { metroBbox?: boolean }) => {
      setLoading(true);
      setError(null);
      const applyBbox = overrides?.metroBbox ?? useMetroBbox;
      const query: HotspotQueryParams = {
        date_from: overrides?.date_from ?? dateFrom,
        date_to: overrides?.date_to ?? dateTo,
        status_scope: overrides?.status_scope ?? statusScope,
        grid_size_meters: overrides?.grid_size_meters ?? gridMeters,
        department_id: (overrides?.department_id ?? departmentId) || undefined,
        category_id: (overrides?.category_id ?? categoryId) || undefined,
      };
      if (applyBbox) {
        query.min_lat = 17.2;
        query.max_lat = 17.6;
        query.min_lon = 78.25;
        query.max_lon = 78.65;
      }
      try {
        const res = await fetchHotspotAnalytics(query);
        setData(res);
      } catch (err) {
        setError(getApiErrorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [categoryId, dateFrom, dateTo, departmentId, gridMeters, statusScope, useMetroBbox],
  );

  useEffect(() => {
    let active = true;
    fetchHotspotAnalytics({
      date_from: initialRange.from,
      date_to: initialRange.to,
      status_scope: 'all',
      grid_size_meters: 500,
    })
      .then((res) => {
        if (!active) return;
        setData(res);
        setError(null);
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
  }, [initialRange.from, initialRange.to]);

  const handleClear = () => {
    const reset = defaultRange();
    setDateFrom(reset.from);
    setDateTo(reset.to);
    setStatusScope('all');
    setGridMeters(500);
    setDepartmentId('');
    setCategoryId('');
    setUseMetroBbox(false);
    void loadHotspots({
      date_from: reset.from,
      date_to: reset.to,
      status_scope: 'all',
      grid_size_meters: 500,
      department_id: '',
      category_id: '',
      metroBbox: false,
    });
  };

  return (
    <Stack spacing={3}>
      <Card>
        <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
          <Stack
            direction={{ xs: 'column', md: 'row' }}
            spacing={2}
            sx={{ justifyContent: 'space-between', alignItems: { md: 'center' } }}
          >
            <Stack spacing={0.5}>
              <Typography variant="h4" component="h1">
                {t('admin.hotspots.pageTitle')}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t('admin.hotspots.pageSubtitle')}
              </Typography>
              {data && (
                <Typography variant="caption" color="text.secondary">
                  {t('admin.analytics.lastUpdated', {
                    time: new Date(data.generated_at).toLocaleString(),
                  })}
                </Typography>
              )}
            </Stack>
            <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_ANALYTICS}
                variant="outlined"
                startIcon={<BarChartOutlinedIcon />}
              >
                {t('admin.hotspots.backToAnalytics')}
              </Button>
              <Button
                variant="outlined"
                startIcon={<RefreshIcon />}
                onClick={() => void loadHotspots()}
                disabled={loading}
              >
                {t('common.refresh')}
              </Button>
            </Stack>
          </Stack>
        </CardContent>
      </Card>

      <Card>
        <CardContent>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, sm: 6, md: 2.2 }}>
              <TextField
                fullWidth
                size="small"
                type="date"
                label={t('admin.analytics.filters.dateFrom')}
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                slotProps={{ inputLabel: { shrink: true } }}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 6, md: 2.2 }}>
              <TextField
                fullWidth
                size="small"
                type="date"
                label={t('admin.analytics.filters.dateTo')}
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                slotProps={{ inputLabel: { shrink: true } }}
              />
            </Grid>
            <Grid size={{ xs: 12, sm: 4, md: 2 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="hotspot-scope-label">
                  {t('admin.hotspots.statusScope')}
                </InputLabel>
                <Select
                  labelId="hotspot-scope-label"
                  label={t('admin.hotspots.statusScope')}
                  value={statusScope}
                  onChange={(e) => setStatusScope(e.target.value as HotspotStatusScope)}
                >
                  <MenuItem value="all">{t('admin.hotspots.scopeAll')}</MenuItem>
                  <MenuItem value="active">{t('admin.hotspots.scopeActive')}</MenuItem>
                  <MenuItem value="resolved">{t('admin.hotspots.scopeResolved')}</MenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid size={{ xs: 12, sm: 4, md: 1.8 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="hotspot-grid-label">
                  {t('admin.hotspots.gridSize')}
                </InputLabel>
                <Select
                  labelId="hotspot-grid-label"
                  label={t('admin.hotspots.gridSize')}
                  value={String(gridMeters)}
                  onChange={(e) => setGridMeters(Number(e.target.value))}
                >
                  {[250, 500, 1000, 2000].map((m) => (
                    <MenuItem key={m} value={String(m)}>
                      {t('admin.hotspots.gridMeters', { meters: m })}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
            <Grid size={{ xs: 12, sm: 4, md: 1.9 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="hotspot-dept-label">
                  {t('admin.analytics.filters.department')}
                </InputLabel>
                <Select
                  labelId="hotspot-dept-label"
                  label={t('admin.analytics.filters.department')}
                  value={departmentId}
                  onChange={(e) => setDepartmentId(e.target.value)}
                >
                  <MenuItem value="">{t('admin.complaints.allDepartments')}</MenuItem>
                  {departments.map((d) => (
                    <MenuItem key={d.id} value={d.id}>
                      {d.name}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
            <Grid size={{ xs: 12, sm: 4, md: 1.9 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="hotspot-cat-label">
                  {t('admin.analytics.filters.category')}
                </InputLabel>
                <Select
                  labelId="hotspot-cat-label"
                  label={t('admin.analytics.filters.category')}
                  value={categoryId}
                  onChange={(e) => setCategoryId(e.target.value)}
                >
                  <MenuItem value="">{t('citizen.filters.allCategories')}</MenuItem>
                  {categories.map((c) => (
                    <MenuItem key={c.id} value={c.id}>
                      {i18n.language === 'te' && c.name_te ? c.name_te : c.name}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Grid>
            <Grid size={{ xs: 12 }}>
              <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: 'wrap' }}>
                <Button variant="contained" onClick={() => void loadHotspots()} disabled={loading}>
                  {t('admin.analytics.filters.apply')}
                </Button>
                <Button
                  variant={useMetroBbox ? 'contained' : 'outlined'}
                  color="secondary"
                  onClick={() => {
                    const next = !useMetroBbox;
                    setUseMetroBbox(next);
                    void loadHotspots({ metroBbox: next });
                  }}
                  disabled={loading}
                >
                  {useMetroBbox ? t('admin.hotspots.bboxClear') : t('admin.hotspots.bboxEnable')}
                </Button>
                <Button variant="text" onClick={handleClear} disabled={loading}>
                  {t('admin.analytics.filters.clear')}
                </Button>
              </Stack>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert severity="error">{error}</Alert>
      ) : data ? (
        <>
          <Alert severity={data.privacy_suppressed ? 'warning' : 'info'}>
            {data.suppressed_notice ||
              t('admin.hotspots.minClusterNotice', {
                min: data.min_cluster_size,
                suppressed: data.suppressed_cluster_count,
              })}
          </Alert>

          {data.summary && (
            <Grid container spacing={2}>
              {[
                { label: t('admin.metrics.total'), value: data.summary.total_complaints },
                { label: t('admin.analytics.overview.active'), value: data.summary.active_complaints },
                { label: t('admin.metrics.resolved'), value: data.summary.resolved_complaints },
                { label: t('admin.metrics.overdue'), value: data.summary.overdue_complaints },
              ].map((s) => (
                <Grid key={s.label} size={{ xs: 6, sm: 3 }}>
                  <Card>
                    <CardContent>
                      <Typography variant="caption" color="text.secondary">
                        {s.label}
                      </Typography>
                      <Typography variant="h5" sx={{ fontWeight: 700, mt: 0.5 }}>
                        {s.value}
                      </Typography>
                    </CardContent>
                  </Card>
                </Grid>
              ))}
            </Grid>
          )}

          <Card>
            <CardContent>
              <Stack spacing={2}>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
                  <Typography variant="h6">{t('admin.hotspots.tableHeading')}</Typography>
                  <Chip
                    size="small"
                    variant="outlined"
                    label={t('admin.hotspots.suppressedCount', {
                      count: data.suppressed_cluster_count,
                    })}
                  />
                </Stack>
                <HotspotMap clusters={data.clusters} statusScope={data.status_scope} />
                {data.clusters.length === 0 ? (
                  <Alert severity="info">
                    {t('admin.hotspots.emptyClusters', { min: data.min_cluster_size })}
                  </Alert>
                ) : (
                  <TableContainer>
                    <Table size="small">
                      <TableHead>
                        <TableRow>
                          <TableCell>ID</TableCell>
                          <TableCell>{t('admin.hotspots.centroidLabel')}</TableCell>
                          <TableCell>{t('admin.hotspots.dominantCategory')}</TableCell>
                          <TableCell align="right">{t('admin.metrics.total')}</TableCell>
                          <TableCell align="right">{t('admin.analytics.overview.active')}</TableCell>
                          <TableCell align="right">{t('admin.metrics.resolved')}</TableCell>
                          <TableCell align="right">{t('admin.metrics.overdue')}</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {data.clusters.map((cluster) => (
                          <TableRow key={cluster.cluster_id}>
                            <TableCell>{cluster.cluster_id}</TableCell>
                            <TableCell>
                              {cluster.centroid_latitude.toFixed(3)},{' '}
                              {cluster.centroid_longitude.toFixed(3)}
                            </TableCell>
                            <TableCell>{cluster.dominant_category_name ?? '-'}</TableCell>
                            <TableCell align="right">{cluster.complaint_count}</TableCell>
                            <TableCell align="right">{cluster.active_count}</TableCell>
                            <TableCell align="right">{cluster.resolved_count}</TableCell>
                            <TableCell align="right">{cluster.overdue_count}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </Stack>
            </CardContent>
          </Card>

          {data.summary && data.summary.category_distribution.length > 0 && (
            <Card>
              <CardContent>
                <Typography variant="h6" sx={{ mb: 1.5 }}>
                  {t('admin.hotspots.categoryBreakdownHeading', { min: data.min_cluster_size })}
                </Typography>
                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                  {data.summary.category_distribution.map((cat) => (
                    <Chip
                      key={cat.category_id}
                      label={`${cat.category_name}: ${cat.complaint_count}`}
                      variant="outlined"
                    />
                  ))}
                </Stack>
              </CardContent>
            </Card>
          )}
        </>
      ) : null}
    </Stack>
  );
}
