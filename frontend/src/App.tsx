/**
 * src/App.tsx
 * Root component — mounts React Router and declares all page routes.
 * All main routes are wrapped in ProtectedRoute — unauthenticated users
 * are redirected to /login automatically.
 */
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import AuthPage from './pages/AuthPage';
import Dashboard from './pages/Dashboard';
import FarmDetail from './pages/FarmDetail';
import FieldDetail from './pages/FieldDetail';
import DecisionTrace from './pages/DecisionTrace';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public route — login/register page */}
          <Route path="/login" element={<AuthPage />} />

          {/* Protected routes — require authentication */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/farms/:farmId"
            element={
              <ProtectedRoute>
                <FarmDetail />
              </ProtectedRoute>
            }
          />
          <Route
            path="/farms/:farmId/fields/:fieldId"
            element={
              <ProtectedRoute>
                <FieldDetail />
              </ProtectedRoute>
            }
          />
          <Route
            path="/farms/:farmId/fields/:fieldId/decisions/:decisionId"
            element={
              <ProtectedRoute>
                <DecisionTrace />
              </ProtectedRoute>
            }
          />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
