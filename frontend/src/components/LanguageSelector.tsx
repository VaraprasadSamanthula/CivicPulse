import TranslateOutlinedIcon from '@mui/icons-material/TranslateOutlined';
import { FormControl, MenuItem, Select, type SelectChangeEvent } from '@mui/material';
import { useTranslation } from 'react-i18next';

import type { SupportedLanguage } from '../i18n';

interface LanguageSelectorProps {
  fullWidth?: boolean;
}

export function LanguageSelector({ fullWidth = false }: LanguageSelectorProps) {
  const { i18n, t } = useTranslation();
  const currentLang: SupportedLanguage = i18n.language === 'te' ? 'te' : 'en';

  const handleChange = (event: SelectChangeEvent<SupportedLanguage>) => {
    const nextLang = event.target.value as SupportedLanguage;
    void i18n.changeLanguage(nextLang);
  };

  return (
    <FormControl size="small" fullWidth={fullWidth} sx={{ minWidth: 120 }}>
      <Select<SupportedLanguage>
        value={currentLang}
        onChange={handleChange}
        inputProps={{ 'aria-label': t('common.language') }}
        startAdornment={
          <TranslateOutlinedIcon
            fontSize="small"
            sx={{ mr: 0.75, color: 'text.secondary', flexShrink: 0 }}
          />
        }
        sx={{
          minHeight: 40,
          bgcolor: 'background.paper',
          fontSize: '0.875rem',
          fontWeight: 600,
        }}
      >
        <MenuItem value="en">{t('common.english')}</MenuItem>
        <MenuItem value="te">{t('common.telugu')}</MenuItem>
      </Select>
    </FormControl>
  );
}
