import { useRef, useState } from 'react';
import AddAPhotoOutlinedIcon from '@mui/icons-material/AddAPhotoOutlined';
import DeleteOutlinedIcon from '@mui/icons-material/DeleteOutlined';
import PhotoLibraryOutlinedIcon from '@mui/icons-material/PhotoLibraryOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  IconButton,
  LinearProgress,
  Stack,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

import {
  MAX_IMAGES_PER_COMPLAINT,
  compressComplaintImage,
  type PreparedEvidenceImage,
} from '../utils/imageCompression';

interface PhotoEvidencePickerProps {
  images: PreparedEvidenceImage[];
  uploadProgress: Record<string, number>;
  disabled?: boolean;
  onChange: (nextImages: PreparedEvidenceImage[]) => void;
}

export function PhotoEvidencePicker({
  images,
  uploadProgress,
  disabled = false,
  onChange,
}: PhotoEvidencePickerProps) {
  const { t } = useTranslation();
  const galleryInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const [processing, setProcessing] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleFilesSelected = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) {
      return;
    }

    setErrorMessage(null);
    const remainingSlots = MAX_IMAGES_PER_COMPLAINT - images.length;
    if (remainingSlots <= 0) {
      setErrorMessage(
        t('citizen.photos.maxReached', { max: MAX_IMAGES_PER_COMPLAINT }),
      );
      return;
    }

    const selected = Array.from(fileList).slice(0, remainingSlots);
    setProcessing(true);
    try {
      const prepared: PreparedEvidenceImage[] = [];
      for (const file of selected) {
        const compressed = await compressComplaintImage(file);
        prepared.push(compressed);
      }
      onChange([...images, ...prepared]);
      if (fileList.length > remainingSlots) {
        setErrorMessage(
          t('citizen.photos.maxReached', { max: MAX_IMAGES_PER_COMPLAINT }),
        );
      }
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t('citizen.photos.invalidFile'),
      );
    } finally {
      setProcessing(false);
      if (galleryInputRef.current) {
        galleryInputRef.current.value = '';
      }
      if (cameraInputRef.current) {
        cameraInputRef.current.value = '';
      }
    }
  };

  const handleRemove = (id: string) => {
    const target = images.find((img) => img.id === id);
    if (target?.previewUrl) {
      URL.revokeObjectURL(target.previewUrl);
    }
    onChange(images.filter((img) => img.id !== id));
  };

  return (
    <Stack spacing={1.5}>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
        <Button
          type="button"
          variant="outlined"
          startIcon={<PhotoLibraryOutlinedIcon />}
          disabled={disabled || processing || images.length >= MAX_IMAGES_PER_COMPLAINT}
          onClick={() => galleryInputRef.current?.click()}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.photos.chooseFromDevice')}
        </Button>

        <Button
          type="button"
          variant="outlined"
          startIcon={<AddAPhotoOutlinedIcon />}
          disabled={disabled || processing || images.length >= MAX_IMAGES_PER_COMPLAINT}
          onClick={() => cameraInputRef.current?.click()}
          sx={{ minHeight: 44 }}
        >
          {t('citizen.photos.captureCamera')}
        </Button>
      </Stack>

      <input
        ref={galleryInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple
        hidden
        aria-label={t('citizen.photos.chooseFromDevice')}
        onChange={(e) => void handleFilesSelected(e.target.files)}
      />
      <input
        ref={cameraInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        capture="environment"
        hidden
        aria-label={t('citizen.photos.captureCamera')}
        onChange={(e) => void handleFilesSelected(e.target.files)}
      />

      <Typography variant="caption" color="text.secondary">
        {t('citizen.photos.helper', { max: MAX_IMAGES_PER_COMPLAINT })}
      </Typography>

      {processing && <LinearProgress />}

      {errorMessage && (
        <Alert severity="warning" onClose={() => setErrorMessage(null)}>
          {errorMessage}
        </Alert>
      )}

      {images.length > 0 && (
        <Stack spacing={1.5}>
          {images.map((item) => {
            const pct = uploadProgress[item.id];
            return (
              <Card key={item.id} variant="outlined">
                <CardContent sx={{ py: 1.5, '&:last-child': { pb: 1.5 } }}>
                  <Stack
                    direction="row"
                    spacing={1.5}
                    sx={{ alignItems: 'center', justifyContent: 'space-between' }}
                  >
                    <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', minWidth: 0 }}>
                      <Box
                        component="img"
                        src={item.previewUrl}
                        alt={item.file.name}
                        sx={{
                          width: 64,
                          height: 64,
                          objectFit: 'cover',
                          borderRadius: 1,
                          flexShrink: 0,
                          border: '1px solid',
                          borderColor: 'divider',
                        }}
                      />
                      <Box sx={{ minWidth: 0 }}>
                        <Typography variant="body2" noWrap sx={{ fontWeight: 600 }}>
                          {item.file.name}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {(item.compressedSizeBytes / 1024).toFixed(0)} KB
                        </Typography>
                      </Box>
                    </Stack>

                    <IconButton
                      aria-label={t('citizen.photos.removeImage')}
                      onClick={() => handleRemove(item.id)}
                      disabled={disabled}
                      color="error"
                    >
                      <DeleteOutlinedIcon />
                    </IconButton>
                  </Stack>

                  {typeof pct === 'number' && (
                    <Box sx={{ mt: 1 }}>
                      <LinearProgress variant="determinate" value={pct} />
                    </Box>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </Stack>
      )}
    </Stack>
  );
}
