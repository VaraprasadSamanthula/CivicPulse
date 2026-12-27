import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';
import { Box, List, ListItem, ListItemIcon, ListItemText, Typography } from '@mui/material';
import { useTranslation } from 'react-i18next';

import {
  getPasswordRequirements,
  isCommonWeakPassword,
  type PasswordPolicyKind,
} from '../utils/passwordPolicy';

interface PasswordRequirementsChecklistProps {
  password: string;
  policy: PasswordPolicyKind;
}

export function PasswordRequirementsChecklist({
  password,
  policy,
}: PasswordRequirementsChecklistProps) {
  const { t } = useTranslation();
  const requirements = getPasswordRequirements(password, policy);
  const weakWarning = password.length >= 4 && isCommonWeakPassword(password);

  return (
    <Box
      aria-live="polite"
      sx={{
        p: 1.5,
        borderRadius: 1.5,
        bgcolor: 'background.default',
        border: '1px solid',
        borderColor: 'divider',
      }}
    >
      <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 700, display: 'block', mb: 0.75 }}>
        {t('auth.passwordChecklistTitle')}
      </Typography>
      <List dense disablePadding>
        {requirements.map((req) => (
          <ListItem
            key={req.key}
            disableGutters
            sx={{ py: 0.2 }}
            data-met={req.met ? 'true' : 'false'}
          >
            <ListItemIcon sx={{ minWidth: 28 }}>
              {req.met ? (
                <CheckCircleIcon
                  fontSize="small"
                  color="success"
                  aria-hidden="true"
                />
              ) : (
                <RadioButtonUncheckedIcon
                  fontSize="small"
                  color="disabled"
                  aria-hidden="true"
                />
              )}
            </ListItemIcon>
            <ListItemText
              primary={t(req.labelKey)}
              slotProps={{
                primary: {
                  variant: 'caption',
                  color: req.met ? 'success.main' : 'text.secondary',
                  sx: { fontWeight: req.met ? 600 : 400 },
                },
              }}
            />
          </ListItem>
        ))}
      </List>
      {weakWarning && (
        <Typography
          variant="caption"
          color="warning.main"
          sx={{ display: 'block', mt: 0.75, fontWeight: 600 }}
        >
          {t('validation.passwordCommonWeak')}
        </Typography>
      )}
    </Box>
  );
}
