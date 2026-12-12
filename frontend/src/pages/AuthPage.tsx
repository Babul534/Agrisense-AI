/**
 * src/pages/AuthPage.tsx
 *
 * Login / Sign Up page that gates the entire application.
 * Design: full-page green agri gradient background, centered glass card,
 *   left half = agri photo, right half = tabbed login/register form.
 */

import { useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

type Tab = 'login' | 'register';

export default function AuthPage() {
  const { login, register, isLoading } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const from = (location.state as { from?: { pathname: string } })?.from?.pathname ?? '/';

  // ── Form state ────────────────────────────────────────────────────────────
  const [tab, setTab] = useState<Tab>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [toast, setToast] = useState('');

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(''), 3000);
  };

  const resetForm = () => {
    setEmail('');
    setPassword('');
    setFullName('');
    setConfirmPassword('');
    setError('');
  };

  const switchTab = (t: Tab) => {
    setTab(t);
    resetForm();
  };

  // ── Submit ────────────────────────────────────────────────────────────────
  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');

    if (!email || !password) {
      setError('Email and password are required.');
      return;
    }

    if (tab === 'register') {
      if (password.length < 6) {
        setError('Password must be at least 6 characters.');
        return;
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match.');
        return;
      }
    }

    try {
      if (tab === 'login') {
        await login(email, password);
      } else {
        await register(email, password, fullName);
      }
      navigate(from, { replace: true });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Authentication failed. Please try again.');
    }
  };

  return (
    <div className="auth-bg">
      {/* Animated background particles */}
      <div className="auth-particles">
        {[...Array(6)].map((_, i) => (
          <div key={i} className={`auth-particle auth-particle--${i + 1}`} />
        ))}
      </div>

      {/* Toast notification */}
      {toast && (
        <div className="auth-toast">
          <span>ℹ️</span> {toast}
        </div>
      )}

      {/* Main card */}
      <div className="auth-card">
        {/* Left — agri photo */}
        <div className="auth-card__photo">
          <img
            src="/agri-login-hero.jpg"
            alt="AgriSense precision agricultural fields at golden hour"
            className="auth-card__img"
          />
          <div className="auth-card__photo-overlay">
            <div className="auth-card__badge">
              <span className="auth-card__badge-icon">🌱</span>
              <span>Precision Agronomic Platform</span>
            </div>
            <p className="auth-card__photo-tagline">
              Multi-Agent Clinical Intelligence · ICAR Validated
            </p>
          </div>
        </div>

        {/* Right — form */}
        <div className="auth-card__form-side">
          {/* Header */}
          <div className="auth-card__header">
            <div className="auth-card__logo">
              <span className="auth-card__logo-icon">🌾</span>
              <span className="auth-card__logo-label">AgriSense AI</span>
            </div>
            <h1 className="auth-card__title">Welcome to AgriSense</h1>
            <p className="auth-card__subtitle">
              Clinical agricultural intelligence &amp; precision decision support for your farm.
            </p>
          </div>

          {/* Tabs */}
          <div className="auth-tabs">
            <button
              id="auth-tab-login"
              className={`auth-tab ${tab === 'login' ? 'auth-tab--active' : ''}`}
              onClick={() => switchTab('login')}
              type="button"
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />
                <polyline points="10 17 15 12 10 7" />
                <line x1="15" y1="12" x2="3" y2="12" />
              </svg>
              Login
            </button>
            <button
              id="auth-tab-register"
              className={`auth-tab ${tab === 'register' ? 'auth-tab--active' : ''}`}
              onClick={() => switchTab('register')}
              type="button"
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <line x1="19" y1="8" x2="19" y2="14" />
                <line x1="22" y1="11" x2="16" y2="11" />
              </svg>
              Sign Up
            </button>
          </div>

          {/* Form */}
          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            {tab === 'register' && (
              <div className="auth-field">
                <label htmlFor="auth-fullname" className="auth-label">
                  Full Name
                </label>
                <input
                  id="auth-fullname"
                  type="text"
                  className="auth-input"
                  placeholder="Farmer's name (optional)"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  autoComplete="name"
                />
              </div>
            )}

            <div className="auth-field">
              <label htmlFor="auth-email" className="auth-label">
                Email Address
              </label>
              <input
                id="auth-email"
                type="email"
                className="auth-input"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
              />
            </div>

            <div className="auth-field">
              <label htmlFor="auth-password" className="auth-label">
                Password
              </label>
              <div className="auth-input-wrap">
                <input
                  id="auth-password"
                  type={showPass ? 'text' : 'password'}
                  className="auth-input auth-input--pass"
                  placeholder={tab === 'register' ? 'Minimum 6 characters' : '••••••••'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete={tab === 'login' ? 'current-password' : 'new-password'}
                />
                <button
                  type="button"
                  className="auth-eye-btn"
                  onClick={() => setShowPass((p) => !p)}
                  aria-label={showPass ? 'Hide password' : 'Show password'}
                >
                  {showPass ? '🙈' : '👁️'}
                </button>
              </div>
            </div>

            {tab === 'register' && (
              <div className="auth-field">
                <label htmlFor="auth-confirm" className="auth-label">
                  Confirm Password
                </label>
                <input
                  id="auth-confirm"
                  type={showPass ? 'text' : 'password'}
                  className="auth-input"
                  placeholder="Re-enter your password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  autoComplete="new-password"
                />
              </div>
            )}

            {/* Error message */}
            {error && (
              <div className="auth-error" role="alert">
                <span>⚠️</span> {error}
              </div>
            )}

            {/* Submit button */}
            <button
              id="auth-submit-btn"
              type="submit"
              className="auth-submit"
              disabled={isLoading}
            >
              {isLoading ? (
                <span className="auth-spinner" />
              ) : tab === 'login' ? (
                'Sign In'
              ) : (
                'Create Account'
              )}
            </button>

            {/* Divider */}
            <div className="auth-divider">
              <span>or continue with</span>
            </div>

            {/* Social login placeholders */}
            <div className="auth-social">
              <button
                type="button"
                id="auth-google-btn"
                className="auth-social-btn"
                onClick={() => showToast('Google login — coming soon!')}
              >
                <svg width="18" height="18" viewBox="0 0 48 48">
                  <path fill="#FFC107" d="M43.611,20.083H42V20H24v8h11.303c-1.649,4.657-6.08,8-11.303,8c-6.627,0-12-5.373-12-12c0-6.627,5.373-12,12-12c3.059,0,5.842,1.154,7.961,3.039l5.657-5.657C34.046,6.053,29.268,4,24,4C12.955,4,4,12.955,4,24c0,11.045,8.955,20,20,20c11.045,0,20-8.955,20-20C44,22.659,43.862,21.35,43.611,20.083z"/>
                  <path fill="#FF3D00" d="M6.306,14.691l6.571,4.819C14.655,15.108,19.000,12,24,12c3.059,0,5.842,1.154,7.961,3.039l5.657-5.657C34.046,6.053,29.268,4,24,4C16.318,4,9.656,8.337,6.306,14.691z"/>
                  <path fill="#4CAF50" d="M24,44c5.166,0,9.86-1.977,13.409-5.192l-6.19-5.238C29.211,35.091,26.715,36,24,36c-5.202,0-9.619-3.317-11.283-7.946l-6.522,5.025C9.505,39.556,16.227,44,24,44z"/>
                  <path fill="#1976D2" d="M43.611,20.083H42V20H24v8h11.303c-0.792,2.237-2.231,4.166-4.087,5.571c0.001-0.001,0.002-0.001,0.003-0.002l6.19,5.238C36.971,39.205,44,34,44,24C44,22.659,43.862,21.35,43.611,20.083z"/>
                </svg>
                Google
              </button>
              <button
                type="button"
                id="auth-microsoft-btn"
                className="auth-social-btn"
                onClick={() => showToast('Microsoft login — coming soon!')}
              >
                <svg width="18" height="18" viewBox="0 0 48 48">
                  <path fill="#FF3D00" d="M22 22H2V2h20z"/>
                  <path fill="#4CAF50" d="M46 22H26V2h20z"/>
                  <path fill="#1976D2" d="M22 46H2V26h20z"/>
                  <path fill="#FFC107" d="M46 46H26V26h20z"/>
                </svg>
                Microsoft
              </button>
            </div>
          </form>

          {/* Footer */}
          <p className="auth-footer">
            {tab === 'login' ? "Don't have an account?" : 'Already have an account?'}{' '}
            <button
              type="button"
              className="auth-footer-link"
              onClick={() => switchTab(tab === 'login' ? 'register' : 'login')}
            >
              {tab === 'login' ? 'Sign Up' : 'Sign In'}
            </button>
          </p>
        </div>
      </div>
    </div>
  );
}
