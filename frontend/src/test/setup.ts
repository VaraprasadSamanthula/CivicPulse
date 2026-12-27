import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

import { clearCsrfToken } from '../api/client';
import i18n from '../i18n';

afterEach(async () => {
  cleanup();
  clearCsrfToken();
  window.sessionStorage.clear();
  window.localStorage.clear();
  await i18n.changeLanguage('en');
});
