import { useEffect, useState } from 'react';
import { vi } from 'vitest';

export const mockUpdateServiceWorker = vi.fn().mockResolvedValue(undefined);
export const mockTriggerNeedRefresh = {
  setter: null as ((value: boolean) => void) | null,
};

export function useRegisterSW() {
  const [needRefresh, setNeedRefresh] = useState(false);
  const [offlineReady, setOfflineReady] = useState(false);

  useEffect(() => {
    mockTriggerNeedRefresh.setter = setNeedRefresh;
    return () => {
      mockTriggerNeedRefresh.setter = null;
    };
  }, []);

  return {
    needRefresh: [needRefresh, setNeedRefresh] as const,
    offlineReady: [offlineReady, setOfflineReady] as const,
    updateServiceWorker: mockUpdateServiceWorker,
  };
}
