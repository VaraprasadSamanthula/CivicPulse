import { useEffect, useState, type FormEvent } from 'react';
import CheckCircleOutlinedIcon from '@mui/icons-material/CheckCircleOutlined';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import SendOutlinedIcon from '@mui/icons-material/SendOutlined';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  CircularProgress,
  Divider,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';
import { Link as RouterLink } from 'react-router-dom';

import { getApiErrorMessage } from '../api/client';
import {
  checkDuplicateSuggestions,
  createComplaint,
  fetchCategories,
  fetchCategorySuggestions,
  supportComplaint,
  uploadComplaintImage,
  withdrawComplaintSupport,
} from '../api/complaints';
import { CategorySuggestionPanel } from '../components/CategorySuggestionPanel';
import { DuplicateSuggestionsPanel } from '../components/DuplicateSuggestionsPanel';
import { LocationPickerMap } from '../components/LocationPickerMap';
import { PhotoEvidencePicker } from '../components/PhotoEvidencePicker';
import { VoiceDescriptionControls } from '../components/VoiceDescriptionControls';
import { ROUTE_PATHS, buildComplaintDetailPath } from '../routes/routePaths';
import type {
  CategoryItem,
  CategorySuggestionResponse,
  ComplaintDetail,
  DuplicateSuggestionItem,
} from '../types/complaints';
import {
  generateSubmissionKey,
  type PreparedEvidenceImage,
} from '../utils/imageCompression';

