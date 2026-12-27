export type PasswordPolicyKind = 'citizen_pilot' | 'privileged';

export const PRIVILEGED_PASSWORD_MIN_LENGTH = 15;
export const CITIZEN_PILOT_PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_LENGTH = 128;

const COMMON_WEAK_PASSWORDS = new Set([
  'password',
  'password1',
  'password12',
  'password123',
  'password@1',
  'password@123',
  'p@ssword',
  'p@ssw0rd',
  'passw0rd',
  'pass@123',
  'pass@1234',
  'qwerty',
  'qwerty123',
  'qwerty@123',
  'admin',
  'admin123',
  'admin@123',
  'admin@1234',
  'welcome',
  'welcome1',
  'welcome@1',
  'welcome@123',
  'civicpulse',
  'civicpulse1',
  'civicpulse123',
  'civicpulse@1',
  'civicpulse@123',
  'test1234',
  'test@123',
  'test@1234',
  'demo@123',
  'demo@1234',
  'user@123',
  'letmein',
  'changeme',
  'iloveyou',
  '12345678',
  '123456789',
  '1234567890',
  'abc12345',
  'abcd1234',
  'india@123',
]);

const WEAK_ALPHA_CORES = new Set([
  'password',
  'passwrd',
  'pass',
  'qwerty',
  'qwertyui',
  'qwertyuiop',
  'admin',
  'administrator',
  'welcome',
  'civicpulse',
  'letmein',
  'changeme',
  'iloveyou',
  'test',
  'testing',
  'demo',
  'sample',
  'user',
  'citizen',
  'worker',
  'asdf',
  'asdfgh',
  'zxcvbn',
  'abcdef',
  'abcdefgh',
  'india',
]);

const SPECIAL_CHAR_RE = /[^A-Za-z0-9\s]/;

export function isCommonWeakPassword(password: string): boolean {
  const lowered = password.trim().toLowerCase();
  if (!lowered) return false;
  if (COMMON_WEAK_PASSWORDS.has(lowered)) {
    return true;
  }
  if (new Set(password).size <= 4) {
    return true;
  }
  const alphaCore = lowered.replace(/[^a-z]/g, '');
  if (alphaCore && WEAK_ALPHA_CORES.has(alphaCore) && password.length < PRIVILEGED_PASSWORD_MIN_LENGTH) {
    return true;
  }
  if (
    password.length < PRIVILEGED_PASSWORD_MIN_LENGTH &&
    (lowered.includes('123456') || lowered.includes('abcdef') || lowered.includes('qwerty'))
  ) {
    return true;
  }
  return false;
}

export interface PasswordRequirementCheck {
  key: 'min8' | 'min15' | 'uppercase' | 'lowercase' | 'number' | 'special' | 'max128';
  labelKey: string;
  met: boolean;
}

export function getPasswordRequirements(
  password: string,
  policy: PasswordPolicyKind,
): PasswordRequirementCheck[] {
  if (policy === 'citizen_pilot') {
    return [
      {
        key: 'min8',
        labelKey: 'auth.reqMin8',
        met: password.length >= CITIZEN_PILOT_PASSWORD_MIN_LENGTH,
      },
      {
        key: 'uppercase',
        labelKey: 'auth.reqUppercase',
        met: /[A-Z]/.test(password),
      },
      {
        key: 'lowercase',
        labelKey: 'auth.reqLowercase',
        met: /[a-z]/.test(password),
      },
      {
        key: 'number',
        labelKey: 'auth.reqNumber',
        met: /[0-9]/.test(password),
      },
      {
        key: 'special',
        labelKey: 'auth.reqSpecial',
        met: SPECIAL_CHAR_RE.test(password),
      },
    ];
  }

  return [
    {
      key: 'min15',
      labelKey: 'auth.reqMin15',
      met: password.length >= PRIVILEGED_PASSWORD_MIN_LENGTH,
    },
    {
      key: 'max128',
      labelKey: 'auth.reqMax128',
      met: password.length > 0 && password.length <= PASSWORD_MAX_LENGTH,
    },
  ];
}

export function getPasswordValidationErrorKey(
  password: string,
  policy: PasswordPolicyKind,
): string | null {
  if (password.length > PASSWORD_MAX_LENGTH) {
    return 'validation.passwordMax';
  }

  if (policy === 'citizen_pilot') {
    if (password.length < CITIZEN_PILOT_PASSWORD_MIN_LENGTH) {
      return 'validation.passwordPilotMin';
    }
    if (!/[A-Z]/.test(password)) {
      return 'validation.passwordUppercase';
    }
    if (!/[a-z]/.test(password)) {
      return 'validation.passwordLowercase';
    }
    if (!/[0-9]/.test(password)) {
      return 'validation.passwordNumber';
    }
    if (!SPECIAL_CHAR_RE.test(password)) {
      return 'validation.passwordSpecial';
    }
    if (isCommonWeakPassword(password)) {
      return 'validation.passwordCommonWeak';
    }
    return null;
  }

  if (password.length < PRIVILEGED_PASSWORD_MIN_LENGTH) {
    return 'validation.passwordMin';
  }
  if (isCommonWeakPassword(password)) {
    return 'validation.passwordCommonWeak';
  }
  return null;
}
