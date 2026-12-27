import { CssBaseline, ThemeProvider } from '@mui/material';
import { BrowserRouter } from 'react-router-dom';

import { AuthProvider } from './context/AuthContext';
import './i18n';
import { AppRoutes } from './routes/AppRoutes';
import { civicPulseTheme } from './theme/theme';

export function App() {
  return (
    <ThemeProvider theme={civicPulseTheme}>
      <CssBaseline />
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
