import { useEffect, useState } from 'react';
import DoneAllOutlinedIcon from '@mui/icons-material/DoneAllOutlined';
import MarkEmailReadOutlinedIcon from '@mui/icons-material/MarkEmailReadOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Stack,
  Switch,
  FormControlLabel,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../api/phase5';
import { useAuth } from '../hooks/useAuth';
import {
  buildAdminComplaintDetailPath,
  buildComplaintDetailPath,
  buildWorkerTaskDetailPath,
} from '../routes/routePaths';
import type { NotificationItem } from '../types/phase5';

export function NotificationsPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchNotifications({ unread_only: unreadOnly, limit: 50 })
      .then((res) => {
        if (active) {
          setItems(res.items);
          setUnreadCount(res.unread_count);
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
  }, [unreadOnly]);

  const handleMarkRead = async (item: NotificationItem) => {
    try {
      await markNotificationRead(item.id);
      setUnreadCount((c) => Math.max(0, c - 1));
      setItems((prev) =>
        unreadOnly
          ? prev.filter((row) => row.id !== item.id)
          : prev.map((row) => (row.id === item.id ? { ...row, is_read: true } : row)),
      );
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await markAllNotificationsRead();
      setUnreadCount(0);
      setItems((prev) =>
        unreadOnly ? [] : prev.map((row) => ({ ...row, is_read: true })),
      );
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  const openComplaintRecord = (complaintId: string) => {
    if (user?.role === 'admin') {
      navigate(buildAdminComplaintDetailPath(complaintId));
    } else if (user?.role === 'field_worker') {
      navigate(buildWorkerTaskDetailPath(complaintId));
    } else {
      navigate(buildComplaintDetailPath(complaintId));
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
            {t('notifications.title')}
          </Typography>
          <Typography variant="body1" color="text.secondary">
            {t('notifications.unreadSummary', { count: unreadCount })}
          </Typography>
        </Box>

        <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
          <FormControlLabel
            control={
              <Switch
                checked={unreadOnly}
                onChange={(e) => {
                  setLoading(true);
                  setUnreadOnly(e.target.checked);
                }}
              />
            }
            label={t('notifications.unreadOnly')}
          />
          {unreadCount > 0 && (
            <Button
              variant="outlined"
              startIcon={<DoneAllOutlinedIcon />}
              onClick={() => void handleMarkAllRead()}
              sx={{ minHeight: 42 }}
            >
              {t('notifications.markAllRead')}
            </Button>
          )}
        </Stack>
      </Stack>

      {loading ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 5 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Alert severity="error">{error}</Alert>
      ) : items.length === 0 ? (
        <Alert severity="info">{t('notifications.empty')}</Alert>
      ) : (
        <Stack spacing={1.5}>
          {items.map((item) => (
            <Card
              key={item.id}
              variant="outlined"
              sx={{
                borderColor: item.is_read ? 'divider' : 'primary.main',
                bgcolor: item.is_read ? 'background.paper' : 'action.hover',
              }}
            >
              <CardContent>
                <Stack spacing={1.25}>
                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="subtitle1" sx={{ fontWeight: item.is_read ? 600 : 700 }}>
                      {item.title}
                    </Typography>
                    <Chip
                      size="small"
                      color={item.is_read ? 'default' : 'primary'}
                      variant={item.is_read ? 'outlined' : 'filled'}
                      label={
                        item.is_read
                          ? t('notifications.readStatus')
                          : t('notifications.unreadStatus')
                      }
                    />
                  </Stack>

                  <Typography variant="body2">{item.message}</Typography>

                  <Stack
                    direction={{ xs: 'column', sm: 'row' }}
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                  >
                    <Typography variant="caption" color="text.secondary">
                      {new Date(item.created_at).toLocaleString()}
                    </Typography>
                    <Stack direction="row" spacing={1}>
                      {!item.is_read && (
                        <Button
                          size="small"
                          startIcon={<MarkEmailReadOutlinedIcon />}
                          onClick={() => void handleMarkRead(item)}
                        >
                          {t('notifications.markRead')}
                        </Button>
                      )}
                      {item.complaint_id && (
                        <Button
                          size="small"
                          variant="outlined"
                          onClick={() => openComplaintRecord(item.complaint_id!)}
                        >
                          {t('notifications.openRecord')}
                        </Button>
                      )}
                    </Stack>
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
