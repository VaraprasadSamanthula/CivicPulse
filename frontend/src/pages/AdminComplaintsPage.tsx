import { useEffect, useState } from 'react';
import SearchIcon from '@mui/icons-material/Search';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControlLabel,
  InputAdornment,
  MenuItem,
  Pagination,
  Stack,
  Switch,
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

import { getApiErrorMessage } from '../api/client';
import {
  fetchAdminCategories,
  fetchAdminComplaints,
  fetchAdminDepartments,
} from '../api/phase5';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { buildAdminComplaintDetailPath } from '../routes/routePaths';
import type {
  ComplaintPriority,
  ComplaintStatus,
  ComplaintSummary,
} from '../types/complaints';
import type { CategoryManageItem, DepartmentManageItem } from '../types/phase5';

const ALL_STATUSES: ComplaintStatus[] = [
  'REPORTED',
  'UNDER_REVIEW',
  'ASSIGNED',
  'IN_PROGRESS',
  'PENDING_VERIFICATION',
  'RESOLVED',
  'CLOSED',
  'REOPENED',
  'REJECTED',
  'DUPLICATE',
];

const ALL_PRIORITIES: ComplaintPriority[] = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];

interface AdminComplaintsPageProps {
  initialStatus?: ComplaintStatus | '';
  pageTitleKey?: string;
}

