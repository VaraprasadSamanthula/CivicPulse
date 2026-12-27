import { useCallback, useEffect, useState } from 'react';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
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
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import {
  fetchAnalyticsOverview,
  fetchAnalyticsTrends,
  fetchCategoryAnalytics,
  fetchDepartmentAnalytics,
  fetchFeedbackAnalytics,
  fetchSlaAnalytics,
  fetchWorkerAnalytics,
} from '../api/analytics';
import { getApiErrorMessage } from '../api/client';
import { fetchAdminCategories, fetchAdminDepartments } from '../api/phase5';
import { ROUTE_PATHS } from '../routes/routePaths';
import type {
  AnalyticsGranularity,
  AnalyticsOverviewData,
  AnalyticsTrendsData,
  CategoryAnalyticsData,
  DepartmentAnalyticsData,
  FeedbackAnalyticsData,
  SlaAnalyticsData,
  WorkerAnalyticsData,
} from '../types/analytics';
import type { CategoryManageItem, DepartmentManageItem } from '../types/phase5';

function defaultDateRange(): { from: string; to: string } {
  const now = new Date();
  const to = now.toISOString().slice(0, 10);
  const fromDate = new Date(now.getTime() - 29 * 86_400_000);
  return { from: fromDate.toISOString().slice(0, 10), to };
}

