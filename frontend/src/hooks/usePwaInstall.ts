import { useCallback, useEffect, useState } from 'react';

export interface BeforeInstallPromptEvent extends Event {
  readonly platforms: string[];
  readonly userChoice: Promise<{
    outcome: 'accepted' | 'dismissed';
    platform: string;
  }>;
  prompt(): Promise<void>;
}

const DISMISS_STORAGE_KEY = 'civicpulse_pwa_install_dismissed';

function checkIsStandalone(): boolean {
  if (typeof window === 'undefined') {
    return false;
  }
  const displayModeStandalone =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(display-mode: standalone)').matches;
  const iosStandalone =
    Boolean((window.navigator as Navigator & { standalone?: boolean }).standalone);
  return displayModeStandalone || iosStandalone;
}

function detectPlatformHints(): { isIos: boolean; isAndroid: boolean } {
  if (typeof navigator === 'undefined') {
    return { isIos: false, isAndroid: false };
  }
  const ua = navigator.userAgent || '';
  const isIos =
    /iPad|iPhone|iPod/.test(ua) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const isAndroid = /Android/i.test(ua);
  return { isIos, isAndroid };
}

function readDismissedFlag(): boolean {
  try {
    return window.sessionStorage.getItem(DISMISS_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

function persistDismissedFlag(value: boolean): void {
  try {
    if (value) {
      window.sessionStorage.setItem(DISMISS_STORAGE_KEY, 'true');
    } else {
      window.sessionStorage.removeItem(DISMISS_STORAGE_KEY);
    }
  } catch {
    // Ignore storage access errors in restricted browsing modes.
  }
}

export function usePwaInstall() {
  const [deferredPrompt, setDeferredPrompt] =
    useState<BeforeInstallPromptEvent | null>(null);
  const [isStandalone, setIsStandalone] = useState<boolean>(checkIsStandalone);
  const [isDismissed, setIsDismissed] = useState<boolean>(readDismissedFlag);
  const [{ isIos, isAndroid }] = useState(detectPlatformHints);

  useEffect(() => {
    const handleBeforeInstallPrompt = (event: Event) => {
      event.preventDefault();
      setDeferredPrompt(event as BeforeInstallPromptEvent);
    };

    const handleAppInstalled = () => {
      setDeferredPrompt(null);
      setIsStandalone(true);
      persistDismissedFlag(false);
    };

    const mediaQuery =
      typeof window.matchMedia === 'function'
        ? window.matchMedia('(display-mode: standalone)')
        : null;

    const handleDisplayModeChange = (event: MediaQueryListEvent) => {
      setIsStandalone(event.matches);
    };

    window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
    window.addEventListener('appinstalled', handleAppInstalled);
    mediaQuery?.addEventListener('change', handleDisplayModeChange);

    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
      window.removeEventListener('appinstalled', handleAppInstalled);
      mediaQuery?.removeEventListener('change', handleDisplayModeChange);
    };
  }, []);

  const promptInstall = useCallback(async (): Promise<
    'accepted' | 'dismissed' | 'unavailable'
  > => {
    if (!deferredPrompt) {
      return 'unavailable';
    }
    await deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    setDeferredPrompt(null);

    if (outcome === 'dismissed') {
      setIsDismissed(true);
      persistDismissedFlag(true);
    }
    return outcome;
  }, [deferredPrompt]);

  const dismissInstallNotice = useCallback(() => {
    setIsDismissed(true);
    persistDismissedFlag(true);
  }, []);

  return {
    canPromptInstall: Boolean(deferredPrompt) && !isStandalone,
    isStandalone,
    isDismissed,
    isIos,
    isAndroid,
    promptInstall,
    dismissInstallNotice,
  };
}
