import { useEffect, useState } from 'react';
import AddCircleOutlinedIcon from '@mui/icons-material/AddCircleOutlined';
import SearchIcon from '@mui/icons-material/Search';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  InputAdornment,
  MenuItem,
  Pagination,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { fetchCategories, fetchCitizenComplaints } from '../api/complaints';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { ROUTE_PATHS, buildComplaintDetailPath } from '../routes/routePaths';
import type {
  CategoryItem,
  ComplaintStatus,
  ComplaintSummary,
} from '../types/complaints';

const ALL_STATUSES: ComplaintStatus[] = [
  'REPORTED',
  'UNDER_REVIEW',
  'ASSIGNED',
  'IN_PROGRESS',
  'RESOLVED',
  'CLOSED',
];

export function MyComplaintsPage() {
  const { t } = useTranslation();
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [items, setItems] = useState<ComplaintSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 8;

  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | ''>('');
  const [sortOrder, setSortOrder] = useState<'newest' | 'oldest' | 'updated'>('newest');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void fetchCategories()
      .then(setCategories)
      .catch(() => {
        // Non-blocking for complaint history listing
      });
  }, []);

  useEffect(() => {
    let active = true;
    fetchCitizenComplaints({
      search: searchQuery,
      category_id: categoryFilter || undefined,
      status: statusFilter,
      sort: sortOrder,
      page,
      page_size: pageSize,
    })
      .then((response) => {
        if (active) {
          setItems(response.items);
          setTotal(response.total);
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
  }, [categoryFilter, page, searchQuery, sortOrder, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={2}
        sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
      >
        <Box>
          <Typography variant="h4" component="h1">
            {t('citizen.myComplaints.pageTitle')}
          </Typography>
          <Typography variant="body1" color="text.secondary">
            {t('citizen.myComplaints.pageSubtitle')}
          </Typography>
        </Box>

        <Button
          component={RouterLink}
          to={ROUTE_PATHS.CITIZEN_REPORT}
          variant="contained"
          startIcon={<AddCircleOutlinedIcon />}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.nav.reportIssue')}
        </Button>
      </Stack>

      <Card>
        <CardContent>
          <Stack spacing={2}>
            <Stack
              component="form"
              onSubmit={(e) => {
                e.preventDefault();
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
              <Button type="submit" variant="outlined" sx={{ minHeight: 40, flexShrink: 0 }}>
                {t('citizen.myComplaints.searchButton')}
              </Button>
            </Stack>

            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5}>
              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.reportForm.categoryLabel')}
                value={categoryFilter}
                onChange={(e) => {
                  setCategoryFilter(e.target.value);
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
                label={t('citizen.statusLabel')}
                value={statusFilter}
                onChange={(e) => {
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
                  setSortOrder(e.target.value as 'newest' | 'oldest' | 'updated');
                  setPage(1);
                }}
              >
                <MenuItem value="newest">{t('citizen.myComplaints.sortNewest')}</MenuItem>
                <MenuItem value="oldest">{t('citizen.myComplaints.sortOldest')}</MenuItem>
                <MenuItem value="updated">{t('citizen.myComplaints.sortUpdated')}</MenuItem>
              </TextField>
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
        <Stack spacing={2}>
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent>
                <Stack spacing={1.25}>
                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                      {item.reference_code} • {item.title}
                    </Typography>
                    <ComplaintStatusChip status={item.status} />
                  </Stack>

                  <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                    <Chip size="small" label={item.category_name} variant="outlined" color="primary" />
                    {item.department_name && (
                      <Chip size="small" label={item.department_name} variant="outlined" />
                    )}
                    <Chip
                      size="small"
                      variant="outlined"
                      label={t('citizen.supportCountLabel', { count: item.support_count })}
                    />
                    {item.image_count > 0 && (
                      <Chip
                        size="small"
                        variant="outlined"
                        label={t('citizen.photoCountLabel', { count: item.image_count })}
                      />
                    )}
                  </Stack>

                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="caption" color="text.secondary">
                      {new Date(item.created_at).toLocaleString()}
                      {item.address_text ? ` • ${item.address_text}` : ''}
                    </Typography>

                    <Button
                      component={RouterLink}
                      to={buildComplaintDetailPath(item.id)}
                      size="small"
                      variant="outlined"
                      sx={{ minHeight: 40 }}
                    >
                      {t('citizen.dashboard.trackDetails')}
                    </Button>
                  </Stack>
                </Stack>
              </CardContent>
            </Card>
          ))}

          {totalPages > 1 && (
            <Box sx={{ display: 'flex', justifyContent: 'center', pt: 1 }}>
              <Pagination
                count={totalPages}
                page={page}
                onChange={(_e, nextPage) => setPage(nextPage)}
                color="primary"
              />
            </Box>
          )}
        </Stack>
      )}
    </Stack>
  );
}