export function AdminAnalyticsPage() {
  const { t, i18n } = useTranslation();
  const initialRange = defaultDateRange();

  const [dateFrom, setDateFrom] = useState(initialRange.from);
  const [dateTo, setDateTo] = useState(initialRange.to);
  const [granularity, setGranularity] = useState<AnalyticsGranularity>('day');
  const [departmentId, setDepartmentId] = useState('');
  const [categoryId, setCategoryId] = useState('');

  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [categories, setCategories] = useState<CategoryManageItem[]>([]);

  const [overview, setOverview] = useState<AnalyticsOverviewData | null>(null);
  const [trends, setTrends] = useState<AnalyticsTrendsData | null>(null);
  const [deptStats, setDeptStats] = useState<DepartmentAnalyticsData | null>(null);
  const [catStats, setCatStats] = useState<CategoryAnalyticsData | null>(null);
  const [slaStats, setSlaStats] = useState<SlaAnalyticsData | null>(null);
  const [feedbackStats, setFeedbackStats] = useState<FeedbackAnalyticsData | null>(null);
  const [workerStats, setWorkerStats] = useState<WorkerAnalyticsData | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetchAdminDepartments(), fetchAdminCategories()])
      .then(([depts, cats]) => {
        setDepartments(depts);
        setCategories(cats);
      })
      .catch(() => {
        // Filter dropdown metadata failure is handled safely via empty lists
      });
  }, []);

  const loadAnalytics = useCallback(
    async (opts?: {
      date_from?: string;
      date_to?: string;
      granularity?: AnalyticsGranularity;
      department_id?: string;
      category_id?: string;
    }) => {
      setLoading(true);
      setError(null);
      const query = {
        date_from: opts?.date_from ?? dateFrom,
        date_to: opts?.date_to ?? dateTo,
        granularity: opts?.granularity ?? granularity,
        department_id: (opts?.department_id ?? departmentId) || undefined,
        category_id: (opts?.category_id ?? categoryId) || undefined,
      };
      try {
        const [ov, tr, dp, ct, sl, fb, wk] = await Promise.all([
          fetchAnalyticsOverview(query),
          fetchAnalyticsTrends(query),
          fetchDepartmentAnalytics(query),
          fetchCategoryAnalytics(query),
          fetchSlaAnalytics(query),
          fetchFeedbackAnalytics(query),
          fetchWorkerAnalytics(query),
        ]);
        setOverview(ov);
        setTrends(tr);
        setDeptStats(dp);
        setCatStats(ct);
        setSlaStats(sl);
        setFeedbackStats(fb);
        setWorkerStats(wk);
      } catch (err) {
        setError(getApiErrorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [categoryId, dateFrom, dateTo, departmentId, granularity],
  );

  useEffect(() => {
    let active = true;
    const initialQuery = {
      date_from: initialRange.from,
      date_to: initialRange.to,
      granularity: 'day' as const,
    };
    Promise.all([
      fetchAnalyticsOverview(initialQuery),
      fetchAnalyticsTrends(initialQuery),
      fetchDepartmentAnalytics(initialQuery),
      fetchCategoryAnalytics(initialQuery),
      fetchSlaAnalytics(initialQuery),
      fetchFeedbackAnalytics(initialQuery),
      fetchWorkerAnalytics(initialQuery),
    ])
      .then(([ov, tr, dp, ct, sl, fb, wk]) => {
        if (!active) return;
        setOverview(ov);
        setTrends(tr);
        setDeptStats(dp);
        setCatStats(ct);
        setSlaStats(sl);
        setFeedbackStats(fb);
        setWorkerStats(wk);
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

  const handleClearFilters = () => {
    const reset = defaultDateRange();
    setDateFrom(reset.from);
    setDateTo(reset.to);
    setGranularity('day');
    setDepartmentId('');
    setCategoryId('');
    void loadAnalytics({
      date_from: reset.from,
      date_to: reset.to,
      granularity: 'day',
      department_id: '',
      category_id: '',
    });
  };

  const slaBarData = slaStats
    ? [
        { name: t('admin.analytics.sla.onTime'), count: slaStats.on_time_resolved_count },
        { name: t('admin.analytics.sla.late'), count: slaStats.late_resolved_count },
        { name: t('admin.analytics.sla.missingDue'), count: slaStats.missing_due_date_count },
        {
          name: t('admin.analytics.sla.overdueNow'),
          count: slaStats.currently_overdue_active_count,
        },
      ]
    : [];

  const categoryChartData =
    catStats?.items.map((item) => ({
      name:
        i18n.language === 'te' && item.category_name_te
          ? item.category_name_te
          : item.category_name,
      active: item.active_complaints,
      resolved: item.resolved_complaints,
      overdue: item.overdue_complaints,
    })) ?? [];

  const deptChartData =
    deptStats?.items.map((item) => ({
      name: item.department_name,
      active: item.active_workload,
      completed: item.completed_complaints,
      overdue: item.overdue_complaints,
    })) ?? [];

  const feedbackBarData =
    feedbackStats?.rating_distribution.map((b) => ({
      label: t('admin.analytics.feedback.starLabel', { star: b.rating }),
      count: b.count,
    })) ?? [];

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
                {t('admin.analytics.pageTitle')}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {t('admin.analytics.pageSubtitle')}
              </Typography>
              {overview && (
                <Typography variant="caption" color="text.secondary">
                  {t('admin.analytics.lastUpdated', {
                    time: new Date(overview.generated_at).toLocaleString(),
                  })}
                </Typography>
              )}
            </Stack>
            <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.ADMIN_ANALYTICS_HOTSPOTS}
                variant="contained"
                startIcon={<MapOutlinedIcon />}
              >
                {t('admin.analytics.openHotspots')}
              </Button>
              <Button
                variant="outlined"
                startIcon={<RefreshIcon />}
                onClick={() => void loadAnalytics()}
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
          <Grid container spacing={2} sx={{ alignItems: 'center' }}>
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
                <InputLabel id="analytics-granularity-label">
                  {t('admin.analytics.filters.granularity')}
                </InputLabel>
                <Select
                  labelId="analytics-granularity-label"
                  label={t('admin.analytics.filters.granularity')}
                  value={granularity}
                  onChange={(e) => setGranularity(e.target.value as AnalyticsGranularity)}
                >
                  <MenuItem value="day">{t('admin.analytics.filters.day')}</MenuItem>
                  <MenuItem value="week">{t('admin.analytics.filters.week')}</MenuItem>
                  <MenuItem value="month">{t('admin.analytics.filters.month')}</MenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid size={{ xs: 12, sm: 4, md: 2.8 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="analytics-dept-label">
                  {t('admin.analytics.filters.department')}
                </InputLabel>
                <Select
                  labelId="analytics-dept-label"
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
            <Grid size={{ xs: 12, sm: 4, md: 2.8 }}>
              <FormControl fullWidth size="small">
                <InputLabel id="analytics-cat-label">
                  {t('admin.analytics.filters.category')}
                </InputLabel>
                <Select
                  labelId="analytics-cat-label"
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
                <Button variant="contained" onClick={() => void loadAnalytics()} disabled={loading}>
                  {t('admin.analytics.filters.apply')}
                </Button>
                <Button variant="text" onClick={handleClearFilters} disabled={loading}>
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
      ) : (
        <>
          {overview && (
            <Card>
              <CardContent>
                <Stack spacing={2}>
                  <Typography variant="h6">{t('admin.analytics.overview.heading')}</Typography>
                  <Grid container spacing={2}>
                    {[
                      { label: t('admin.analytics.overview.allTimeTotal'), value: overview.total_complaints },
                      { label: t('admin.analytics.overview.periodTotal'), value: overview.period_complaints },
                      { label: t('admin.analytics.overview.active'), value: overview.active_count },
                      {
                        label: t('admin.analytics.overview.resolvedClosed'),
                        value: overview.resolved_count + overview.closed_count,
                      },
                      { label: t('admin.analytics.overview.reopened'), value: overview.reopened_count },
                      { label: t('admin.analytics.overview.overdueActive'), value: overview.overdue_active_count },
                      {
                        label: t('admin.analytics.overview.resolutionRate'),
                        value:
                          overview.resolution_rate_percent !== null
                            ? `${overview.resolution_rate_percent}%`
                            : t('admin.analytics.sla.unavailable'),
                      },
                      {
                        label: t('admin.analytics.overview.excluded'),
                        value: overview.excluded_from_resolution_count,
                      },
                    ].map((card) => (
                      <Grid key={card.label} size={{ xs: 6, sm: 4, md: 3 }}>
                        <Box
                          sx={{
                            p: 1.5,
                            border: '1px solid',
                            borderColor: 'divider',
                            borderRadius: 1.5,
                          }}
                        >
                          <Typography variant="caption" color="text.secondary">
                            {card.label}
                          </Typography>
                          <Typography variant="h5" sx={{ fontWeight: 700, mt: 0.5 }}>
                            {card.value}
                          </Typography>
                        </Box>
                      </Grid>
                    ))}
                  </Grid>
                  <Typography variant="caption" color="text.secondary">
                    {t('admin.analytics.overview.rateNote', {
                      rejected: overview.rejected_count,
                      duplicate: overview.duplicate_count,
                    })}
                  </Typography>
                </Stack>
              </CardContent>
            </Card>
          )}

          {trends && (
            <Card>
              <CardContent>
                <Typography variant="h6" sx={{ mb: 2 }}>
                  {t('admin.analytics.trends.heading')}
                </Typography>
                {trends.series.length === 0 ? (
                  <Alert severity="info">{t('admin.analytics.trends.empty')}</Alert>
                ) : (
                  <Box sx={{ width: '100%', height: 300 }}>
                    <ResponsiveContainer width="100%" height={285} minWidth={220}>
                      <LineChart data={trends.series}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="period_label" />
                        <YAxis allowDecimals={false} />
                        <Tooltip />
                        <Legend />
                        <Line
                          type="monotone"
                          dataKey="reported_count"
                          name={t('admin.analytics.trends.reported')}
                          stroke="#1D4ED8"
                          strokeWidth={2}
                        />
                        <Line
                          type="monotone"
                          dataKey="resolved_count"
                          name={t('admin.analytics.trends.resolved')}
                          stroke="#15803D"
                          strokeWidth={2}
                        />
                        <Line
                          type="monotone"
                          dataKey="reopened_count"
                          name={t('admin.analytics.trends.reopened')}
                          stroke="#D97706"
                          strokeWidth={2}
                        />
                        <Line
                          type="monotone"
                          dataKey="backlog_count"
                          name={t('admin.analytics.trends.backlog')}
                          stroke="#DC2626"
                          strokeWidth={2}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </Box>
                )}
              </CardContent>
            </Card>
          )}

          <Grid container spacing={2.5}>
            {slaStats && (
              <Grid size={{ xs: 12, md: 6 }}>
                <Card sx={{ height: '100%' }}>
                  <CardContent>
                    <Stack spacing={2}>
                      <Typography variant="h6">{t('admin.analytics.sla.heading')}</Typography>
                      <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: 'wrap' }}>
                        <Chip
                          color="primary"
                          label={`${t('admin.analytics.sla.complianceRate')}: ${
                            slaStats.sla_compliance_percent !== null
                              ? `${slaStats.sla_compliance_percent}%`
                              : t('admin.analytics.sla.unavailable')
                          }`}
                        />
                        <Chip
                          variant="outlined"
                          label={`${t('admin.analytics.sla.avgHours')}: ${
                            slaStats.avg_resolution_hours !== null
                              ? `${slaStats.avg_resolution_hours}h`
                              : t('admin.analytics.sla.unavailable')
                          }`}
                        />
                        <Chip
                          variant="outlined"
                          label={`${t('admin.analytics.sla.reopenedCount')}: ${slaStats.reopened_after_resolution_count}`}
                        />
                        <Chip
                          variant="outlined"
                          label={`${t('admin.analytics.sla.reassignedCount')}: ${slaStats.reassigned_count}`}
                        />
                      </Stack>
                      <Box sx={{ width: '100%', height: 220 }}>
                        <ResponsiveContainer width="100%" height={210} minWidth={200}>
                          <BarChart data={slaBarData}>
                            <CartesianGrid strokeDasharray="3 3" />
                            <XAxis dataKey="name" />
                            <YAxis allowDecimals={false} />
                            <Tooltip />
                            <Bar dataKey="count" fill="#1D4ED8" name={t('admin.metrics.total')} />
                          </BarChart>
                        </ResponsiveContainer>
                      </Box>
                      <Typography variant="caption" color="text.secondary">
                        {t('admin.analytics.sla.note', {
                          missing: slaStats.missing_due_date_count,
                          excluded: slaStats.excluded_rejected_or_duplicate_count,
                        })}
                      </Typography>
                    </Stack>
                  </CardContent>
                </Card>
              </Grid>
            )}

            {feedbackStats && (
              <Grid size={{ xs: 12, md: 6 }}>
                <Card sx={{ height: '100%' }}>
                  <CardContent>
                    <Stack spacing={2}>
                      <Typography variant="h6">{t('admin.analytics.feedback.heading')}</Typography>
                      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
                        <Chip
                          color="success"
                          label={`${t('admin.analytics.feedback.avgRating')}: ${
                            feedbackStats.average_rating !== null
                              ? `${feedbackStats.average_rating} / 5`
                              : t('admin.analytics.sla.unavailable')
                          }`}
                        />
                        <Typography variant="body2" color="text.secondary">
                          {t('admin.analytics.feedback.totalRatings', {
                            count: feedbackStats.total_ratings,
                          })}
                        </Typography>
                      </Stack>
                      {feedbackStats.total_ratings === 0 ? (
                        <Alert severity="info">{t('admin.analytics.feedback.empty')}</Alert>
                      ) : (
                        <Box sx={{ width: '100%', height: 220 }}>
                          <ResponsiveContainer width="100%" height={210} minWidth={200}>
                            <BarChart data={feedbackBarData}>
                              <CartesianGrid strokeDasharray="3 3" />
                              <XAxis dataKey="label" />
                              <YAxis allowDecimals={false} />
                              <Tooltip />
                              <Bar
                                dataKey="count"
                                fill="#15803D"
                                name={t('admin.analytics.feedback.avgRating')}
                              />
                            </BarChart>
                          </ResponsiveContainer>
                        </Box>
                      )}
                    </Stack>
                  </CardContent>
                </Card>
              </Grid>
            )}
          </Grid>

          {catStats && (
            <Card>
              <CardContent>
                <Stack spacing={2}>
                  <Typography variant="h6">{t('admin.analytics.categories.heading')}</Typography>
                  {catStats.total_period_complaints === 0 ? (
                    <Alert severity="info">{t('admin.analytics.categories.empty')}</Alert>
                  ) : (
                    <Box sx={{ width: '100%', height: 260 }}>
                      <ResponsiveContainer width="100%" height={245} minWidth={220}>
                        <BarChart data={categoryChartData}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="name" />
                          <YAxis allowDecimals={false} />
                          <Tooltip />
                          <Legend />
                          <Bar
                            dataKey="active"
                            fill="#1D4ED8"
                            name={t('admin.analytics.departments.active')}
                          />
                          <Bar
                            dataKey="resolved"
                            fill="#15803D"
                            name={t('admin.analytics.departments.completed')}
                          />
                          <Bar
                            dataKey="overdue"
                            fill="#DC2626"
                            name={t('admin.analytics.departments.overdue')}
                          />
                        </BarChart>
                      </ResponsiveContainer>
                    </Box>
                  )}
                  <TableContainer>
                    <Table size="small">
                      <TableHead>
                        <TableRow>
                          <TableCell>{t('admin.analytics.categories.name')}</TableCell>
                          <TableCell align="right">{t('admin.metrics.total')}</TableCell>
                          <TableCell align="right">{t('admin.analytics.departments.active')}</TableCell>
                          <TableCell align="right">{t('admin.metrics.resolved')}</TableCell>
                          <TableCell align="right">{t('admin.metrics.overdue')}</TableCell>
                          <TableCell align="right">{t('admin.analytics.categories.targetHours')}</TableCell>
                          <TableCell align="right">{t('admin.analytics.departments.avgHours')}</TableCell>
                          <TableCell align="right">{t('admin.analytics.categories.share')}</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {catStats.items.map((item) => (
                          <TableRow key={item.category_id}>
                            <TableCell>
                              {i18n.language === 'te' && item.category_name_te
                                ? item.category_name_te
                                : item.category_name}
                            </TableCell>
                            <TableCell align="right">{item.total_complaints}</TableCell>
                            <TableCell align="right">{item.active_complaints}</TableCell>
                            <TableCell align="right">{item.resolved_complaints}</TableCell>
                            <TableCell align="right">{item.overdue_complaints}</TableCell>
                            <TableCell align="right">{item.default_target_hours}</TableCell>
                            <TableCell align="right">
                              {item.avg_resolution_hours ?? t('admin.analytics.sla.unavailable')}
                            </TableCell>
                            <TableCell align="right">{item.distribution_percent}%</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                </Stack>
              </CardContent>
            </Card>
          )}

          {deptStats && (
            <Card>
              <CardContent>
                <Stack spacing={2}>
                  <Typography variant="h6">{t('admin.analytics.departments.heading')}</Typography>
                  {deptStats.items.length === 0 ? (
                    <Alert severity="info">{t('admin.analytics.departments.empty')}</Alert>
                  ) : (
                    <>
                      <Box sx={{ width: '100%', height: 260 }}>
                        <ResponsiveContainer width="100%" height={245} minWidth={220}>
                          <BarChart data={deptChartData}>
                            <CartesianGrid strokeDasharray="3 3" />
                            <XAxis dataKey="name" />
                            <YAxis allowDecimals={false} />
                            <Tooltip />
                            <Legend />
                            <Bar
                              dataKey="active"
                              fill="#1D4ED8"
                              name={t('admin.analytics.departments.active')}
                            />
                            <Bar
                              dataKey="completed"
                              fill="#15803D"
                              name={t('admin.analytics.departments.completed')}
                            />
                            <Bar
                              dataKey="overdue"
                              fill="#DC2626"
                              name={t('admin.analytics.departments.overdue')}
                            />
                          </BarChart>
                        </ResponsiveContainer>
                      </Box>
                      <TableContainer>
                        <Table size="small">
                          <TableHead>
                            <TableRow>
                              <TableCell>{t('admin.analytics.departments.name')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.assigned')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.active')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.completed')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.pendingVerify')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.overdue')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.avgHours')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.slaPercent')}</TableCell>
                              <TableCell align="right">{t('admin.analytics.departments.rating')}</TableCell>
                            </TableRow>
                          </TableHead>
                          <TableBody>
                            {deptStats.items.map((item) => (
                              <TableRow key={item.department_id}>
                                <TableCell>
                                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                                    <Typography variant="body2">{item.department_name}</Typography>
                                    {item.low_sample_warning && (
                                      <Chip
                                        size="small"
                                        variant="outlined"
                                        label={t('admin.analytics.departments.lowSample')}
                                      />
                                    )}
                                  </Stack>
                                </TableCell>
                                <TableCell align="right">{item.assigned_complaints}</TableCell>
                                <TableCell align="right">{item.active_workload}</TableCell>
                                <TableCell align="right">{item.completed_complaints}</TableCell>
                                <TableCell align="right">{item.pending_verification}</TableCell>
                                <TableCell align="right">{item.overdue_complaints}</TableCell>
                                <TableCell align="right">
                                  {item.avg_resolution_hours ?? t('admin.analytics.sla.unavailable')}
                                </TableCell>
                                <TableCell align="right">
                                  {item.sla_compliance_percent !== null
                                    ? `${item.sla_compliance_percent}%`
                                    : t('admin.analytics.sla.unavailable')}
                                </TableCell>
                                <TableCell align="right">
                                  {item.avg_feedback_rating !== null
                                    ? `${item.avg_feedback_rating} (${item.feedback_count})`
                                    : t('admin.analytics.sla.unavailable')}
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </TableContainer>
                    </>
                  )}
                </Stack>
              </CardContent>
            </Card>
          )}

          {workerStats && (
            <Card>
              <CardContent>
                <Stack spacing={2}>
                  <Typography variant="h6">{t('admin.analytics.workers.heading')}</Typography>
                  {workerStats.items.length === 0 ? (
                    <Alert severity="info">{t('admin.analytics.workers.empty')}</Alert>
                  ) : (
                    <TableContainer>
                      <Table size="small">
                        <TableHead>
                          <TableRow>
                            <TableCell>{t('admin.analytics.workers.name')}</TableCell>
                            <TableCell>{t('admin.analytics.workers.department')}</TableCell>
                            <TableCell align="right">{t('admin.analytics.workers.active')}</TableCell>
                            <TableCell align="right">{t('admin.analytics.workers.inProgress')}</TableCell>
                            <TableCell align="right">{t('admin.analytics.workers.pendingVerify')}</TableCell>
                            <TableCell align="right">{t('admin.analytics.workers.verified')}</TableCell>
                            <TableCell align="right">{t('admin.analytics.workers.returned')}</TableCell>
                          </TableRow>
                        </TableHead>
                        <TableBody>
                          {workerStats.items.map((w) => (
                            <TableRow key={w.worker_id}>
                              <TableCell>{w.full_name}</TableCell>
                              <TableCell>{w.department_name ?? '-'}</TableCell>
                              <TableCell align="right">{w.assigned_active_count}</TableCell>
                              <TableCell align="right">{w.in_progress_count}</TableCell>
                              <TableCell align="right">{w.pending_verification_count}</TableCell>
                              <TableCell align="right">{w.verified_completions_count}</TableCell>
                              <TableCell align="right">{w.returned_submissions_count}</TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </TableContainer>
                  )}
                </Stack>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </Stack>
  );
}
