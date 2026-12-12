/**
 * src/components/ProtectedRoute.tsx
 *
 * Guards all app routes — redirects to /login if the user is not authenticated.
 */

import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface Props {
  children: React.ReactNode;
}

export default function ProtectedRoute({ children }: Props) {
  const { token } = useAuth();
  const location = useLocation();

  if (!token) {
    // Pass current location so we can redirect back after login
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
}
