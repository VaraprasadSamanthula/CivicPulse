import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import CheckOutlinedIcon from '@mui/icons-material/CheckOutlined';
import CloseOutlinedIcon from '@mui/icons-material/CloseOutlined';
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import type { CategorySuggestionResponse } from '../types/complaints';

interface CategorySuggestionPanelProps {
  loading: boolean;
  error: string | null;
  result: CategorySuggestionResponse | null;
  selectedCategoryId: string;
  dismissed: boolean;
  canRequestManual: boolean;
  onRequestRefresh: () => void;
  onApplyCategory: (categoryId: string) => void;
  onDismiss: () => void;
}

export function CategorySuggestionPanel({
  loading,
  error,
  result,
  selectedCategoryId,
  dismissed,
  canRequestManual,
  onRequestRefresh,
  onApplyCategory,
  onDismiss,
}: CategorySuggestionPanelProps) {
  const { t, i18n } = useTranslation();

  if (dismissed) {
    return (
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <Button
          type="button"
          size="small"
          variant="text"
          startIcon={<AutoAwesomeOutlinedIcon fontSize="small" />}
          disabled={!canRequestManual || loading}
          onClick={onRequestRefresh}
        >
          {t('citizen.aiCategory.showButton')}
        </Button>
      </Stack>
    );
  }

  return (
    <Box
      sx={{
        p: 1.75,
        borderRadius: 2,
        border: '1px solid',
        borderColor: 'divider',
        bgcolor: 'background.default',
      }}
    >
      <Stack spacing={1.25}>
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1}
          sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
        >
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <AutoAwesomeOutlinedIcon color="primary" fontSize="small" />
            <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
              {t('citizen.aiCategory.heading')}
            </Typography>
            <Chip size="small" label={t('citizen.aiCategory.advisoryBadge')} variant="outlined" />
          </Stack>

          <Stack direction="row" spacing={1}>
            <Button
              type="button"
              size="small"
              variant="text"
              disabled={!canRequestManual || loading}
              onClick={onRequestRefresh}
            >
              {t('citizen.aiCategory.refreshButton')}
            </Button>
            {result && (
              <Button
                type="button"
                size="small"
                variant="text"
                color="secondary"
                startIcon={<CloseOutlinedIcon fontSize="small" />}
                onClick={onDismiss}
              >
                {t('citizen.aiCategory.ignoreButton')}
              </Button>
            )}
          </Stack>
        </Stack>

        {loading && (
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <CircularProgress size={16} />
            <Typography variant="body2" color="text.secondary">
              {t('citizen.aiCategory.analyzing')}
            </Typography>
          </Stack>
        )}

        {!loading && error && (
          <Alert severity="info" sx={{ py: 0.5 }}>
            {error}
          </Alert>
        )}

        {!loading && !result && !error && (
          <Typography variant="body2" color="text.secondary">
            {t('citizen.aiCategory.promptHelper')}
          </Typography>
        )}

        {!loading && result && (
          <Stack spacing={1.25}>
            <Alert severity={result.is_uncertain ? 'warning' : 'info'} sx={{ py: 0.5 }}>
              {i18n.language === 'te' ? result.status_message_te : result.status_message}
            </Alert>

            {result.suggestions.map((item) => {
              const displayName =
                i18n.language === 'te' && item.category_name_te
                  ? item.category_name_te
                  : item.category_name;
              const isApplied = selectedCategoryId === item.category_id;
              const bandColor =
                item.confidence_band === 'high'
                  ? 'success'
                  : item.confidence_band === 'medium'
                    ? 'primary'
                    : 'default';

              return (
                <Box
                  key={item.category_id}
                  sx={{
                    p: 1.5,
                    borderRadius: 1.5,
                    border: '1px solid',
                    borderColor: isApplied ? 'primary.main' : 'divider',
                    bgcolor: 'background.paper',
                  }}
                >
                  <Stack spacing={1}>
                    <Stack
                      direction={{ xs: 'column', sm: 'row' }}
                      spacing={1}
                      sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
                    >
                      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
                        <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                          {displayName}
                        </Typography>
                        {item.department_name && (
                          <Chip size="small" variant="outlined" label={item.department_name} />
                        )}
                        <Chip
                          size="small"
                          color={bandColor}
                          label={t('citizen.aiCategory.confidenceChip', {
                            band: t(`citizen.aiCategory.band.${item.confidence_band}`, item.confidence_band),
                            pct: Math.round(item.confidence * 100),
                          })}
                        />
                      </Stack>

                      <Button
                        type="button"
                        size="small"
                        variant={isApplied ? 'outlined' : 'contained'}
                        color="primary"
                        startIcon={isApplied ? <CheckOutlinedIcon /> : undefined}
                        disabled={isApplied}
                        onClick={() => onApplyCategory(item.category_id)}
                        sx={{ minHeight: 36 }}
                      >
                        {isApplied
                          ? t('citizen.aiCategory.appliedButton')
                          : t('citizen.aiCategory.applyButton')}
                      </Button>
                    </Stack>

                    <Typography variant="body2" color="text.secondary">
                      {i18n.language === 'te' ? item.explanation_te : item.explanation}
                    </Typography>

                    {item.matched_signals.length > 0 && (
                      <Stack direction="row" spacing={0.5} useFlexGap sx={{ flexWrap: 'wrap' }}>
                        {item.matched_signals.map((kw) => (
                          <Chip key={kw} size="small" variant="outlined" label={kw} />
                        ))}
                      </Stack>
                    )}
                  </Stack>
                </Box>
              );
            })}
          </Stack>
        )}
      </Stack>
    </Box>
  );
}
