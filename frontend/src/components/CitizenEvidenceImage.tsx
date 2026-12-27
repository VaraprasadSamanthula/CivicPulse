import { useState } from 'react';
import BrokenImageOutlinedIcon from '@mui/icons-material/BrokenImageOutlined';
import { Box, Stack, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

interface CitizenEvidenceImageProps {
  imageUrl: string;
  alt: string;
  contentType: string;
  fileSizeBytes: number;
}

export function CitizenEvidenceImage({
  imageUrl,
  alt,
  contentType,
  fileSizeBytes,
}: CitizenEvidenceImageProps) {
  const { t } = useTranslation();
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <Stack
        spacing={1}
        sx={{
          p: 2,
          borderRadius: 2,
          border: '1px dashed',
          borderColor: 'divider',
          alignItems: 'center',
          justifyContent: 'center',
          minHeight: 160,
          bgcolor: 'background.default',
        }}
      >
        <BrokenImageOutlinedIcon color="action" />
        <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'center' }}>
          {t('citizen.photos.unavailableNotice')}
        </Typography>
      </Stack>
    );
  }

  return (
    <Box
      sx={{
        borderRadius: 2,
        overflow: 'hidden',
        border: '1px solid',
        borderColor: 'divider',
        bgcolor: 'background.default',
      }}
    >
      <Box
        component="img"
        src={imageUrl}
        alt={alt}
        onError={() => setFailed(true)}
        sx={{
          width: '100%',
          height: 190,
          objectFit: 'cover',
          display: 'block',
        }}
      />
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', px: 1.5, py: 0.75 }}>
        {contentType} • {(fileSizeBytes / 1024).toFixed(0)} KB
      </Typography>
    </Box>
  );
}
