import ThumbUpOffAltIcon from '@mui/icons-material/ThumbUpOffAlt';
import ThumbUpAltIcon from '@mui/icons-material/ThumbUpAlt';
import {
  Alert,
  Button,
  Card,
  CardContent,
  Chip,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import { ComplaintStatusChip } from './ComplaintStatusChip';
import type { DuplicateSuggestionItem } from '../types/complaints';

interface DuplicateSuggestionsPanelProps {
  suggestions: DuplicateSuggestionItem[];
  radiusMeters: number;
  submittingSupportId: string | null;
  submittingComplaint: boolean;
  onToggleSupport: (item: DuplicateSuggestionItem) => void;
  onContinueSeparate: () => void;
}

export function DuplicateSuggestionsPanel({
  suggestions,
  radiusMeters,
  submittingSupportId,
  submittingComplaint,
  onToggleSupport,
  onContinueSeparate,
}: DuplicateSuggestionsPanelProps) {
  const { t } = useTranslation();

  if (suggestions.length === 0) {
    return null;
  }

  return (
    <Card variant="outlined" sx={{ borderColor: 'warning.main', bgcolor: '#FFFBEB' }}>
      <CardContent>
        <Stack spacing={2}>
          <Alert severity="info">
            <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
              {t('citizen.duplicates.heading', { radius: radiusMeters })}
            </Typography>
            <Typography variant="body2">
              {t('citizen.duplicates.subtitle')}
            </Typography>
          </Alert>

          <Stack spacing={1.5}>
            {suggestions.map((item) => (
              <Card key={item.complaint_id} variant="outlined" sx={{ bgcolor: 'background.paper' }}>
                <CardContent>
                  <Stack spacing={1.25}>
                    <Stack
                      direction={{ xs: 'column', sm: 'row' }}
                      spacing={1}
                      sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                    >
                      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                        <Chip size="small" label={item.category_name} color="primary" variant="outlined" />
                        {item.category_match === false && (
                          <Chip
                            size="small"
                            label={t('citizen.duplicates.relatedCategory')}
                            color="secondary"
                            variant="outlined"
                          />
                        )}
                        <ComplaintStatusChip status={item.status} />
                        <Chip size="small" label={item.distance_range_label} variant="outlined" />
                        {typeof item.similarity_score === 'number' && item.similarity_score > 0 && (
                          <Chip
                            size="small"
                            label={t('citizen.duplicates.textSimilarityBadge', {
                              pct: Math.round(item.similarity_score * 100),
                            })}
                            variant="outlined"
                          />
                        )}
                      </Stack>
                      <Typography variant="caption" color="text.secondary">
                        {t('citizen.supportCountLabel', { count: item.support_count })}
                      </Typography>
                    </Stack>

                    <Typography variant="body2" sx={{ fontWeight: 600 }}>
                      {item.approx_area_label}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      {item.reason}
                    </Typography>
                    {item.match_reasons && item.match_reasons.length > 0 && (
                      <Stack direction="row" spacing={0.75} useFlexGap sx={{ flexWrap: 'wrap' }}>
                        {item.match_reasons.map((r) => (
                          <Chip key={r} size="small" variant="outlined" label={r} />
                        ))}
                      </Stack>
                    )}

                    <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                      {item.is_own_complaint ? (
                        <Chip size="small" label={t('citizen.yourOwnReport')} />
                      ) : (
                        <Button
                          type="button"
                          size="small"
                          variant={item.viewer_has_supported ? 'contained' : 'outlined'}
                          color="primary"
                          startIcon={
                            item.viewer_has_supported ? (
                              <ThumbUpAltIcon />
                            ) : (
                              <ThumbUpOffAltIcon />
                            )
                          }
                          disabled={
                            (!item.can_support && !item.viewer_has_supported) ||
                            submittingSupportId === item.complaint_id
                          }
                          onClick={() => onToggleSupport(item)}
                          sx={{ minHeight: 40 }}
                        >
                          {item.viewer_has_supported
                            ? t('citizen.withdrawSupport')
                            : t('citizen.supportExisting')}
                        </Button>
                      )}
                    </Stack>
                  </Stack>
                </CardContent>
              </Card>
            ))}
          </Stack>

          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ justifyContent: 'flex-end' }}>
            <Button
              type="button"
              variant="contained"
              disabled={submittingComplaint}
              onClick={onContinueSeparate}
              sx={{ minHeight: 44 }}
            >
              {submittingComplaint
                ? t('citizen.reportForm.submitting')
                : t('citizen.duplicates.continueSeparate')}
            </Button>
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}
