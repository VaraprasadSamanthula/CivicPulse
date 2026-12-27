import { useCallback, useEffect, useState } from 'react';
import DoneAllOutlinedIcon from '@mui/icons-material/DoneAllOutlined';
import NotificationsOutlinedIcon from '@mui/icons-material/NotificationsOutlined';
import {
  Badge,
  Box,
  Button,
  Divider,
  IconButton,
  List,
  ListItemButton,
  ListItemText,
  Popover,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../api/phase5';
import { useAuth } from '../hooks/useAuth';
import {
  ROUTE_PATHS,
  buildAdminComplaintDetailPath,
  buildComplaintDetailPath,
  buildWorkerTaskDetailPath,
} from '../routes/routePaths';
import type { NotificationItem } from '../types/phase5';

const POLL_INTERVAL_MS = 30000;

export function NotificationBell() {
  const { t } = useTranslation();
  const { user, status } = useAuth();
  const navigate = useNavigate();

  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = useCallback(async () => {
    if (status !== 'authenticated' || !user) {
      return;
    }
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      return;
    }
    try {
      const data = await fetchNotifications({ limit: 8 });
      setItems(data.items);
      setUnreadCount(data.unread_count);
    } catch {
      // Non-blocking background notification poll
    }
  }, [status, user]);

  useEffect(() => {
    if (status !== 'authenticated') {
      return;
    }

    let cancelled = false;
    const initialRun = () => {
      if (!cancelled && document.visibilityState !== 'hidden') {
        void loadNotifications();
      }
    };
    const timerId = window.setTimeout(initialRun, 0);

    const intervalId = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        void loadNotifications();
      }
    }, POLL_INTERVAL_MS);

    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        void loadNotifications();
      }
    };
    document.addEventListener('visibilitychange', onVisibility);

    return () => {
      cancelled = true;
      window.clearTimeout(timerId);
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [loadNotifications, status]);

  if (status !== 'authenticated' || !user) {
    return null;
  }

  const notificationsRoute =
    user.role === 'admin'
      ? ROUTE_PATHS.ADMIN_NOTIFICATIONS
      : user.role === 'field_worker'
        ? ROUTE_PATHS.WORKER_NOTIFICATIONS
        : ROUTE_PATHS.CITIZEN_NOTIFICATIONS;

  const handleOpenNotification = async (item: NotificationItem) => {
    setAnchorEl(null);
    if (!item.is_read) {
      try {
        await markNotificationRead(item.id);
        setUnreadCount((c) => Math.max(0, c - 1));
        setItems((prev) =>
          prev.map((row) => (row.id === item.id ? { ...row, is_read: true } : row)),
        );
      } catch {
        // Navigate safely regardless
      }
    }
    if (item.complaint_id) {
      if (user.role === 'admin') {
        navigate(buildAdminComplaintDetailPath(item.complaint_id));
      } else if (user.role === 'field_worker') {
        navigate(buildWorkerTaskDetailPath(item.complaint_id));
      } else {
        navigate(buildComplaintDetailPath(item.complaint_id));
      }
    } else {
      navigate(notificationsRoute);
    }
  };

  const handleMarkAll = async () => {
    try {
      await markAllNotificationsRead();
      setUnreadCount(0);
      setItems((prev) => prev.map((row) => ({ ...row, is_read: true })));
    } catch {
      // Ignored safely
    }
  };

  return (
    <>
      <IconButton
        aria-label={t('notifications.bellLabel')}
        color="inherit"
        onClick={(e) => {
          setAnchorEl(e.currentTarget);
          void loadNotifications();
        }}
      >
        <Badge badgeContent={unreadCount} color="error" max={99}>
          <NotificationsOutlinedIcon />
        </Badge>
      </IconButton>

      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={() => setAnchorEl(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
      >
        <Box sx={{ width: { xs: 300, sm: 360 }, p: 2 }}>
          <Stack
            direction="row"
            sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 1 }}
          >
            <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
              {t('notifications.title')}
            </Typography>
            {unreadCount > 0 && (
              <Button
                size="small"
                startIcon={<DoneAllOutlinedIcon />}
                onClick={() => void handleMarkAll()}
              >
                {t('notifications.markAllRead')}
              </Button>
            )}
          </Stack>
          <Divider />

          {items.length === 0 ? (
            <Typography variant="body2" color="text.secondary" sx={{ py: 2 }}>
              {t('notifications.empty')}
            </Typography>
          ) : (
            <List dense disablePadding sx={{ maxHeight: 320, overflowY: 'auto' }}>
              {items.map((item) => (
                <ListItemButton
                  key={item.id}
                  onClick={() => void handleOpenNotification(item)}
                  sx={{
                    borderRadius: 1,
                    mt: 0.5,
                    bgcolor: item.is_read ? 'transparent' : 'action.hover',
                  }}
                >
                  <ListItemText
                    primary={item.title}
                    secondary={`${item.message} • ${new Date(item.created_at).toLocaleString()}`}
                    slotProps={{
                      primary: {
                        variant: 'body2',
                        sx: { fontWeight: item.is_read ? 500 : 700 },
                      },
                      secondary: {
                        variant: 'caption',
                        noWrap: true,
                      },
                    }}
                  />
                </ListItemButton>
              ))}
            </List>
          )}

          <Divider sx={{ mt: 1 }} />
          <Button
            fullWidth
            size="small"
            sx={{ mt: 1 }}
            onClick={() => {
              setAnchorEl(null);
              navigate(notificationsRoute);
            }}
          >
            {t('notifications.viewAll')}
          </Button>
        </Box>
      </Popover>
    </>
  );
}
