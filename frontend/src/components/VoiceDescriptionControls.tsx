import { useEffect, useRef, useState } from 'react';
import ClearAllOutlinedIcon from '@mui/icons-material/ClearAllOutlined';
import MicNoneOutlinedIcon from '@mui/icons-material/MicNoneOutlined';
import StopCircleOutlinedIcon from '@mui/icons-material/StopCircleOutlined';
import {
  Alert,
  Box,
  Button,
  Chip,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { useTranslation } from 'react-i18next';

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionInstance {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionInstance;

interface WindowWithSpeech extends Window {
  SpeechRecognition?: SpeechRecognitionConstructor;
  webkitSpeechRecognition?: SpeechRecognitionConstructor;
}

interface VoiceDescriptionControlsProps {
  disabled?: boolean;
  hasText: boolean;
  onAppendTranscript: (spokenText: string) => void;
  onClearText: () => void;
}

function getSpeechConstructor(): SpeechRecognitionConstructor | null {
  if (typeof window === 'undefined') {
    return null;
  }
  const win = window as WindowWithSpeech;
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

export function VoiceDescriptionControls({
  disabled = false,
  hasText,
  onAppendTranscript,
  onClearText,
}: VoiceDescriptionControlsProps) {
  const { t, i18n } = useTranslation();
  const speechCtor = getSpeechConstructor();
  const isSupported = Boolean(speechCtor);

  const [speechLangOverride, setSpeechLangOverride] = useState<'en-IN' | 'en-US' | 'te-IN' | null>(null);
  const speechLang = speechLangOverride ?? (i18n.language === 'te' ? 'te-IN' : 'en-IN');
  const [listening, setListening] = useState(false);
  const [interimText, setInterimText] = useState('');
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort();
        } catch {
          // Ignore teardown errors when browser speech service already stopped.
        }
        recognitionRef.current = null;
      }
    };
  }, []);

  const handleStop = () => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        setListening(false);
      }
    }
    setInterimText('');
  };

  const handleStart = () => {
    const Ctor = getSpeechConstructor();
    if (!Ctor) {
      setVoiceError(t('citizen.voice.unsupportedNotice'));
      return;
    }

    setVoiceError(null);
    setInterimText('');

    try {
      const instance = new Ctor();
      instance.lang = speechLang;
      instance.continuous = true;
      instance.interimResults = true;

      instance.onstart = () => {
        setListening(true);
      };

      instance.onresult = (event) => {
        let finalChunk = '';
        let interimChunk = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const res = event.results[i];
          const spoken = res?.[0]?.transcript?.trim() ?? '';
          if (!spoken) continue;
          if (res.isFinal) {
            finalChunk = finalChunk ? `${finalChunk} ${spoken}` : spoken;
          } else {
            interimChunk = interimChunk ? `${interimChunk} ${spoken}` : spoken;
          }
        }
        setInterimText(interimChunk);
        if (finalChunk) {
          onAppendTranscript(finalChunk);
        }
      };

      instance.onerror = (event) => {
        const code = event?.error ?? '';
        if (code === 'not-allowed' || code === 'service-not-allowed') {
          setVoiceError(t('citizen.voice.permissionDenied'));
        } else if (code === 'audio-capture') {
          setVoiceError(t('citizen.voice.noMicrophone'));
        } else if (code === 'no-speech') {
          setVoiceError(t('citizen.voice.noSpeech'));
        } else if (code === 'network') {
          setVoiceError(t('citizen.voice.networkError'));
        } else if (code !== 'aborted') {
          setVoiceError(t('citizen.voice.genericError'));
        }
        setListening(false);
        setInterimText('');
      };

      instance.onend = () => {
        setListening(false);
        setInterimText('');
        recognitionRef.current = null;
      };

      recognitionRef.current = instance;
      instance.start();
    } catch {
      setListening(false);
      setVoiceError(t('citizen.voice.genericError'));
    }
  };

  return (
    <Box
      sx={{
        p: 1.5,
        borderRadius: 2,
        border: '1px solid',
        borderColor: listening ? 'error.main' : 'divider',
        bgcolor: listening ? '#FEF2F2' : 'background.default',
      }}
    >
      <Stack spacing={1.25}>
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={1}
          sx={{ alignItems: { sm: 'center' }, justifyContent: 'space-between' }}
        >
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
            <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
              {t('citizen.voice.heading')}
            </Typography>
            {listening && (
              <Chip size="small" color="error" label={t('citizen.voice.listeningBadge')} />
            )}
          </Stack>

          <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
            <TextField
              select
              size="small"
              label={t('citizen.voice.languageLabel')}
              value={speechLang}
              disabled={disabled || listening || !isSupported}
              onChange={(e) => setSpeechLangOverride(e.target.value as 'en-IN' | 'en-US' | 'te-IN')}
              sx={{ minWidth: 145 }}
            >
              <MenuItem value="en-IN">{t('citizen.voice.langEnIn')}</MenuItem>
              <MenuItem value="en-US">{t('citizen.voice.langEnUs')}</MenuItem>
              <MenuItem value="te-IN">{t('citizen.voice.langTeIn')}</MenuItem>
            </TextField>

            {!listening ? (
              <Button
                type="button"
                size="small"
                variant="outlined"
                startIcon={<MicNoneOutlinedIcon />}
                disabled={disabled || !isSupported}
                onClick={handleStart}
                sx={{ minHeight: 40 }}
              >
                {t('citizen.voice.startButton')}
              </Button>
            ) : (
              <Button
                type="button"
                size="small"
                variant="contained"
                color="error"
                startIcon={<StopCircleOutlinedIcon />}
                onClick={handleStop}
                sx={{ minHeight: 40 }}
              >
                {t('citizen.voice.stopButton')}
              </Button>
            )}

            <Button
              type="button"
              size="small"
              variant="text"
              color="secondary"
              startIcon={<ClearAllOutlinedIcon />}
              disabled={disabled || (!hasText && !interimText)}
              onClick={() => {
                setInterimText('');
                setVoiceError(null);
                onClearText();
              }}
              sx={{ minHeight: 40 }}
            >
              {t('citizen.voice.clearButton')}
            </Button>
          </Stack>
        </Stack>

        {!isSupported && (
          <Alert severity="info" sx={{ py: 0.5 }}>
            {t('citizen.voice.unsupportedNotice')}
          </Alert>
        )}

        {voiceError && (
          <Alert severity="warning" sx={{ py: 0.5 }}>
            {voiceError}
          </Alert>
        )}

        {interimText && (
          <Typography variant="body2" color="text.secondary" sx={{ fontStyle: 'italic' }}>
            {t('citizen.voice.interimPrefix')}: {interimText}
          </Typography>
        )}

        <Typography variant="caption" color="text.secondary">
          {t('citizen.voice.privacyDisclosure')}
        </Typography>
      </Stack>
    </Box>
  );
}