export function AdminComplaintsPage({
  initialStatus = '',
  pageTitleKey = 'admin.complaints.pageTitle',
}: AdminComplaintsPageProps) {
  const { t } = useTranslation();
  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [categories, setCategories] = useState<CategoryManageItem[]>([]);

  const [items, setItems] = useState<ComplaintSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [priority, setPriority] = useState<ComplaintPriority | ''>('');
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | ''>(initialStatus);
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [reopenedOnly, setReopenedOnly] = useState(false);
  const [sortOrder, setSortOrder] = useState<'priority_desc' | 'newest' | 'oldest' | 'due_soon'>(
    'priority_desc',
  );

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([fetchAdminDepartments(), fetchAdminCategories()])
      .then(([depts, cats]) => {
        setDepartments(depts);
        setCategories(cats);
      })
      .catch(() => {
        // Non-blocking filter metadata load
      });
  }, []);

  useEffect(() => {
    let active = true;
    fetchAdminComplaints({
      search: searchQuery,
      category_id: categoryId || undefined,
      department_id: departmentId || undefined,
      priority,
      status: statusFilter,
      overdue_only: overdueOnly,
      reopened_only: reopenedOnly,
      sort: sortOrder,
      page,
      page_size: pageSize,
    })
      .then((res) => {
        if (active) {
          setItems(res.items);
          setTotal(res.total);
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
  }, [
    categoryId,
    departmentId,
    overdueOnly,
    page,
    priority,
    reopenedOnly,
    searchQuery,
    sortOrder,
    statusFilter,
  ]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4" component="h1" gutterBottom>
          {t(pageTitleKey)}
        </Typography>
        <Typography variant="body1" color="text.secondary">
          {t('admin.complaints.pageSubtitle')}
        </Typography>
      </Box>

      <Card>
        <CardContent>
          <Stack spacing={2}>
            <Stack
              component="form"
              onSubmit={(e) => {
                e.preventDefault();
                setLoading(true);
                setPage(1);
                setSearchQuery(searchInput);
              }}
              direction={{ xs: 'column', sm: 'row' }}
              spacing={1.5}
            >
              <TextField
                fullWidth
                size="small"
                placeholder={t('citizen.myComplaints.searchPlaceholder')}
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                slotProps={{
                  input: {
                    startAdornment: (
                      <InputAdornment position="start">
                        <SearchIcon fontSize="small" />
                      </InputAdornment>
                    ),
                  },
                }}
              />
              <Button type="submit" variant="outlined" sx={{ minHeight: 40 }}>
                {t('citizen.myComplaints.searchButton')}
              </Button>
            </Stack>

            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5}>
              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.reportForm.categoryLabel')}
                value={categoryId}
                onChange={(e) => {
                  setLoading(true);
                  setCategoryId(e.target.value);
                  setPage(1);
                }}
              >
                <MenuItem value="">{t('citizen.allCategories')}</MenuItem>
                {categories.map((cat) => (
                  <MenuItem key={cat.id} value={cat.id}>
                    {cat.name}
                  </MenuItem>
                ))}
              </TextField>

              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.reportForm.routedDepartment')}
                value={departmentId}
                onChange={(e) => {
                  setLoading(true);
                  setDepartmentId(e.target.value);
                  setPage(1);
                }}
              >
                <MenuItem value="">{t('admin.complaints.allDepartments')}</MenuItem>
                {departments.map((d) => (
                  <MenuItem key={d.id} value={d.id}>
                    {d.name}
                  </MenuItem>
                ))}
              </TextField>

              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.detail.priorityLabel')}
                value={priority}
                onChange={(e) => {
                  setLoading(true);
                  setPriority(e.target.value as ComplaintPriority | '');
                  setPage(1);
                }}
              >
                <MenuItem value="">{t('admin.complaints.allPriorities')}</MenuItem>
                {ALL_PRIORITIES.map((p) => (
                  <MenuItem key={p} value={p}>
                    {t(`priority.${p}`, p)}
                  </MenuItem>
                ))}
              </TextField>

              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.statusLabel')}
                value={statusFilter}
                onChange={(e) => {
                  setLoading(true);
                  setStatusFilter(e.target.value as ComplaintStatus | '');
                  setPage(1);
                }}
              >
                <MenuItem value="">{t('citizen.allStatuses')}</MenuItem>
                {ALL_STATUSES.map((st) => (
                  <MenuItem key={st} value={st}>
                    {t(`citizen.statuses.${st}`, st)}
                  </MenuItem>
                ))}
              </TextField>

              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.myComplaints.sortLabel')}
                value={sortOrder}
                onChange={(e) => {
                  setLoading(true);
                  setSortOrder(
                    e.target.value as 'priority_desc' | 'newest' | 'oldest' | 'due_soon',
                  );
                  setPage(1);
                }}
              >
                <MenuItem value="priority_desc">{t('admin.complaints.sortPriority')}</MenuItem>
                <MenuItem value="due_soon">{t('admin.complaints.sortDueSoon')}</MenuItem>
                <MenuItem value="newest">{t('citizen.myComplaints.sortNewest')}</MenuItem>
                <MenuItem value="oldest">{t('citizen.myComplaints.sortOldest')}</MenuItem>
              </TextField>
            </Stack>

            <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap' }}>
              <FormControlLabel
                control={
                  <Switch
                    checked={overdueOnly}
                    onChange={(e) => {
                      setLoading(true);
                      setOverdueOnly(e.target.checked);
                      setPage(1);
                    }}
                  />
                }
                label={t('admin.complaints.overdueOnly')}
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={reopenedOnly}
                    onChange={(e) => {
                      setLoading(true);
                      setReopenedOnly(e.target.checked);
                      setPage(1);
                    }}
                  />
                }
                label={t('admin.complaints.reopenedOnly')}
              />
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
      ) : items.length === 0 ? (
        <Alert severity="info">{t('citizen.myComplaints.empty')}</Alert>
      ) : (
        <>
          {/* Desktop Table */}
          <Card sx={{ display: { xs: 'none', md: 'block' } }}>
            <TableContainer>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>{t('citizen.reportForm.referenceLabel')}</TableCell>
                    <TableCell>{t('citizen.reportForm.titleLabel')}</TableCell>
                    <TableCell>{t('citizen.reportForm.categoryLabel')}</TableCell>
                    <TableCell>{t('citizen.reportForm.routedDepartment')}</TableCell>
                    <TableCell>{t('citizen.detail.priorityLabel')}</TableCell>
                    <TableCell>{t('citizen.statusLabel')}</TableCell>
                    <TableCell align="right">{t('admin.actions.manage')}</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {items.map((item) => (
                    <TableRow key={item.id} hover>
                      <TableCell sx={{ fontWeight: 700 }}>{item.reference_code}</TableCell>
                      <TableCell>{item.title}</TableCell>
                      <TableCell>{item.category_name}</TableCell>
                      <TableCell>{item.department_name ?? '-'}</TableCell>
                      <TableCell>
                        <Chip
                          size="small"
                          color={
                            item.priority === 'CRITICAL' || item.priority === 'HIGH'
                              ? 'error'
                              : 'default'
                          }
                          label={t(`priority.${item.priority}`, item.priority)}
                        />
                      </TableCell>
                      <TableCell>
                        <ComplaintStatusChip status={item.status} />
                      </TableCell>
                      <TableCell align="right">
                        <Button
                          component={RouterLink}
                          to={buildAdminComplaintDetailPath(item.id)}
                          size="small"
                          variant="outlined"
                        >
                          {t('admin.actions.open')}
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Card>

          {/* Mobile Responsive Cards */}
          <Stack spacing={1.5} sx={{ display: { xs: 'flex', md: 'none' } }}>
            {items.map((item) => (
              <Card key={item.id}>
                <CardContent>
                  <Stack spacing={1}>
                    <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
                      <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                        {item.reference_code}
                      </Typography>
                      <ComplaintStatusChip status={item.status} />
                    </Stack>
                    <Typography variant="body1" sx={{ fontWeight: 600 }}>
                      {item.title}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {item.category_name} • {item.department_name ?? '-'}
                    </Typography>
                    <Button
                      component={RouterLink}
                      to={buildAdminComplaintDetailPath(item.id)}
                      variant="outlined"
                      size="small"
                    >
                      {t('admin.actions.manage')}
                    </Button>
                  </Stack>
                </CardContent>
              </Card>
            ))}
          </Stack>

          {totalPages > 1 && (
            <Box sx={{ display: 'flex', justifyContent: 'center' }}>
              <Pagination
                count={totalPages}
                page={page}
                onChange={(_e, p) => {
                  setLoading(true);
                  setPage(p);
                }}
                color="primary"
              />
            </Box>
          )}
        </>
      )}
    </Stack>
  );
}
