import { useEffect, useState } from 'react';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import CheckCircleOutlinedIcon from '@mui/icons-material/CheckCircleOutlined';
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
  LinearProgress,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink, useParams } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import {
  assignAdminComplaint,
  decideAdminReopen,
  fetchAdminComplaintDetail,
  fetchAdminDepartments,
  fetchAdminWorkers,
  linkAdminDuplicate,
  triageAdminComplaint,
  unlinkAdminDuplicate,
  updateAdminDueDate,
  updateAdminPriority,
  verifyAdminResolution,
} from '../api/phase5';
import { CitizenEvidenceImage } from '../components/CitizenEvidenceImage';
import { ComplaintStatusChip } from '../components/ComplaintStatusChip';
import { ReadOnlyLocationMap } from '../components/ReadOnlyLocationMap';
import { ROUTE_PATHS } from '../routes/routePaths';
import type { ComplaintPriority } from '../types/complaints';
import type {
  AdminComplaintDetail,
  DepartmentManageItem,
  FieldWorkerManageItem,
} from '../types/phase5';

const PRIORITIES: ComplaintPriority[] = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'];

export function AdminComplaintDetailPage() {
  const { t } = useTranslation();
  const { id } = useParams<{ id: string }>();

  const [detail, setDetail] = useState<AdminComplaintDetail | null>(null);
  const [departments, setDepartments] = useState<DepartmentManageItem[]>([]);
  const [workers, setWorkers] = useState<FieldWorkerManageItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Form states
  const [internalNotes, setInternalNotes] = useState('');
  const [rejectReason, setRejectReason] = useState('');
  const [confirmedSeverity, setConfirmedSeverity] = useState<ComplaintPriority>('MEDIUM');
  const [overridePriority, setOverridePriority] = useState<ComplaintPriority>('MEDIUM');
  const [priorityReason, setPriorityReason] = useState('');

  const [assignDeptId, setAssignDeptId] = useState('');
  const [assignWorkerId, setAssignWorkerId] = useState('');
  const [assignNotes, setAssignNotes] = useState('');
  const [reassignReason, setReassignReason] = useState('');

  const [verifyReason, setVerifyReason] = useState('');
  const [reopenDecisionReason, setReopenDecisionReason] = useState('');
  const [canonicalId, setCanonicalId] = useState('');
  const [dupReason, setDupReason] = useState('');
  const [dueDateInput, setDueDateInput] = useState('');
  const [dueDateReason, setDueDateReason] = useState('');

  const syncFormState = (nextDetail: AdminComplaintDetail) => {
    setDetail(nextDetail);
    setInternalNotes(nextDetail.internal_notes ?? '');
    setConfirmedSeverity(nextDetail.confirmed_severity ?? nextDetail.priority);
    setOverridePriority(nextDetail.priority);
    setAssignDeptId(nextDetail.department_id ?? '');
    if (nextDetail.due_at) {
      setDueDateInput(nextDetail.due_at.slice(0, 16));
    }
  };

  useEffect(() => {
    if (!id) {
      return;
    }
    let active = true;
    Promise.all([
      fetchAdminComplaintDetail(id),
      fetchAdminDepartments(),
      fetchAdminWorkers(),
    ])
      .then(([comp, depts, wList]) => {
        if (active) {
          syncFormState(comp);
          setDepartments(depts.filter((d) => d.is_active));
          setWorkers(wList.filter((w) => w.is_active));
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

  const runAction = async (
    fn: () => Promise<AdminComplaintDetail>,
    successText: string,
  ) => {
    setBusy(true);
    setActionError(null);
    setActionMsg(null);
    try {
      const updated = await fn();
      syncFormState(updated);
      setActionMsg(successText);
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

  if (error || !detail) {
    return (
      <Stack spacing={2}>
        <Alert severity="error">{error ?? t('citizen.detail.notFound')}</Alert>
        <Box>
          <Button
            component={RouterLink}
            to={ROUTE_PATHS.ADMIN_COMPLAINTS}
            startIcon={<ArrowBackIcon />}
            variant="outlined"
          >
            {t('admin.actions.backToQueue')}
          </Button>
        </Box>
      </Stack>
    );
  }

  const eligibleWorkers = workers
    .filter((w) => !assignDeptId || w.department_id === assignDeptId)
    .sort((a, b) => a.active_task_count - b.active_task_count);

  const hasActiveAssignment = detail.assignments.some((a) => a.is_active);
  const pendingSubmission = detail.resolution_submissions.find(
    (s) => s.status === 'PENDING_VERIFICATION',
  );
  const pendingReopen = detail.reopen_requests.find((r) => r.status === 'PENDING');
  const reportedImages = detail.images.filter((i) => i.purpose === 'REPORTED_EVIDENCE');
  const resolutionImages = detail.images.filter((i) => i.purpose === 'RESOLUTION_EVIDENCE');

  return (
    <Stack spacing={3}>
      <Box>
        <Button
          component={RouterLink}
          to={ROUTE_PATHS.ADMIN_COMPLAINTS}
          startIcon={<ArrowBackIcon />}
          size="small"
          sx={{ mb: 1.5 }}
        >
          {t('admin.actions.backToQueue')}
        </Button>

        <Card>
          <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
            <Stack spacing={2}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}
              >
                <Typography variant="overline" color="primary">
                  {detail.reference_code}
                </Typography>
                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                  <ComplaintStatusChip status={detail.status} size="medium" />
                  <Chip
                    size="small"
                    color={
                      detail.priority === 'CRITICAL' || detail.priority === 'HIGH'
                        ? 'error'
                        : 'default'
                    }
                    label={`${t('admin.priority.officialLabel')}: ${t(`priority.${detail.priority}`, detail.priority)} (${detail.priority_score}/100)`}
                  />
                  {detail.is_overdue && (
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
                {detail.title}
              </Typography>
              <Typography variant="body1" sx={{ whiteSpace: 'pre-line' }}>
                {detail.description}
              </Typography>

              <Grid container spacing={2}>
                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('admin.detail.reporterLabel')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {detail.citizen_name} ({detail.citizen_email})
                  </Typography>
                </Grid>
                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.reportForm.categoryLabel')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {detail.category_name}
                  </Typography>
                </Grid>
                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.reportForm.routedDepartment')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {detail.department_name ?? '-'}
                  </Typography>
                </Grid>
                <Grid size={{ xs: 12, sm: 6, md: 3 }}>
                  <Typography variant="caption" color="text.secondary">
                    {t('citizen.detail.supportsHeading')}
                  </Typography>
                  <Typography variant="body2" sx={{ fontWeight: 600 }}>
                    {detail.support_count}
                  </Typography>
                </Grid>
              </Grid>
            </Stack>
          </CardContent>
        </Card>
      </Box>

      {actionError && <Alert severity="error">{actionError}</Alert>}
      {actionMsg && <Alert severity="success">{actionMsg}</Alert>}

      {/* Pending Verification Card */}
      {pendingSubmission && (
        <Card sx={{ borderColor: 'warning.main' }}>
          <CardContent>
            <Stack spacing={2}>
              <Typography variant="h6">
                {t('admin.verification.cardHeading', {
                  attempt: pendingSubmission.attempt_number,
                })}
              </Typography>
              <Typography variant="body2">
                <strong>{t('admin.verification.submittedBy')}:</strong>{' '}
                {pendingSubmission.submitted_by_name}
              </Typography>
              <Alert severity="info">
                <strong>{t('worker.detail.resolutionNotesLabel')}:</strong>{' '}
                {pendingSubmission.resolution_notes}
              </Alert>
              {pendingSubmission.photo_exception_reason && (
                <Alert severity="warning">
                  <strong>{t('worker.detail.photoExceptionLabel')}:</strong>{' '}
                  {pendingSubmission.photo_exception_reason}
                </Alert>
              )}

              <Grid container spacing={2}>
                <Grid size={{ xs: 12, md: 6 }}>
                  <Typography variant="subtitle2" sx={{ mb: 1, fontWeight: 700 }}>
                    {t('citizen.detail.reportedPhotosTitle')}
                  </Typography>
                  <Grid container spacing={1}>
                    {reportedImages.map((img, i) => (
                      <Grid key={img.id} size={{ xs: 6 }}>
                        <CitizenEvidenceImage
                          imageUrl={img.image_url}
                          alt={`Before ${i + 1}`}
                          contentType={img.content_type}
                          fileSizeBytes={img.file_size_bytes}
                        />
                      </Grid>
                    ))}
                  </Grid>
                </Grid>
                <Grid size={{ xs: 12, md: 6 }}>
                  <Typography variant="subtitle2" sx={{ mb: 1, fontWeight: 700 }}>
                    {t('citizen.detail.resolutionPhotosTitle')}
                  </Typography>
                  <Grid container spacing={1}>
                    {pendingSubmission.images.map((img, i) => (
                      <Grid key={img.id} size={{ xs: 6 }}>
                        <CitizenEvidenceImage
                          imageUrl={img.image_url}
                          alt={`After ${i + 1}`}
                          contentType={img.content_type}
                          fileSizeBytes={img.file_size_bytes}
                        />
                      </Grid>
                    ))}
                  </Grid>
                </Grid>
              </Grid>

              <TextField
                label={t('admin.verification.decisionReasonLabel')}
                required
                fullWidth
                value={verifyReason}
                onChange={(e) => setVerifyReason(e.target.value)}
              />
              <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
                <Button
                  variant="contained"
                  color="success"
                  startIcon={<CheckCircleOutlinedIcon />}
                  disabled={busy || verifyReason.trim().length < 5}
                  onClick={() =>
                    void runAction(
                      () =>
                        verifyAdminResolution(id, {
                          decision: 'approve',
                          reason: verifyReason.trim(),
                        }),
                      t('admin.verification.approvedSuccess'),
                    )
                  }
                >
                  {t('admin.verification.approveButton')}
                </Button>
                <Button
                  variant="outlined"
                  color="error"
                  disabled={busy || verifyReason.trim().length < 5}
                  onClick={() =>
                    void runAction(
                      () =>
                        verifyAdminResolution(id, {
                          decision: 'return_for_correction',
                          reason: verifyReason.trim(),
                        }),
                      t('admin.verification.returnedSuccess'),
                    )
                  }
                >
                  {t('admin.verification.returnButton')}
                </Button>
              </Stack>
            </Stack>
          </CardContent>
        </Card>
      )}

      {/* Pending Reopening Request Card */}
      {pendingReopen && (
        <Card sx={{ borderColor: 'error.main' }}>
          <CardContent>
            <Stack spacing={2}>
              <Typography variant="h6">{t('admin.reopen.cardHeading')}</Typography>
              <Alert severity="warning">{pendingReopen.reason}</Alert>
              <TextField
                label={t('admin.reopen.decisionReasonLabel')}
                required
                fullWidth
                value={reopenDecisionReason}
                onChange={(e) => setReopenDecisionReason(e.target.value)}
              />
              <Stack direction="row" spacing={1.5}>
                <Button
                  variant="contained"
                  color="warning"
                  disabled={busy || reopenDecisionReason.trim().length < 5}
                  onClick={() =>
                    void runAction(
                      () =>
                        decideAdminReopen(id, {
                          decision: 'approve',
                          reason: reopenDecisionReason.trim(),
                        }),
                      t('admin.reopen.approvedSuccess'),
                    )
                  }
                >
                  {t('admin.reopen.approveButton')}
                </Button>
                <Button
                  variant="outlined"
                  disabled={busy || reopenDecisionReason.trim().length < 5}
                  onClick={() =>
                    void runAction(
                      () =>
                        decideAdminReopen(id, {
                          decision: 'reject',
                          reason: reopenDecisionReason.trim(),
                        }),
                      t('admin.reopen.rejectedSuccess'),
                    )
                  }
                >
                  {t('admin.reopen.rejectButton')}
                </Button>
              </Stack>
            </Stack>
          </CardContent>
        </Card>
      )}

      <Grid container spacing={3}>
        {/* Explainable Smart Priority Engine Card */}
        <Grid size={{ xs: 12, lg: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Stack spacing={2}>
                <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center' }}>
                  <Typography variant="h6">{t('admin.priority.heading')}</Typography>
                  <Chip
                    color="primary"
                    label={`${t('admin.priority.suggestedLabel')}: ${t(`priority.${detail.suggested_priority}`, detail.suggested_priority)}`}
                  />
                </Stack>
                <Divider />

                {detail.priority_breakdown && (
                  <Stack spacing={1}>
                    <Typography variant="body2">
                      <strong>{t('admin.priority.scoreLabel')}:</strong>{' '}
                      {detail.priority_score} / 100 ({detail.priority_breakdown.rule_version})
                    </Typography>
                    <LinearProgress
                      variant="determinate"
                      value={detail.priority_score}
                      sx={{ height: 8, borderRadius: 4 }}
                    />
                    <Grid container spacing={1} sx={{ pt: 1 }}>
                      <Grid size={{ xs: 6 }}>
                        <Typography variant="caption">
                          Category: {detail.priority_breakdown.factors.category_severity.score}/30
                        </Typography>
                      </Grid>
                      <Grid size={{ xs: 6 }}>
                        <Typography variant="caption">
                          Severity: {detail.priority_breakdown.factors.confirmed_severity.score}/30
                        </Typography>
                      </Grid>
                      <Grid size={{ xs: 6 }}>
                        <Typography variant="caption">
                          Impact/SLA: {detail.priority_breakdown.factors.impact_and_target.score}/15
                        </Typography>
                      </Grid>
                      <Grid size={{ xs: 6 }}>
                        <Typography variant="caption">
                          Age: {detail.priority_breakdown.factors.complaint_age.score}/12
                        </Typography>
                      </Grid>
                      <Grid size={{ xs: 6 }}>
                        <Typography variant="caption">
                          Support: {detail.priority_breakdown.factors.community_support.score}/8
                        </Typography>
                      </Grid>
                      <Grid size={{ xs: 6 }}>
                        <Typography variant="caption">
                          Reopened: {detail.priority_breakdown.factors.reopened_factor.score}/5
                        </Typography>
                      </Grid>
                    </Grid>
                  </Stack>
                )}

                {detail.priority_override_reason && (
                  <Alert severity="info">
                    <strong>{t('admin.priority.overrideReasonLabel')}:</strong>{' '}
                    {detail.priority_override_reason}
                  </Alert>
                )}

                <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
                  <TextField
                    select
                    size="small"
                    fullWidth
                    label={t('admin.priority.confirmedSeverityLabel')}
                    value={confirmedSeverity}
                    onChange={(e) => setConfirmedSeverity(e.target.value as ComplaintPriority)}
                  >
                    {PRIORITIES.map((p) => (
                      <MenuItem key={p} value={p}>
                        {t(`priority.${p}`, p)}
                      </MenuItem>
                    ))}
                  </TextField>

                  <TextField
                    select
                    size="small"
                    fullWidth
                    label={t('admin.priority.overrideLabel')}
                    value={overridePriority}
                    onChange={(e) => setOverridePriority(e.target.value as ComplaintPriority)}
                  >
                    {PRIORITIES.map((p) => (
                      <MenuItem key={p} value={p}>
                        {t(`priority.${p}`, p)}
                      </MenuItem>
                    ))}
                  </TextField>
                </Stack>

                <TextField
                  size="small"
                  label={t('admin.priority.reasonInputLabel')}
                  value={priorityReason}
                  onChange={(e) => setPriorityReason(e.target.value)}
                  fullWidth
                />

                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                  <Button
                    size="small"
                    variant="contained"
                    disabled={busy || priorityReason.trim().length < 5}
                    onClick={() =>
                      void runAction(
                        () =>
                          updateAdminPriority(id, {
                            confirmed_severity: confirmedSeverity,
                            override_priority: overridePriority,
                            reason: priorityReason.trim(),
                          }),
                        t('admin.priority.updatedSuccess'),
                      )
                    }
                  >
                    {t('admin.priority.applyButton')}
                  </Button>
                  <Button
                    size="small"
                    variant="outlined"
                    disabled={busy || priorityReason.trim().length < 5}
                    onClick={() =>
                      void runAction(
                        () =>
                          updateAdminPriority(id, {
                            confirmed_severity: confirmedSeverity,
                            recalculate_only: true,
                            reason: priorityReason.trim(),
                          }),
                        t('admin.priority.recalculatedSuccess'),
                      )
                    }
                  >
                    {t('admin.priority.recalculateButton')}
                  </Button>
                </Stack>
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* Triage, Assignment & Reassignment Card */}
        <Grid size={{ xs: 12, lg: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">{t('admin.assign.heading')}</Typography>
                <Divider />

                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                  {(detail.status === 'REPORTED' || detail.status === 'REOPENED') && (
                    <Button
                      size="small"
                      variant="outlined"
                      disabled={busy}
                      onClick={() =>
                        void runAction(
                          () =>
                            triageAdminComplaint(id, {
                              action: 'start_review',
                              confirmed_severity: confirmedSeverity,
                            }),
                          t('admin.triage.startedReviewSuccess'),
                        )
                      }
                    >
                      {t('admin.triage.startReviewButton')}
                    </Button>
                  )}
                </Stack>

                <TextField
                  select
                  size="small"
                  label={t('citizen.reportForm.routedDepartment')}
                  value={assignDeptId}
                  onChange={(e) => {
                    setAssignDeptId(e.target.value);
                    setAssignWorkerId('');
                  }}
                  fullWidth
                >
                  {departments.map((d) => (
                    <MenuItem key={d.id} value={d.id}>
                      {d.name}
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  select
                  size="small"
                  label={t('admin.assign.workerLabel')}
                  value={assignWorkerId}
                  onChange={(e) => setAssignWorkerId(e.target.value)}
                  fullWidth
                >
                  {eligibleWorkers.map((w) => (
                    <MenuItem key={w.id} value={w.id}>
                      {w.full_name} ({t('admin.workers.activeTasks')}: {w.active_task_count})
                    </MenuItem>
                  ))}
                </TextField>

                <TextField
                  size="small"
                  label={t('admin.assign.instructionsLabel')}
                  multiline
                  minRows={2}
                  value={assignNotes}
                  onChange={(e) => setAssignNotes(e.target.value)}
                  fullWidth
                />

                {hasActiveAssignment && (
                  <TextField
                    size="small"
                    required
                    label={t('admin.assign.reassignmentReasonLabel')}
                    value={reassignReason}
                    onChange={(e) => setReassignReason(e.target.value)}
                    fullWidth
                  />
                )}

                <Button
                  variant="contained"
                  disabled={
                    busy ||
                    !assignDeptId ||
                    !assignWorkerId ||
                    (hasActiveAssignment && reassignReason.trim().length < 5)
                  }
                  onClick={() =>
                    void runAction(
                      () =>
                        assignAdminComplaint(id, {
                          department_id: assignDeptId,
                          field_worker_id: assignWorkerId,
                          notes: assignNotes.trim() || null,
                          reassignment_reason: reassignReason.trim() || null,
                        }),
                      t('admin.assign.assignedSuccess'),
                    )
                  }
                >
                  {hasActiveAssignment
                    ? t('admin.assign.reassignButton')
                    : t('admin.assign.assignButton')}
                </Button>

                <Divider />

                <TextField
                  size="small"
                  label={t('admin.triage.internalNotesLabel')}
                  multiline
                  minRows={2}
                  value={internalNotes}
                  onChange={(e) => setInternalNotes(e.target.value)}
                  fullWidth
                />
                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
                  <Button
                    size="small"
                    variant="outlined"
                    disabled={busy}
                    onClick={() =>
                      void runAction(
                        () =>
                          triageAdminComplaint(id, {
                            action: 'update_notes',
                            internal_notes: internalNotes,
                          }),
                        t('admin.triage.notesSavedSuccess'),
                      )
                    }
                  >
                    {t('admin.triage.saveNotesButton')}
                  </Button>
                </Stack>
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* Map + Evidence + Governance Tools */}
        <Grid size={{ xs: 12, lg: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">{t('citizen.reportForm.sectionLocation')}</Typography>
                <ReadOnlyLocationMap latitude={detail.latitude} longitude={detail.longitude} />
                {detail.address_text && (
                  <Typography variant="body2" color="text.secondary">
                    {detail.address_text}
                  </Typography>
                )}
                <Divider />
                <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                  {t('citizen.detail.photosHeading')}
                </Typography>
                {detail.images.length === 0 ? (
                  <Alert severity="info">{t('citizen.detail.noPhotos')}</Alert>
                ) : (
                  <Grid container spacing={1.5}>
                    {[...reportedImages, ...resolutionImages].map((img, i) => (
                      <Grid key={img.id} size={{ xs: 6 }}>
                        <CitizenEvidenceImage
                          imageUrl={img.image_url}
                          alt={`${img.purpose} ${i + 1}`}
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

        {/* Duplicate Linking, Due Date & Reject */}
        <Grid size={{ xs: 12, lg: 6 }}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Stack spacing={2}>
                <Typography variant="h6">{t('admin.governance.heading')}</Typography>
                <Divider />

                {/* Due Date Update */}
                <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
                  <TextField
                    type="datetime-local"
                    size="small"
                    fullWidth
                    label={t('citizen.detail.targetDueLabel')}
                    value={dueDateInput}
                    onChange={(e) => setDueDateInput(e.target.value)}
                    slotProps={{ inputLabel: { shrink: true } }}
                  />
                  <TextField
                    size="small"
                    fullWidth
                    label={t('admin.governance.dueDateReasonLabel')}
                    value={dueDateReason}
                    onChange={(e) => setDueDateReason(e.target.value)}
                  />
                </Stack>
                <Box>
                  <Button
                    size="small"
                    variant="outlined"
                    disabled={busy || !dueDateInput || dueDateReason.trim().length < 5}
                    onClick={() =>
                      void runAction(
                        () =>
                          updateAdminDueDate(id, {
                            due_at: new Date(dueDateInput).toISOString(),
                            reason: dueDateReason.trim(),
                          }),
                        t('admin.governance.dueDateSuccess'),
                      )
                    }
                  >
                    {t('admin.governance.updateDueDateButton')}
                  </Button>
                </Box>

                <Divider />

                {/* Duplicate Link / Unlink */}
                {detail.status === 'DUPLICATE' ? (
                  <Stack spacing={1.5}>
                    <Alert severity="info">
                      {t('admin.governance.currentlyDuplicate', {
                        id: detail.duplicate_of_id,
                      })}
                    </Alert>
                    <TextField
                      size="small"
                      label={t('admin.governance.unlinkReasonLabel')}
                      value={dupReason}
                      onChange={(e) => setDupReason(e.target.value)}
                    />
                    <Box>
                      <Button
                        size="small"
                        variant="outlined"
                        disabled={busy || dupReason.trim().length < 5}
                        onClick={() =>
                          void runAction(
                            () => unlinkAdminDuplicate(id, { reason: dupReason.trim() }),
                            t('admin.governance.unlinkedSuccess'),
                          )
                        }
                      >
                        {t('admin.governance.unlinkButton')}
                      </Button>
                    </Box>
                  </Stack>
                ) : (
                  <Stack spacing={1.5}>
                    <TextField
                      size="small"
                      label={t('admin.governance.canonicalIdLabel')}
                      value={canonicalId}
                      onChange={(e) => setCanonicalId(e.target.value)}
                    />
                    <TextField
                      size="small"
                      label={t('admin.governance.linkReasonLabel')}
                      value={dupReason}
                      onChange={(e) => setDupReason(e.target.value)}
                    />
                    <Box>
                      <Button
                        size="small"
                        variant="outlined"
                        disabled={busy || !canonicalId.trim() || dupReason.trim().length < 5}
                        onClick={() =>
                          void runAction(
                            () =>
                              linkAdminDuplicate(id, {
                                canonical_complaint_id: canonicalId.trim(),
                                reason: dupReason.trim(),
                              }),
                            t('admin.governance.linkedSuccess'),
                          )
                        }
                      >
                        {t('admin.governance.linkButton')}
                      </Button>
                    </Box>
                  </Stack>
                )}

                <Divider />

                {/* Reject Invalid Complaint */}
                {detail.status !== 'REJECTED' &&
                  detail.status !== 'RESOLVED' &&
                  detail.status !== 'CLOSED' && (
                    <Stack spacing={1.5}>
                      <TextField
                        size="small"
                        label={t('admin.triage.rejectReasonLabel')}
                        value={rejectReason}
                        onChange={(e) => setRejectReason(e.target.value)}
                      />
                      <Box>
                        <Button
                          size="small"
                          variant="outlined"
                          color="error"
                          disabled={busy || rejectReason.trim().length < 5}
                          onClick={() =>
                            void runAction(
                              () =>
                                triageAdminComplaint(id, {
                                  action: 'reject',
                                  reason: rejectReason.trim(),
                                }),
                              t('admin.triage.rejectedSuccess'),
                            )
                          }
                        >
                          {t('admin.triage.rejectButton')}
                        </Button>
                      </Box>
                    </Stack>
                  )}
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* Internal Operational Audit Trail */}
        <Grid size={{ xs: 12 }}>
          <Card>
            <CardContent>
              <Stack spacing={1.5}>
                <Typography variant="h6">{t('admin.audit.heading')}</Typography>
                <Divider />
                {detail.audit_logs.length === 0 ? (
                  <Alert severity="info">{t('admin.audit.empty')}</Alert>
                ) : (
                  <Stack spacing={1}>
                    {detail.audit_logs.map((log) => (
                      <Box
                        key={log.id}
                        sx={{
                          p: 1.5,
                          borderRadius: 1,
                          border: '1px solid',
                          borderColor: 'divider',
                        }}
                      >
                        <Stack
                          direction={{ xs: 'column', sm: 'row' }}
                          spacing={1}
                          sx={{ justifyContent: 'space-between' }}
                        >
                          <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                            {log.action_type} • {log.actor_name} ({log.actor_role})
                          </Typography>
                          <Typography variant="caption" color="text.secondary">
                            {new Date(log.created_at).toLocaleString()}
                          </Typography>
                        </Stack>
                        {log.reason && (
                          <Typography variant="body2" sx={{ mt: 0.5 }}>
                            {log.reason}
                          </Typography>
                        )}
                      </Box>
                    ))}
                  </Stack>
                )}
              </Stack>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Stack>
  );
}