export function ReportIssuePage() {
  const { t, i18n } = useTranslation();
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [loadingCategories, setLoadingCategories] = useState(true);
  const [categoryError, setCategoryError] = useState<string | null>(null);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [addressText, setAddressText] = useState('');
  const [isCommunityVisible, setIsCommunityVisible] = useState(false);

  const [latitude, setLatitude] = useState<number | null>(null);
  const [longitude, setLongitude] = useState<number | null>(null);
  const [locationConfirmed, setLocationConfirmed] = useState(false);

  const [images, setImages] = useState<PreparedEvidenceImage[]>([]);
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});

  const [submissionKey] = useState<string>(() => generateSubmissionKey());
  const [reviewReady, setReviewReady] = useState(false);
  const [checkingDuplicates, setCheckingDuplicates] = useState(false);
  const [duplicateSuggestions, setDuplicateSuggestions] = useState<DuplicateSuggestionItem[]>([]);
  const [duplicateRadiusMeters, setDuplicateRadiusMeters] = useState(50);
  const [busySupportId, setBusySupportId] = useState<string | null>(null);

  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [createdComplaint, setCreatedComplaint] = useState<ComplaintDetail | null>(null);
  const [partialPhotoWarning, setPartialPhotoWarning] = useState<string | null>(null);

  const [suggestionResult, setSuggestionResult] = useState<CategorySuggestionResponse | null>(null);
  const [suggestionLoading, setSuggestionLoading] = useState(false);
  const [suggestionError, setSuggestionError] = useState<string | null>(null);
  const [suggestionDismissed, setSuggestionDismissed] = useState(false);
  const [suggestionRefreshTick, setSuggestionRefreshTick] = useState(0);

  const combinedSuggestionText = `${title.trim()} ${description.trim()}`.trim();
  const canSuggestCategory = combinedSuggestionText.length >= 8;

  useEffect(() => {
    if (!canSuggestCategory) {
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setSuggestionLoading(true);
      setSuggestionError(null);
      fetchCategorySuggestions(
        { title: title.trim() || undefined, description: description.trim() || undefined },
        controller.signal,
      )
        .then((res) => {
          if (!controller.signal.aborted) {
            setSuggestionResult(res);
          }
        })
        .catch(() => {
          if (!controller.signal.aborted) {
            setSuggestionError(t('citizen.aiCategory.unavailableNotice'));
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setSuggestionLoading(false);
          }
        });
    }, 500);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [canSuggestCategory, title, description, suggestionRefreshTick, t]);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoadingCategories(true);
      try {
        const list = await fetchCategories();
        if (active) {
          setCategories(list);
          if (list.length > 0) {
            setCategoryId((prev) => prev || list[0].id);
          }
        }
      } catch (err) {
        if (active) {
          setCategoryError(getApiErrorMessage(err));
        }
      } finally {
        if (active) {
          setLoadingCategories(false);
        }
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, []);

  const selectedCategory = categories.find((cat) => cat.id === categoryId) ?? null;

  const validateBeforeReview = (): string | null => {
    const cleanedTitle = title.trim();
    const cleanedDescription = description.trim();
    if (!categoryId) {
      return t('citizen.reportForm.validation.categoryRequired');
    }
    if (cleanedTitle.length < 5) {
      return t('citizen.reportForm.validation.titleMin');
    }
    if (cleanedDescription.length < 15) {
      return t('citizen.reportForm.validation.descriptionMin');
    }
    if (latitude === null || longitude === null) {
      return t('citizen.reportForm.validation.locationRequired');
    }
    if (!locationConfirmed) {
      return t('citizen.reportForm.validation.locationConfirmRequired');
    }
    return null;
  };

  const handleReviewAndCheckDuplicates = async () => {
    setFormError(null);
    const validationError = validateBeforeReview();
    if (validationError) {
      setFormError(validationError);
      return;
    }

    if (latitude === null || longitude === null) {
      return;
    }

    setCheckingDuplicates(true);
    try {
      const response = await checkDuplicateSuggestions({
        category_id: categoryId,
        latitude,
        longitude,
        title: title.trim(),
        description: description.trim(),
      });
      setDuplicateSuggestions(response.suggestions);
      setDuplicateRadiusMeters(response.radius_meters);
      setReviewReady(true);
    } catch (err) {
      // Duplicate discovery failure should never block legitimate civic complaint review.
      setDuplicateSuggestions([]);
      setReviewReady(true);
      setFormError(getApiErrorMessage(err));
    } finally {
      setCheckingDuplicates(false);
    }
  };

  const handleToggleSupport = async (item: DuplicateSuggestionItem) => {
    setBusySupportId(item.complaint_id);
    setFormError(null);
    try {
      const updated = item.viewer_has_supported
        ? await withdrawComplaintSupport(item.complaint_id)
        : await supportComplaint(item.complaint_id);
      setDuplicateSuggestions((prev) =>
        prev.map((row) =>
          row.complaint_id === item.complaint_id
            ? {
                ...row,
                support_count: updated.support_count,
                viewer_has_supported: updated.viewer_has_supported,
              }
            : row,
        ),
      );
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setBusySupportId(null);
    }
  };

  const handleSubmitComplaint = async (event?: FormEvent) => {
    if (event) {
      event.preventDefault();
    }
    if (submitting || createdComplaint) {
      return;
    }

    setFormError(null);
    const validationError = validateBeforeReview();
    if (validationError) {
      setFormError(validationError);
      return;
    }
    if (latitude === null || longitude === null) {
      return;
    }

    setSubmitting(true);
    setPartialPhotoWarning(null);
    try {
      const created = await createComplaint({
        title: title.trim(),
        description: description.trim(),
        category_id: categoryId,
        latitude,
        longitude,
        address_text: addressText.trim() || null,
        is_community_visible: isCommunityVisible,
        client_submission_key: submissionKey,
      });

      const failedPhotos: string[] = [];
      for (const item of images) {
        try {
          await uploadComplaintImage(created.id, item.file, (pct) => {
            setUploadProgress((prev) => ({ ...prev, [item.id]: pct }));
          });
        } catch (uploadErr) {
          failedPhotos.push(`${item.file.name} (${getApiErrorMessage(uploadErr)})`);
        }
      }

      if (failedPhotos.length > 0) {
        setPartialPhotoWarning(
          t('citizen.reportForm.partialPhotoWarning', {
            details: failedPhotos.join('; '),
          }),
        );
      }
      setCreatedComplaint(created);
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (createdComplaint) {
    return (
      <Card>
        <CardContent sx={{ p: { xs: 2.5, sm: 4 } }}>
          <Stack spacing={2.5} sx={{ alignItems: 'flex-start' }}>
            <CheckCircleOutlinedIcon color="success" sx={{ fontSize: 48 }} />
            <Typography variant="h4" component="h1">
              {t('citizen.reportForm.successTitle')}
            </Typography>
            <Alert severity="success" sx={{ width: '100%' }}>
              <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                {t('citizen.reportForm.referenceLabel')}: {createdComplaint.reference_code}
              </Typography>
              <Typography variant="body2">
                {t('citizen.reportForm.routedDepartment')}:{' '}
                {createdComplaint.department_name ?? t('citizen.unassignedDepartment')}
              </Typography>
            </Alert>

            {partialPhotoWarning && (
              <Alert severity="warning" sx={{ width: '100%' }}>
                {partialPhotoWarning}
              </Alert>
            )}

            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
              <Button
                component={RouterLink}
                to={buildComplaintDetailPath(createdComplaint.id)}
                variant="contained"
                sx={{ minHeight: 44 }}
              >
                {t('citizen.reportForm.trackComplaint')}
              </Button>
              <Button
                component={RouterLink}
                to={ROUTE_PATHS.CITIZEN}
                variant="outlined"
                sx={{ minHeight: 44 }}
              >
                {t('citizen.nav.home')}
              </Button>
            </Stack>
          </Stack>
        </CardContent>
      </Card>
    );
  }

  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="h4" component="h1" gutterBottom>
          {t('citizen.reportForm.pageTitle')}
        </Typography>
        <Typography variant="body1" color="text.secondary">
          {t('citizen.reportForm.pageSubtitle')}
        </Typography>
      </Box>

      {categoryError && <Alert severity="error">{categoryError}</Alert>}
      {formError && <Alert severity="error">{formError}</Alert>}

      <Box component="form" onSubmit={(e) => void handleSubmitComplaint(e)} noValidate>
        <Stack spacing={3}>
          <Card>
            <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
              <Stack spacing={2.5}>
                <Typography variant="h6">
                  1. {t('citizen.reportForm.sectionDetails')}
                </Typography>

                {loadingCategories ? (
                  <CircularProgress size={24} />
                ) : (
                  <TextField
                    select
                    required
                    label={t('citizen.reportForm.categoryLabel')}
                    value={categoryId}
                    onChange={(e) => {
                      setCategoryId(e.target.value);
                      setReviewReady(false);
                    }}
                    helperText={
                      selectedCategory?.default_department_name
                        ? t('citizen.reportForm.autoDepartmentHelper', {
                            department: selectedCategory.default_department_name,
                          })
                        : undefined
                    }
                    fullWidth
                  >
                    {categories.map((cat) => (
                      <MenuItem key={cat.id} value={cat.id}>
                        {i18n.language === 'te' && cat.name_te ? cat.name_te : cat.name}
                      </MenuItem>
                    ))}
                  </TextField>
                )}

                <TextField
                  required
                  label={t('citizen.reportForm.titleLabel')}
                  value={title}
                  onChange={(e) => {
                    setTitle(e.target.value);
                    setReviewReady(false);
                  }}
                  slotProps={{ htmlInput: { maxLength: 200 } }}
                  helperText={t('citizen.reportForm.titleHelper')}
                  fullWidth
                />

                <VoiceDescriptionControls
                  disabled={submitting}
                  hasText={description.trim().length > 0}
                  onAppendTranscript={(spokenChunk) => {
                    setDescription((prev) =>
                      prev.trim() ? `${prev.trim()} ${spokenChunk}` : spokenChunk,
                    );
                    setReviewReady(false);
                  }}
                  onClearText={() => {
                    setDescription('');
                    setReviewReady(false);
                  }}
                />

                <TextField
                  required
                  multiline
                  minRows={4}
                  label={t('citizen.reportForm.descriptionLabel')}
                  value={description}
                  onChange={(e) => {
                    setDescription(e.target.value);
                    setReviewReady(false);
                  }}
                  slotProps={{ htmlInput: { maxLength: 4000 } }}
                  helperText={t('citizen.reportForm.descriptionHelper')}
                  fullWidth
                />

                <CategorySuggestionPanel
                  loading={canSuggestCategory && suggestionLoading}
                  error={canSuggestCategory ? suggestionError : null}
                  result={canSuggestCategory ? suggestionResult : null}
                  selectedCategoryId={categoryId}
                  dismissed={suggestionDismissed}
                  canRequestManual={canSuggestCategory}
                  onRequestRefresh={() => {
                    setSuggestionDismissed(false);
                    setSuggestionRefreshTick((prev) => prev + 1);
                  }}
                  onApplyCategory={(nextCatId) => {
                    setCategoryId(nextCatId);
                    setReviewReady(false);
                  }}
                  onDismiss={() => setSuggestionDismissed(true)}
                />

                <TextField
                  label={t('citizen.reportForm.addressLabel')}
                  value={addressText}
                  onChange={(e) => setAddressText(e.target.value)}
                  slotProps={{ htmlInput: { maxLength: 500 } }}
                  fullWidth
                />

                <FormControlLabel
                  control={
                    <Checkbox
                      checked={isCommunityVisible}
                      onChange={(e) => setIsCommunityVisible(e.target.checked)}
                    />
                  }
                  label={
                    <Box>
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>
                        {t('citizen.reportForm.communityConsentLabel')}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {t('citizen.reportForm.communityConsentHelper')}
                      </Typography>
                    </Box>
                  }
                />
              </Stack>
            </CardContent>
          </Card>

          <Card>
            <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
              <Stack spacing={2}>
                <Typography variant="h6">
                  2. {t('citizen.reportForm.sectionLocation')}
                </Typography>
                <LocationPickerMap
                  latitude={latitude}
                  longitude={longitude}
                  confirmed={locationConfirmed}
                  onChange={(lat, lon) => {
                    setLatitude(lat);
                    setLongitude(lon);
                    setReviewReady(false);
                  }}
                  onConfirmChange={(nextConfirmed) => {
                    setLocationConfirmed(nextConfirmed);
                    if (!nextConfirmed) {
                      setReviewReady(false);
                    }
                  }}
                />
              </Stack>
            </CardContent>
          </Card>

          <Card>
            <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
              <Stack spacing={2}>
                <Typography variant="h6">
                  3. {t('citizen.reportForm.sectionPhotos')}
                </Typography>
                <PhotoEvidencePicker
                  images={images}
                  uploadProgress={uploadProgress}
                  disabled={submitting}
                  onChange={setImages}
                />
              </Stack>
            </CardContent>
          </Card>

          {!reviewReady ? (
            <Stack direction="row" sx={{ justifyContent: 'flex-end' }}>
              <Button
                type="button"
                variant="contained"
                size="large"
                startIcon={
                  checkingDuplicates ? <CircularProgress size={18} color="inherit" /> : <FactCheckOutlinedIcon />
                }
                disabled={checkingDuplicates || loadingCategories}
                onClick={() => void handleReviewAndCheckDuplicates()}
                sx={{ minHeight: 48 }}
              >
                {checkingDuplicates
                  ? t('citizen.reportForm.checkingDuplicates')
                  : t('citizen.reportForm.reviewAndCheckButton')}
              </Button>
            </Stack>
          ) : (
            <Stack spacing={2.5}>
              <DuplicateSuggestionsPanel
                suggestions={duplicateSuggestions}
                radiusMeters={duplicateRadiusMeters}
                submittingSupportId={busySupportId}
                submittingComplaint={submitting}
                onToggleSupport={(item) => void handleToggleSupport(item)}
                onContinueSeparate={() => void handleSubmitComplaint()}
              />

              <Card sx={{ borderColor: 'primary.main' }}>
                <CardContent sx={{ p: { xs: 2.5, sm: 3.5 } }}>
                  <Stack spacing={2}>
                    <Typography variant="h6">
                      4. {t('citizen.reportForm.reviewHeading')}
                    </Typography>
                    <Divider />
                    <Typography variant="body2">
                      <strong>{t('citizen.reportForm.categoryLabel')}:</strong>{' '}
                      {selectedCategory?.name}
                    </Typography>
                    <Typography variant="body2">
                      <strong>{t('citizen.reportForm.titleLabel')}:</strong> {title.trim()}
                    </Typography>
                    <Typography variant="body2">
                      <strong>{t('citizen.reportForm.descriptionLabel')}:</strong>{' '}
                      {description.trim()}
                    </Typography>
                    <Typography variant="body2">
                      <strong>{t('citizen.reportForm.sectionLocation')}:</strong>{' '}
                      {latitude?.toFixed(5)}, {longitude?.toFixed(5)}
                      {addressText.trim() ? ` (${addressText.trim()})` : ''}
                    </Typography>
                    <Typography variant="body2">
                      <strong>{t('citizen.reportForm.sectionPhotos')}:</strong> {images.length}
                    </Typography>

                    <Stack
                      direction={{ xs: 'column', sm: 'row' }}
                      spacing={1.5}
                      sx={{ justifyContent: 'flex-end' }}
                    >
                      <Button
                        type="button"
                        variant="outlined"
                        disabled={submitting}
                        onClick={() => setReviewReady(false)}
                        sx={{ minHeight: 44 }}
                      >
                        {t('citizen.reportForm.editDetails')}
                      </Button>
                      <Button
                        type="submit"
                        variant="contained"
                        color="primary"
                        size="large"
                        disabled={submitting}
                        startIcon={
                          submitting ? (
                            <CircularProgress size={18} color="inherit" />
                          ) : (
                            <SendOutlinedIcon />
                          )
                        }
                        sx={{ minHeight: 48 }}
                      >
                        {submitting
                          ? t('citizen.reportForm.submitting')
                          : t('citizen.reportForm.confirmSubmitButton')}
                      </Button>
                    </Stack>
                  </Stack>
                </CardContent>
              </Card>
            </Stack>
          )}
        </Stack>
      </Box>
    </Stack>
  );
}
