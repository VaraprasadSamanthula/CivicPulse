import { useEffect, useState, type FormEvent } from 'react';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import CheckCircleOutlinedIcon from '@mui/icons-material/CheckCircleOutlined';
import PlayArrowOutlinedIcon from '@mui/icons-material/PlayArrowOutlined';
import WarningAmberOutlinedIcon from '@mui/icons-material/WarningAmberOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  Grid,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useParams } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import {
  fetchWorkerTaskDetail,
  startWorkerTask,
  submitWorkerResolution,
  uploadWorkerResolutionImage,
} from '../api/phase5';
import { CitizenEvidenceImage } from '../components/CitizenEvidenceImage';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { PhotoEvidencePicker } from '../components/PhotoEvidencePicker';
import { ReadOnlyLocationMap } from '../components/ReadOnlyLocationMap';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { WorkerTaskDetail } from '../types/phase5';
import type { PreparedEvidenceImage } from '../utils/imageCompression';

export function WorkerTaskDetailPage() {
  const { t } = useTranslation();
  const { id } = useParams<{ id: string }>();
  const [task, setTask] = useState<WorkerTaskDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [startNotes, setStartNotes] = useState('');
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [exceptionReason, setExceptionReason] = useState('');
  const [selectedPhotos, setSelectedPhotos] = useState<PreparedEvidenceImage[]>([]);
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) {
      return;
    }
    let active = true;
    fetchWorkerTaskDetail(id)
      .then((res) => {
        if (active) {
          setTask(res);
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
  }, [id]);

  if (!id) {
    return <Alert severity="error">{t('citizen.detail.notFound')}</Alert>;
  }

  const handleStartWork = async () => {
    setBusy(true);
    setActionError(null);
    setActionMsg(null);
    try {
      const updated = await startWorkerTask(id, startNotes.trim() || undefined);
      setTask(updated);
      setActionMsg(t('worker.detail.startedSuccess'));
      setStartNotes('');
    } catch (err) {
      setActionError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitResolution = async (e: FormEvent) => {
    e.preventDefault();
    if (!task) return;
    setActionError(null);
    setActionMsg(null);

    if (resolutionNotes.trim().length < 10) {
      setActionError(t('worker.detail.notesMinError'));
      return;
    }
    if (task.requires_resolution_photo && selectedPhotos.length === 0) {
      setActionError(t('worker.detail.photoRequiredError'));
      return;
    }
    if (!task.requires_resolution_photo && selectedPhotos.length === 0 && exceptionReason.trim().length < 10) {
      setActionError(t('worker.detail.exceptionReasonError'));
      return;
    }

    setBusy(true);
    try {
      const uploadedIds: string[] = [];
      for (const item of selectedPhotos) {
        const uploaded = await uploadWorkerResolutionImage(id, item.file, (pct) => {
          setUploadProgress((prev) => ({ ...prev, [item.id]: pct }));
        });
        uploadedIds.push(uploaded.id);
      }

      const updated = await submitWorkerResolution(id, {
        resolution_notes: resolutionNotes.trim(),
        image_ids: uploadedIds,
        photo_exception_reason: exceptionReason.trim() || null,
      });
      setTask(updated);
      setResolutionNotes('');
      setExceptionReason('');
      setSelectedPhotos([]);
      setActionMsg(t('worker.detail.submittedSuccess'));
    } catch (err) {
      setActionError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (error || !task) {
    return (
      <Stack spacing={2}>
        <Alert severity="error">{error ?? t('citizen.detail.notFound')}</Alert>
        <Box>
          <Button
            component={RouterLink}
            to={ROUTE_PATHS.WORKER_TASKS}
            startIcon={<ArrowBackIcon />}
            variant="outlined"
          >
            {t('worker.detail.backToTasks')}
          </Button>
        </Box>
      </Stack>
    );
  }

  return (
    <Stack spacing={3}>
      <Box>
        <Button
          component={RouterLink}
          to={ROUTE_PATHS.WORKER_TASKS}
          startIcon={<ArrowBackIcon />}
          size="small"
          sx={{ mb: 1.5 }}
        >
          {t('worker.detail.backToTasks')}
        </Button>

        <Card>
          <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
            <Stack spacing={2}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1.5}
                sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
              >
                <Typography variant="overline" color="primary">
                  {task.reference_code}
                </Typography>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                  <ComplaintStatusChip status={task.status} size="medium" />
                  <Chip
                    size="small"
                    variant="outlined"
                    label={`${t('citizen.detail.priorityLabel')}: ${t(`priority.${task.priority}`, task.priority)}`}
                  />
                  {task.is_overdue && (
                    <Chip
                      size="small"
                      color="error"
                      icon={<WarningAmberOutlinedIcon />}
                      label={t('citizen.detail.overdueBadge')}
                    />
                  )}
                </Stack>
              </Stack>

              <Typography variant="h4" component="h1">
                {task.title}
              </Typography>
              <Typography variant="body1" sx={{ whiteSpace: 'pre-line' }}>
                {task.description}
              </Typography>

              {task.notes && (
                <Alert severity="info">
                  <strong>{t('worker.tasks.instructionsLabel')}:</strong> {task.notes}
                </Alert>
              )}

              <Typography variant="body2" color="text.secondary">
                {task.category_name} • {task.department_name}
                {task.address_text ? ` • ${task.address_text}` : ''}
              </Typography>
            </Stack>
          </CardContent>
        </Card>
      </Box>

      {actionError && <Alert severity="error">{actionError}</Alert>}
      {actionMsg && <Alert severity="success">{actionMsg}</Alert>}

      <Grid container spacing={3}>
        <Grid size={{ xs: 12, md: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">{t('citizen.reportForm.sectionLocation')}</Typography>
                <ReadOnlyLocationMap latitude={task.latitude} longitude={task.longitude} />
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">{t('citizen.detail.reportedPhotosTitle')}</Typography>
                <Divider />
                {task.reported_images.length === 0 ? (
                  <Alert severity="info">{t('citizen.detail.noPhotos')}</Alert>
                ) : (
                  <Grid container spacing={2}>
                    {task.reported_images.map((img, idx) => (
                      <Grid key={img.id} size={{ xs: 12, sm: 6 }}>
                        <CitizenEvidenceImage
                          imageUrl={img.image_url}
                          alt={`${task.reference_code} citizen photo ${idx + 1}`}
                          contentType={img.content_type}
                          fileSizeBytes={img.file_size_bytes}
                        />
                      </Grid>
                    ))}
                  </Grid>
                )}
              </Stack>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Action Area: Start Work or Submit Resolution Evidence */}
      {task.status === 'ASSIGNED' && (
        <Card>
          <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
            <Stack spacing={2}>
              <Typography variant="h6">{t('worker.detail.startWorkHeading')}</Typography>
              <TextField
                label={t('worker.detail.startNotesLabel')}
                value={startNotes}
                onChange={(e) => setStartNotes(e.target.value)}
                fullWidth
              />
              <Box>
                <Button
                  variant="contained"
                  size="large"
                  startIcon={<PlayArrowOutlinedIcon />}
                  disabled={busy}
                  onClick={() => void handleStartWork()}
                  sx={{ minHeight: 48 }}
                >
                  {t('worker.detail.startWorkButton')}
                </Button>
              </Box>
            </Stack>
          </CardContent>
        </Card>
      )}

      {task.status === 'IN_PROGRESS' && (
        <Card>
          <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
            <Stack
              component="form"
              onSubmit={(e) => void handleSubmitResolution(e)}
              spacing={2.5}
            >
              <Typography variant="h6">{t('worker.detail.submitResolutionHeading')}</Typography>
              <Typography variant="body2" color="text.secondary">
                {task.requires_resolution_photo
                  ? t('worker.detail.photoRequiredHelper')
                  : t('worker.detail.photoOptionalHelper')}
              </Typography>

              <PhotoEvidencePicker
                images={selectedPhotos}
                uploadProgress={uploadProgress}
                disabled={busy}
                onChange={setSelectedPhotos}
              />

              {!task.requires_resolution_photo && selectedPhotos.length === 0 && (
                <TextField
                  label={t('worker.detail.photoExceptionLabel')}
                  multiline
                  minRows={2}
                  value={exceptionReason}
                  onChange={(e) => setExceptionReason(e.target.value)}
                  fullWidth
                />
              )}

              <TextField
                required
                multiline
                minRows={3}
                label={t('worker.detail.resolutionNotesLabel')}
                value={resolutionNotes}
                onChange={(e) => setResolutionNotes(e.target.value)}
                slotProps={{ htmlInput: { maxLength: 3000 } }}
                fullWidth
              />

              <Box>
                <Button
                  type="submit"
                  variant="contained"
                  color="success"
                  size="large"
                  startIcon={<CheckCircleOutlinedIcon />}
                  disabled={busy}
                  sx={{ minHeight: 48 }}
                >
                  {t('worker.detail.submitVerificationButton')}
                </Button>
              </Box>
            </Stack>
          </CardContent>
        </Card>
      )}

      {task.status === 'PENDING_VERIFICATION' && (
        <Alert severity="info">{t('worker.detail.awaitingAdminReview')}</Alert>
      )}

      {task.resolution_submissions.length > 0 && (
        <Card>
          <CardContent>
            <Stack spacing={2}>
              <Typography variant="h6">{t('worker.detail.submissionHistoryHeading')}</Typography>
              <Divider />
              {task.resolution_submissions.map((sub) => (
                <Card key={sub.id} variant="outlined">
                  <CardContent>
                    <Stack spacing={1}>
                      <Stack
                        direction="row"
                        spacing={1}
                        sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                      >
                        <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                          {t('worker.detail.attemptLabel', { num: sub.attempt_number })}
                        </Typography>
                        <Chip
                          size="small"
                          label={sub.status}
                          color={
                            sub.status === 'APPROVED'
                              ? 'success'
                              : sub.status === 'REJECTED'
                                ? 'error'
                                : 'warning'
                          }
                        />
                      </Stack>
                      <Typography variant="body2">{sub.resolution_notes}</Typography>
                      {sub.review_notes && (
                        <Alert severity={sub.status === 'REJECTED' ? 'warning' : 'success'}>
                          <strong>{t('worker.detail.adminReviewLabel')}:</strong>{' '}
                          {sub.review_notes}
                        </Alert>
                      )}
                      {sub.images.length > 0 && (
                        <Grid container spacing={1.5}>
                          {sub.images.map((img, idx) => (
                            <Grid key={img.id} size={{ xs: 6, sm: 4 }}>
                              <CitizenEvidenceImage
                                imageUrl={img.image_url}
                                alt={`Attempt ${sub.attempt_number} photo ${idx + 1}`}
                                contentType={img.content_type}
                                fileSizeBytes={img.file_size_bytes}
                              />
                            </Grid>
                          ))}
                        </Grid>
                      )}
                    </Stack>
                  </CardContent>
                </Card>
              ))}
            </Stack>
          </CardContent>
        </Card>
      )}
    </Stack>
  );
}
