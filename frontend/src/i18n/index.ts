import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import enTranslation from './locales/en.json';
import teTranslation from './locales/te.json';

export const SUPPORTED_LANGUAGES = ['en', 'te'] as const;
export type SupportedLanguage = (typeof SUPPORTED_LANGUAGES)[number];

const LANGUAGE_STORAGE_KEY = 'civicpulse_language';

function readStoredLanguage(): SupportedLanguage {
  if (typeof window === 'undefined') {
    return 'en';
  }
  try {
    const saved = window.localStorage.getItem(LANGUAGE_STORAGE_KEY);
    if (saved === 'en' || saved === 'te') {
      return saved;
    }
  } catch {
    // Ignore storage access errors in restricted browsing modes.
  }
  return 'en';
}

function syncDocumentLanguage(language: string): void {
  if (typeof document !== 'undefined') {
    document.documentElement.lang = language === 'te' ? 'te' : 'en';
  }
}

export function persistLanguagePreference(language: SupportedLanguage): void {
  try {
    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, language);
  } catch {
    // Ignore storage access errors.
  }
}

const initialLanguage = readStoredLanguage();

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: enTranslation },
    te: { translation: teTranslation },
  },
  lng: initialLanguage,
  fallbackLng: 'en',
  interpolation: {
    escapeValue: false,
  },
});

syncDocumentLanguage(initialLanguage);

i18n.on('languageChanged', (lng) => {
  syncDocumentLanguage(lng);
  if (lng === 'en' || lng === 'te') {
    persistLanguagePreference(lng);
  }
});

export default i18n;
