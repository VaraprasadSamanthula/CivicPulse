import { useEffect, useState } from 'react';
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted';
import MapOutlinedIcon from '@mui/icons-material/MapOutlined';
import MyLocationIcon from '@mui/icons-material/MyLocation';
import ThumbUpAltIcon from '@mui/icons-material/ThumbUpAlt';
import ThumbUpOffAltIcon from '@mui/icons-material/ThumbUpOffAlt';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  MenuItem,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { getApiErrorMessage } from '../api/client';
import {
  fetchCategories,
  fetchNearbyCommunityIssues,
  supportComplaint,
  withdrawComplaintSupport,
} from '../api/complaints';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { NearbyCommunityMap } from '../components/NearbyCommunityMap';
import {
  DEFAULT_MAP_CENTER,
  type CategoryItem,
  type ComplaintStatus,
  type NearbyCommunityIssue,
} from '../types/complaints';

const FILTER_STATUSES: ComplaintStatus[] = [
  'REPORTED',
  'UNDER_REVIEW',
  'ASSIGNED',
  'IN_PROGRESS',
  'RESOLVED',
];

export function NearbyIssuesPage() {
  const { t } = useTranslation();
  const [center, setCenter] = useState<[number, number]>(DEFAULT_MAP_CENTER);
  const [radiusMeters, setRadiusMeters] = useState<number>(2000);
  const [categoryFilter, setCategoryFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState<ComplaintStatus | ''>('');
  const [viewMode, setViewMode] = useState<'list' | 'map'>('list');

  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [issues, setIssues] = useState<NearbyCommunityIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [geoWarning, setGeoWarning] = useState<string | null>(null);
  const [busySupportId, setBusySupportId] = useState<string | null>(null);

  useEffect(() => {
    void fetchCategories()
      .then(setCategories)
      .catch(() => {
        // Non-blocking for initial nearby discovery
      });
  }, []);

  useEffect(() => {
    let active = true;
    fetchNearbyCommunityIssues({
      latitude: center[0],
      longitude: center[1],
      radius_meters: radiusMeters,
      category_id: categoryFilter || undefined,
      status: statusFilter,
    })
      .then((response) => {
        if (active) {
          setIssues(response.items);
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
  }, [categoryFilter, center, radiusMeters, statusFilter]);

  const handleUseMyLocation = () => {
    setGeoWarning(null);
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGeoWarning(t('citizen.map.geolocationUnsupported'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCenter([
          Number(pos.coords.latitude.toFixed(6)),
          Number(pos.coords.longitude.toFixed(6)),
        ]);
      },
      () => {
        setGeoWarning(t('citizen.map.geolocationDenied'));
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  };

  const handleToggleSupport = async (issue: NearbyCommunityIssue) => {
    setBusySupportId(issue.complaint_id);
    setError(null);
    try {
      const result = issue.viewer_has_supported
        ? await withdrawComplaintSupport(issue.complaint_id)
        : await supportComplaint(issue.complaint_id);
      setIssues((prev) =>
        prev.map((row) =>
          row.complaint_id === issue.complaint_id
            ? {
                ...row,
                support_count: result.support_count,
                viewer_has_supported: result.viewer_has_supported,
              }
            : row,
        ),
      );
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusySupportId(null);
    }
  };

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4" component="h1" gutterBottom>
          {t('citizen.nearby.pageTitle')}
        </Typography>
        <Typography variant="body1" color="text.secondary">
          {t('citizen.nearby.pageSubtitle')}
        </Typography>
      </Box>

      <Alert severity="info">{t('citizen.nearby.privacyNotice')}</Alert>

      {geoWarning && (
        <Alert severity="warning" onClose={() => setGeoWarning(null)}>
          {geoWarning}
        </Alert>
      )}

      <Card>
        <CardContent>
          <Stack spacing={2}>
            <Stack
              direction={{ xs: 'column', md: 'row' }}
              spacing={1.5}
              sx={{ alignItems: { md: 'center' }, justifyContent: 'space-between' }}
            >
              <Button
                type="button"
                variant="outlined"
                startIcon={<MyLocationIcon />}
                onClick={handleUseMyLocation}
                sx={{ minHeight: 44 }}
              >
                {t('citizen.map.useMyLocation')}
              </Button>

              <ToggleButtonGroup
                exclusive
                value={viewMode}
                size="small"
                onChange={(_e, nextMode) => {
                  if (nextMode) {
                    setViewMode(nextMode);
                  }
                }}
                aria-label={t('citizen.nearby.viewModeLabel')}
              >
                <ToggleButton value="list">
                  <FormatListBulletedIcon fontSize="small" sx={{ mr: 0.75 }} />
                  {t('citizen.nearby.listView')}
                </ToggleButton>
                <ToggleButton value="map">
                  <MapOutlinedIcon fontSize="small" sx={{ mr: 0.75 }} />
                  {t('citizen.nearby.mapView')}
                </ToggleButton>
              </ToggleButtonGroup>
            </Stack>

            <Stack direction={{ xs: 'column', md: 'row' }} spacing={1.5}>
              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.nearby.radiusLabel')}
                value={radiusMeters}
                onChange={(e) => setRadiusMeters(Number(e.target.value))}
              >
                <MenuItem value={500}>500 m</MenuItem>
                <MenuItem value={1000}>1 km</MenuItem>
                <MenuItem value={2000}>2 km</MenuItem>
                <MenuItem value={5000}>5 km</MenuItem>
              </TextField>

              <TextField
                select
                size="small"
                fullWidth
                label={t('citizen.reportForm.categoryLabel')}
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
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
                onChange={(e) => setStatusFilter(e.target.value as ComplaintStatus | '')}
              >
                <MenuItem value="">{t('citizen.allStatuses')}</MenuItem>
                {FILTER_STATUSES.map((st) => (
                  <MenuItem key={st} value={st}>
                    {t(`citizen.statuses.${st}`, st)}
                  </MenuItem>
                ))}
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
      ) : issues.length === 0 ? (
        <Alert severity="info">{t('citizen.nearby.empty')}</Alert>
      ) : viewMode === 'map' ? (
        <NearbyCommunityMap
          center={center}
          issues={issues}
          busyComplaintId={busySupportId}
          onToggleSupport={(issue) => void handleToggleSupport(issue)}
        />
      ) : (
        <Stack spacing={2}>
          {issues.map((issue) => (
            <Card key={issue.complaint_id}>
              <CardContent>
                <Stack spacing={1.25}>
                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                      <Chip
                        size="small"
                        color="primary"
                        variant="outlined"
                        label={issue.category_name}
                      />
                      <ComplaintStatusChip status={issue.status} />
                      <Chip
                        size="small"
                        variant="outlined"
                        label={`${issue.distance_meters} m`}
                      />
                    </Stack>

                    <Typography variant="caption" color="text.secondary">
                      {t('citizen.supportCountLabel', { count: issue.support_count })}
                    </Typography>
                  </Stack>

                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {issue.approx_area_label}
                  </Typography>

                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="caption" color="text.secondary">
                      {new Date(issue.created_at).toLocaleDateString()}
                    </Typography>

                    {issue.is_own_complaint ? (
                      <Chip size="small" label={t('citizen.yourOwnReport')} />
                    ) : (
                      <Button
                        type="button"
                        size="small"
                        variant={issue.viewer_has_supported ? 'contained' : 'outlined'}
                        startIcon={
                          issue.viewer_has_supported ? (
                            <ThumbUpAltIcon />
                          ) : (
                            <ThumbUpOffAltIcon />
                          )
                        }
                        disabled={
                          (!issue.can_support && !issue.viewer_has_supported) ||
                          busySupportId === issue.complaint_id
                        }
                        onClick={() => void handleToggleSupport(issue)}
                        sx={{ minHeight: 40 }}
                      >
                        {issue.viewer_has_supported
                          ? t('citizen.withdrawSupport')
                          : t('citizen.supportIssue')}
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
