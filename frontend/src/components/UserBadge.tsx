/**
 * src/components/UserBadge.tsx
 *
 * Header badge showing the logged-in user's initials + name and a Logout button.
 * Drop this into any page header.
 */

import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface UserBadgeProps {
  compact?: boolean;
}

export default function UserBadge({ compact = false }: UserBadgeProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    }
    if (dropdownOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [dropdownOpen]);

  if (!user) return null;

  const initials = user.fullName
    ? user.fullName
        .split(' ')
        .map((n) => n[0])
        .join('')
        .toUpperCase()
        .slice(0, 2)
    : user.email.slice(0, 2).toUpperCase();

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  if (compact) {
    return (
      <div className="user-badge-compact-wrapper" ref={dropdownRef}>
        <button
          type="button"
          className="user-badge-circle"
          onClick={() => setDropdownOpen((prev) => !prev)}
          title={`${user.fullName || user.email} (Click for menu)`}
          aria-label="User profile menu"
          aria-expanded={dropdownOpen}
        >
          {initials}
        </button>

        {dropdownOpen && (
          <div className="user-badge-dropdown">
            <div className="user-badge-dropdown__header">
              <div className="user-badge-dropdown__avatar">{initials}</div>
              <div className="user-badge-dropdown__details">
                <span className="user-badge-dropdown__name">{user.fullName || 'Farmer'}</span>
                <span className="user-badge-dropdown__email">{user.email}</span>
              </div>
            </div>
            <div className="user-badge-dropdown__divider" />
            <button
              id="logout-btn"
              className="user-badge-dropdown__logout"
              onClick={handleLogout}
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" y1="12" x2="9" y2="12" />
              </svg>
              Logout
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="user-badge">
      <div className="user-badge__avatar" title={user.email}>
        {initials}
      </div>
      <div className="user-badge__info">
        <span className="user-badge__name">
          {user.fullName || user.email}
        </span>
        <span className="user-badge__email">{user.email}</span>
      </div>
      <button
        id="logout-btn"
        className="user-badge__logout"
        onClick={handleLogout}
        title="Logout"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
          <polyline points="16 17 21 12 16 7" />
          <line x1="21" y1="12" x2="9" y2="12" />
        </svg>
        Logout
      </button>
    </div>
  );
}
