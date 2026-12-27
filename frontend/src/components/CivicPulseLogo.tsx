import { Box, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

interface CivicPulseLogoProps {
  compact?: boolean;
}

export function CivicPulseLogo({ compact = false }: CivicPulseLogoProps) {
  const { t } = useTranslation();

  return (
    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 1.25 }}>
      <Box
        component="svg"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 32 32"
        aria-hidden="true"
        sx={{ width: compact ? 28 : 32, height: compact ? 28 : 32, flexShrink: 0 }}
      >
        <rect width="32" height="32" rx="8" fill="#1D4ED8" />
        <path
          d="M16 5.5L7.5 9.25V15.5C7.5 20.85 11.12 25.82 16 27.25C20.88 25.82 24.5 20.85 24.5 15.5V9.25L16 5.5Z"
          stroke="#FFFFFF"
          strokeWidth="2"
          strokeLinejoin="round"
          fill="none"
        />
        <path
          d="M10.5 16.5H13L14.75 13L17.25 19.5L19 16.5H21.5"
          stroke="#FFFFFF"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
      </Box>
      <Box>
        <Typography
          variant={compact ? 'subtitle1' : 'h6'}
          component="span"
          sx={{
            fontWeight: 700,
            color: 'text.primary',
            letterSpacing: '-0.015em',
            display: 'block',
            lineHeight: 1.1,
          }}
        >
          {t('common.appName')}
        </Typography>
        {!compact && (
          <Typography
            variant="caption"
            sx={{ color: 'text.secondary', display: 'block', lineHeight: 1.2 }}
          >
            {t('common.shortSubtitle')}
          </Typography>
        )}
      </Box>
    </Box>
  );
}
