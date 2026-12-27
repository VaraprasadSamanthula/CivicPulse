import { useEffect, useState } from 'react';
import ExploreOutlinedIcon from '@mui/icons-material/ExploreOutlined';
import ThumbDownOffAltIcon from '@mui/icons-material/ThumbDownOffAlt';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import { fetchSupportedIssues, withdrawComplaintSupport } from '../api/complaints';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { SupportedIssueItem } from '../types/complaints';

export function SupportedIssuesPage() {
  const { t } = useTranslation();
  const [items, setItems] = useState<SupportedIssueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchSupportedIssues()
      .then((data) => {
        if (active) {
          setItems(data);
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

  const handleWithdraw = async (complaintId: string) => {
    setWithdrawingId(complaintId);
    setError(null);
    try {
      await withdrawComplaintSupport(complaintId);
      setItems((prev) => prev.filter((item) => item.complaint_id !== complaintId));
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setWithdrawingId(null);
    }
  };

  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={2}
        sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
      >
        <Box>
          <Typography variant="h4" component="h1">
            {t('citizen.supported.pageTitle')}
          </Typography>
          <Typography variant="body1" color="text.secondary">
            {t('citizen.supported.pageSubtitle')}
          </Typography>
        </Box>

        <Button
          component={RouterLink}
          to={ROUTE_PATHS.CITIZEN_NEARBY}
          variant="outlined"
          startIcon={<ExploreOutlinedIcon />}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.nav.nearbyIssues')}
        </Button>
      </Stack>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert severity="error">{error}</Alert>
      ) : items.length === 0 ? (
        <Alert severity="info">{t('citizen.supported.empty')}</Alert>
      ) : (
        <Stack spacing={2}>
          {items.map((item) => (
            <Card key={item.complaint_id}>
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
                        label={item.category_name}
                      />
                      <ComplaintStatusChip status={item.status} />
                    </Stack>
                    <Typography variant="caption" color="text.secondary">
                      {t('citizen.supportCountLabel', { count: item.support_count })}
                    </Typography>
                  </Stack>

                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {item.approx_area_label}
                  </Typography>

                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="caption" color="text.secondary">
                      {t('citizen.supported.supportedOn', {
                        date: new Date(item.supported_at).toLocaleDateString(),
                      })}
                    </Typography>

                    <Button
                      type="button"
                      size="small"
                      variant="outlined"
                      color="secondary"
                      startIcon={<ThumbDownOffAltIcon />}
                      disabled={withdrawingId === item.complaint_id}
                      onClick={() => void handleWithdraw(item.complaint_id)}
                      sx={{ minHeight: 40 }}
                    >
                      {t('citizen.withdrawSupport')}
                    </Button>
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
