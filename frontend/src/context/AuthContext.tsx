/**
 * src/context/AuthContext.tsx
 *
 * Global authentication state.
 * - Stores JWT in localStorage for persistence across page reloads.
 * - Provides login(), register(), logout() helpers.
 * - Exposes user info (email, fullName) to the whole app.
 */

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';

// ── Types ─────────────────────────────────────────────────────────────────────

export interface AuthUser {
  userId: string;
  email: string;
  fullName: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => void;
}

// ── Context ───────────────────────────────────────────────────────────────────

const AuthContext = createContext<AuthContextValue | null>(null);

const BASE_URL =
  (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000';

const TOKEN_KEY = 'agrisense_token';
const USER_KEY = 'agrisense_user';

// ── Provider ──────────────────────────────────────────────────────────────────

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem(TOKEN_KEY),
  );
  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? (JSON.parse(raw) as AuthUser) : null;
    } catch {
      return null;
    }
  });
  const [isLoading, setIsLoading] = useState(false);

  // Keep localStorage in sync whenever token/user changes
  useEffect(() => {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  }, [token]);

  useEffect(() => {
    if (user) {
      localStorage.setItem(USER_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(USER_KEY);
    }
  }, [user]);

  /** Call backend and store credentials. Throws on error (caller shows message). */
  const _handleAuthResponse = useCallback(
    async (endpoint: string, body: Record<string, string>) => {
      setIsLoading(true);
      try {
        const res = await fetch(`${BASE_URL}${endpoint}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });

        const data = await res.json();

        if (!res.ok) {
          throw new Error(
            data?.detail ?? `Authentication failed (${res.status})`,
          );
        }

        setToken(data.access_token);
        setUser({
          userId: data.user_id,
          email: data.email,
          fullName: data.full_name ?? '',
        });
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  const login = useCallback(
    (email: string, password: string) =>
      _handleAuthResponse('/auth/login', { email, password }),
    [_handleAuthResponse],
  );

  const register = useCallback(
    (email: string, password: string, fullName: string) =>
      _handleAuthResponse('/auth/register', { email, password, full_name: fullName }),
    [_handleAuthResponse],
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, token, isLoading, login, register, logout }),
    [user, token, isLoading, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// ── Hook ──────────────────────────────────────────────────────────────────────

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside <AuthProvider>');
  }
  return ctx;
}
