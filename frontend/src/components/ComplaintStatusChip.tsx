import { Chip, type ChipProps } from '@mui/material';
import { useTranslation } from 'react-i18next';

import type { ComplaintStatus } from '../types/complaints';

const STATUS_COLOR_MAP: Record<ComplaintStatus, ChipProps['color']> = {
  REPORTED: 'info',
  UNDER_REVIEW: 'warning',
  ASSIGNED: 'primary',
  IN_PROGRESS: 'secondary',
  PENDING_VERIFICATION: 'warning',
  RESOLVED: 'success',
  CLOSED: 'default',
  REOPENED: 'error',
  REJECTED: 'error',
  DUPLICATE: 'default',
};

interface ComplaintStatusChipProps {
  status: ComplaintStatus;
  size?: 'small' | 'medium';
}

export function ComplaintStatusChip({
  status,
  size = 'small',
}: ComplaintStatusChipProps) {
  const { t } = useTranslation();

  return (
    <Chip
      size={size}
      color={STATUS_COLOR_MAP[status] ?? 'default'}
      variant={status === 'CLOSED' || status === 'DUPLICATE' ? 'outlined' : 'filled'}
      label={t(`citizen.statuses.${status}`, status.replace('_', ' '))}
    />
  );
}
