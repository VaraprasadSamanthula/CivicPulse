import { useEffect, useState, type FormEvent } from 'react';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import PublicOutlinedIcon from '@mui/icons-material/PublicOutlined';
import ReplayOutlinedIcon from '@mui/icons-material/ReplayOutlined';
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
  Rating,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useParams } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import {
  fetchComplaintDetail,
  requestComplaintReopen,
  submitComplaintFeedback,
  uploadComplaintImage,
} from '../api/complaints';
import { CitizenEvidenceImage } from '../components/CitizenEvidenceImage';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { PhotoEvidencePicker } from '../components/PhotoEvidencePicker';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { ComplaintDetail } from '../types/complaints';
import type { PreparedEvidenceImage } from '../utils/imageCompression';

export function ComplaintDetailPage() {
  const { t } = useTranslation();
  const { id } = useParams<{ id: string }>();
  const [complaint, setComplaint] = useState<ComplaintDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [rating, setRating] = useState<number>(5);
  const [feedbackComment, setFeedbackComment] = useState('');
  const [feedbackBusy, setFeedbackBusy] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const [reopenReason, setReopenReason] = useState('');
  const [reopenImages, setReopenImages] = useState<PreparedEvidenceImage[]>([]);
  const [reopenProgress, setReopenProgress] = useState<Record<string, number>>({});
  const [reopenBusy, setReopenBusy] = useState(false);
  const [reopenMsg, setReopenMsg] = useState<string | null>(null);

  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) {
      return;
    }
    let active = true;
    fetchComplaintDetail(id)
      .then((data) => {
        if (active) {
          setComplaint(data);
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
    return (
      <Stack spacing={2}>
        <Alert severity="error">{t('citizen.detail.notFound')}</Alert>
        <Box>
          <Button
            component={RouterLink}
            to={ROUTE_PATHS.CITIZEN_COMPLAINTS}
            startIcon={<ArrowBackIcon />}
            variant="outlined"
          >
            {t('citizen.detail.backToList')}
          </Button>
        </Box>
      </Stack>
    );
  }

  const reloadDetail = async () => {
    try {
      const updated = await fetchComplaintDetail(id);
      setComplaint(updated);
    } catch {
      // Non-blocking refresh
    }
  };

  const handleSubmitFeedback = async (e: FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setFeedbackMsg(null);
    setFeedbackBusy(true);
    try {
      await submitComplaintFeedback(id, {
        rating,
        comment: feedbackComment.trim() || null,
      });
      setFeedbackMsg(t('citizen.feedback.submittedSuccess'));
      setFeedbackComment('');
      await reloadDetail();
    } catch (err) {
      setActionError(getApiErrorMessage(err));
    } finally {
      setFeedbackBusy(false);
    }
  };

  const handleRequestReopen = async (e: FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setReopenMsg(null);
    if (reopenReason.trim().length < 10) {
      setActionError(t('citizen.reopen.reasonMin'));
      return;
    }
    setReopenBusy(true);
    try {
      for (const img of reopenImages) {
        await uploadComplaintImage(id, img.file, (pct) =>
          setReopenProgress((prev) => ({ ...prev, [img.id]: pct })),
        );
      }
      await requestComplaintReopen(id, { reason: reopenReason.trim() });
      setReopenMsg(t('citizen.reopen.requestedSuccess'));
      setReopenReason('');
      setReopenImages([]);
      await reloadDetail();
    } catch (err) {
      setActionError(getApiErrorMessage(err));
    } finally {
      setReopenBusy(false);
    }
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (error || !complaint) {
    return (
      <Stack spacing={2}>
        <Alert severity="error">{error ?? t('citizen.detail.notFound')}</Alert>
        <Box>
          <Button
            component={RouterLink}
            to={ROUTE_PATHS.CITIZEN_COMPLAINTS}
            startIcon={<ArrowBackIcon />}
            variant="outlined"
          >
            {t('citizen.detail.backToList')}
          </Button>
        </Box>
      </Stack>
    );
  }

  const reportedImages = complaint.images.filter(
    (img) => img.purpose === 'REPORTED_EVIDENCE',
  );
  const resolutionImages = complaint.images.filter(
    (img) => img.purpose === 'RESOLUTION_EVIDENCE',
  );

  return (
    <Stack spacing={3}>
      <Box>
        <Button
          component={RouterLink}
          to={ROUTE_PATHS.CITIZEN_COMPLAINTS}
          startIcon={<ArrowBackIcon />}
          size="small"
          sx={{ mb: 1.5 }}
        >
          {t('citizen.detail.backToList')}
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
                  {complaint.reference_code}
                </Typography>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
                  <ComplaintStatusChip status={complaint.status} size="medium" />
                  <Chip
                    size="small"
                    variant="outlined"
                    label={`${t('citizen.detail.priorityLabel')}: ${t(`priority.${complaint.priority}`, complaint.priority)}`}
                  />
                  {complaint.is_overdue && (
                    <Chip
                      size="small"
                      color="error"
                      icon={<WarningAmberOutlinedIcon />}
                      label={t('citizen.detail.overdueBadge')}
                    />
                  )}
                  <Chip
                    size="small"
                    variant="outlined"
                    icon={complaint.is_community_visible ? <PublicOutlinedIcon /> : <LockOutlinedIcon />}
                    label={
                      complaint.is_community_visible
                        ? t('citizen.detail.communityShared')
                        : t('citizen.detail.privateOnly')
                    }
                  />
                </Stack>
              </Stack>

              <Typography variant="h4" component="h1">
                {complaint.title}
              </Typography>

              <Typography variant="body1" sx={{ whiteSpace: 'pre-line' }}>
                {complaint.description}
              </Typography>

              {complaint.rejected_reason && (
                <Alert severity="warning">
                  <strong>{t('citizen.detail.rejectedReasonLabel')}:</strong>{' '}
                  {complaint.rejected_reason}
                </Alert>
              )}

              {complaint.duplicate_link_reason && (
                <Alert severity="info">
                  <strong>{t('citizen.detail.duplicateLinkLabel')}:</strong>{' '}
                  {complaint.duplicate_link_reason}
                </Alert>
              )}

              {complaint.approved_resolution_notes && (
                <Alert severity="success">
                  <strong>{t('citizen.detail.approvedResolutionNotes')}:</strong>{' '}
                  {complaint.approved_resolution_notes}
                </Alert>
              )}

              <Divider />

              <Grid container spacing={2}>
                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.reportForm.categoryLabel')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {complaint.category_name}
                  </Typography>
                </Grid>

                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.reportForm.routedDepartment')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {complaint.department_name ?? t('citizen.unassignedDepartment')}
                  </Typography>
                </Grid>

                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.detail.coordinatesLabel')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {complaint.latitude.toFixed(5)}, {complaint.longitude.toFixed(5)}
                  </Typography>
                </Grid>

                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.detail.targetDueLabel')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {complaint.due_at
                      ? new Date(complaint.due_at).toLocaleString()
                      : t('citizen.detail.notScheduled')}
                  </Typography>
                </Grid>
              </Grid>

              {complaint.address_text && (
                <Typography variant="body2" color="text.secondary">
                  <strong>{t('citizen.reportForm.addressLabel')}:</strong>{' '}
                  {complaint.address_text}
                </Typography>
              )}

              <Typography variant="caption" color="text.secondary">
                {t('citizen.detail.submittedAt')}:{' '}
                {new Date(complaint.created_at).toLocaleString()}
              </Typography>
            </Stack>
          </CardContent>
        </Card>
      </Box>

      {actionError && <Alert severity="error">{actionError}</Alert>}
      {feedbackMsg && <Alert severity="success">{feedbackMsg}</Alert>}
      {reopenMsg && <Alert severity="success">{reopenMsg}</Alert>}

      <Grid container spacing={3}>
        <Grid size={{ xs: 12, md: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
              <Stack spacing={2}>
                <Typography variant="h6">
                  {t('citizen.detail.timelineHeading')}
                </Typography>
                <Divider />
                {complaint.status_history.length === 0 ? (
                  <Alert severity="info">{t('citizen.dashboard.emptyUpdates')}</Alert>
                ) : (
                  <Stack spacing={1.5}>
                    {complaint.status_history.map((entry) => (
                      <Box
                        key={entry.id}
                        sx={{
                          p: 1.5,
                          borderRadius: 1.5,
                          border: '1px solid',
                          borderColor: 'divider',
                        }}
                      >
                        <Stack spacing={0.75}>
                          <Stack
                            direction="row"
                            spacing={1}
                            sx={{ justifyContent: 'space-between', alignItems: 'center' }}
                          >
                            <ComplaintStatusChip status={entry.new_status} />
                            <Typography variant="caption" color="text.secondary">
                              {new Date(entry.created_at).toLocaleString()}
                            </Typography>
                          </Stack>
                          {entry.remarks && (
                            <Typography variant="body2">{entry.remarks}</Typography>
                          )}
                        </Stack>
                      </Box>
                    ))}
                  </Stack>
                )}
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        <Grid size={{ xs: 12, md: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
              <Stack spacing={2}>
                <Typography variant="h6">
                  {t('citizen.detail.photosHeading')}
                </Typography>
                <Divider />
                {reportedImages.length === 0 && resolutionImages.length === 0 ? (
                  <Alert severity="info">{t('citizen.detail.noPhotos')}</Alert>
                ) : (
                  <Stack spacing={2}>
                    {reportedImages.length > 0 && (
                      <Box>
                        <Typography variant="subtitle2" sx={{ mb: 1, fontWeight: 700 }}>
                          {t('citizen.detail.reportedPhotosTitle')}
                        </Typography>
                        <Grid container spacing={2}>
                          {reportedImages.map((img, idx) => (
                            <Grid key={img.id} size={{ xs: 12, sm: 6 }}>
                              <CitizenEvidenceImage
                                imageUrl={img.image_url}
                                alt={`${complaint.reference_code} reported ${idx + 1}`}
                                contentType={img.content_type}
                                fileSizeBytes={img.file_size_bytes}
                              />
                            </Grid>
                          ))}
                        </Grid>
                      </Box>
                    )}

                    {resolutionImages.length > 0 && (
                      <Box>
                        <Typography variant="subtitle2" sx={{ mb: 1, fontWeight: 700 }}>
                          {t('citizen.detail.resolutionPhotosTitle')}
                        </Typography>
                        <Grid container spacing={2}>
                          {resolutionImages.map((img, idx) => (
                            <Grid key={img.id} size={{ xs: 12, sm: 6 }}>
                              <CitizenEvidenceImage
                                imageUrl={img.image_url}
                                alt={`${complaint.reference_code} resolution ${idx + 1}`}
                                contentType={img.content_type}
                                fileSizeBytes={img.file_size_bytes}
                              />
                            </Grid>
                          ))}
                        </Grid>
                      </Box>
                    )}
                  </Stack>
                )}
              </Stack>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Citizen Feedback & Reopening Sections */}
      {(complaint.can_submit_feedback || (complaint.feedback_entries?.length ?? 0) > 0) && (
        <Card>
          <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
            <Stack spacing={2}>
              <Typography variant="h6">{t('citizen.feedback.heading')}</Typography>
              <Divider />

              {complaint.can_submit_feedback && (
                <Stack
                  component="form"
                  onSubmit={(e) => void handleSubmitFeedback(e)}
                  spacing={2}
                >
                  <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
                    <Typography variant="body2">{t('citizen.feedback.ratingLabel')}:</Typography>
                    <Rating
                      value={rating}
                      onChange={(_e, nextVal) => {
                        if (nextVal) setRating(nextVal);
                      }}
                    />
                  </Stack>
                  <TextField
                    label={t('citizen.feedback.commentLabel')}
                    multiline
                    minRows={2}
                    value={feedbackComment}
                    onChange={(e) => setFeedbackComment(e.target.value)}
                    slotProps={{ htmlInput: { maxLength: 2000 } }}
                    fullWidth
                  />
                  <Box>
                    <Button type="submit" variant="contained" disabled={feedbackBusy}>
                      {t('citizen.feedback.submitButton')}
                    </Button>
                  </Box>
                </Stack>
              )}

              {complaint.feedback_entries?.map((fb) => (
                <Box
                  key={fb.id}
                  sx={{ p: 1.5, borderRadius: 1.5, border: '1px solid', borderColor: 'divider' }}
                >
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 0.5 }}>
                    <Rating value={fb.rating} readOnly size="small" />
                    <Typography variant="caption" color="text.secondary">
                      {new Date(fb.created_at).toLocaleString()}
                    </Typography>
                  </Stack>
                  {fb.comment && <Typography variant="body2">{fb.comment}</Typography>}
                </Box>
              ))}
            </Stack>
          </CardContent>
        </Card>
      )}

      {(complaint.can_request_reopen || (complaint.reopen_requests?.length ?? 0) > 0) && (
        <Card>
          <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
            <Stack spacing={2}>
              <Typography variant="h6">{t('citizen.reopen.heading')}</Typography>
              <Divider />

              {complaint.can_request_reopen && (
                <Stack
                  component="form"
                  onSubmit={(e) => void handleRequestReopen(e)}
                  spacing={2}
                >
                  <TextField
                    label={t('citizen.reopen.reasonLabel')}
                    multiline
                    minRows={3}
                    required
                    value={reopenReason}
                    onChange={(e) => setReopenReason(e.target.value)}
                    helperText={t('citizen.reopen.reasonHelper')}
                    slotProps={{ htmlInput: { maxLength: 2000 } }}
                    fullWidth
                  />
                  <PhotoEvidencePicker
                    images={reopenImages}
                    uploadProgress={reopenProgress}
                    disabled={reopenBusy}
                    onChange={setReopenImages}
                  />
                  <Box>
                    <Button
                      type="submit"
                      variant="outlined"
                      color="warning"
                      startIcon={<ReplayOutlinedIcon />}
                      disabled={reopenBusy}
                    >
                      {t('citizen.reopen.submitButton')}
                    </Button>
                  </Box>
                </Stack>
              )}

              {complaint.reopen_requests?.map((req) => (
                <Box
                  key={req.id}
                  sx={{ p: 1.5, borderRadius: 1.5, border: '1px solid', borderColor: 'divider' }}
                >
                  <Stack
                    direction="row"
                    spacing={1}
                    sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 0.5 }}
                  >
                    <Chip
                      size="small"
                      label={req.status}
                      color={
                        req.status === 'APPROVED'
                          ? 'success'
                          : req.status === 'REJECTED'
                            ? 'error'
                            : 'warning'
                      }
                    />
                    <Typography variant="caption" color="text.secondary">
                      {new Date(req.created_at).toLocaleString()}
                    </Typography>
                  </Stack>
                  <Typography variant="body2">{req.reason}</Typography>
                  {req.review_reason && (
                    <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
                      {t('citizen.reopen.adminDecisionNote')}: {req.review_reason}
                    </Typography>
                  )}
                </Box>
              ))}
            </Stack>
          </CardContent>
        </Card>
      )}
    </Stack>
  );
}
