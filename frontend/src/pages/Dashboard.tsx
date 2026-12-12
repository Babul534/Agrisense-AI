/**
 * src/pages/Dashboard.tsx
 *
 * Lists all farms (real API data). Provides a "Create Farm" modal.
 * After creation the farm appears immediately — no manual refresh.
 */

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { createFarm, deleteFarm, listFarms } from '../api/farms';
import { getFeedbackSummary } from '../api/feedback';
import type { FarmProfile, FeedbackSummaryResponse } from '../types';
import UserBadge from '../components/UserBadge';
import { useAuth } from '../context/AuthContext';
import { getCropImage } from '../utils/cropImages';

// ── helpers ───────────────────────────────────────────────────────────────────

function FarmCard({ farm, onDelete }: { farm: FarmProfile; onDelete: () => void }) {
  const [deleting, setDeleting] = useState(false);
  const primaryCropType = farm.fields[0]?.crop_type || 'wheat';
  const cropPhoto = getCropImage(primaryCropType);
  const cropLabel = farm.fields[0]?.crop_type
    ? farm.fields[0].crop_type.charAt(0).toUpperCase() + farm.fields[0].crop_type.slice(1)
    : 'Mixed Crops';

  async function handleDelete() {
    if (!farm.farm_id) return;
    if (!window.confirm(`Delete "${farm.owner_name}'s farm"? This cannot be undone.`)) return;
    setDeleting(true);
    try {
      await deleteFarm(farm.farm_id);
      onDelete();
    } catch (e) {
      alert(`Delete failed: ${String(e)}`);
      setDeleting(false);
    }
  }

  return (
    <article className="farm-card">
      <div className="farm-card__header-media">
        <img
          src={cropPhoto}
          alt={`${cropLabel} field`}
          className="farm-card__header-img"
        />
        <span className="farm-card__crop-badge">
          🌱 {cropLabel}
        </span>
      </div>
      <div className="farm-card__body">
        <h2 className="farm-card__name">{farm.owner_name}'s Farm</h2>
        <p className="farm-card__loc">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/>
            <circle cx="12" cy="10" r="3"/>
          </svg>
          <span>{farm.location}</span>
        </p>
        <p className="farm-card__fields">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 22V8M8 6l4-4 4 4M7 11l5-3 5 3M6 16l6-3 6 3"/>
          </svg>
          <span>{farm.fields.length} Active Field{farm.fields.length !== 1 ? 's' : ''}</span>
        </p>
      </div>
      <div className="farm-card__actions">
        <Link className="btn btn--primary" to={`/farms/${farm.farm_id}`}>
          View Fields
        </Link>
        <button
          id={`delete-farm-${farm.farm_id}`}
          className="btn btn--danger"
          onClick={handleDelete}
          disabled={deleting}
        >
          {deleting ? 'Deleting…' : 'Delete'}
        </button>
      </div>
    </article>
  );
}

// ── modal ─────────────────────────────────────────────────────────────────────

interface CreateFarmModalProps {
  onClose: () => void;
  onCreate: (farm: FarmProfile) => void;
}

function CreateFarmModal({ onClose, onCreate }: CreateFarmModalProps) {
  const { user } = useAuth();
  const [ownerName, setOwnerName] = useState(user?.fullName || '');
  const [location, setLocation] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!ownerName.trim() || !location.trim()) {
      setError('Both fields are required.');
      return;
    }
    setLoading(true);
    try {
      const newFarm = await createFarm({ owner_name: ownerName.trim(), location: location.trim(), fields: [] });
      onCreate(newFarm);
      onClose();
    } catch (err) {
      setError(String(err));
      setLoading(false);
    }
  }

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="create-farm-title">
      <div className="modal">
        <div className="modal__header">
          <h2 id="create-farm-title" className="modal__title">🌱 Create New Farm</h2>
          <button id="close-modal-btn" className="modal__close" onClick={onClose} aria-label="Close">✕</button>
        </div>

        <form className="modal__form" onSubmit={handleSubmit} noValidate>
          <label className="form-label" htmlFor="owner-name-input">
            Owner Name
          </label>
          <input
            id="owner-name-input"
            className="form-input"
            type="text"
            placeholder="e.g. Ravi Kumar"
            value={ownerName}
            onChange={e => setOwnerName(e.target.value)}
            autoFocus
            required
          />

          <label className="form-label" htmlFor="location-input">
            Location
          </label>
          <input
            id="location-input"
            className="form-input"
            type="text"
            placeholder="e.g. Guntur, Andhra Pradesh"
            value={location}
            onChange={e => setLocation(e.target.value)}
            required
          />

          {error && <p className="form-error" role="alert">{error}</p>}

          <div className="modal__footer">
            <button type="button" className="btn btn--ghost" onClick={onClose} disabled={loading}>
              Cancel
            </button>
            <button id="create-farm-submit-btn" type="submit" className="btn btn--primary" disabled={loading}>
              {loading ? 'Creating…' : 'Create Farm'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ── page ──────────────────────────────────────────────────────────────────────

import { EmptyState, ErrorState, LoadingState } from '../components/common/StateBox';

export default function Dashboard() {
  const [farms, setFarms] = useState<FarmProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [feedbackSummary, setFeedbackSummary] = useState<FeedbackSummaryResponse | null>(null);

  async function loadDashboardData() {
    setLoading(true);
    setError(null);
    try {
      const [farmsData, summaryData] = await Promise.all([
        listFarms(),
        getFeedbackSummary().catch(() => null),
      ]);
      setFarms(farmsData);
      if (summaryData) setFeedbackSummary(summaryData);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      listFarms(),
      getFeedbackSummary().catch(() => null),
    ])
      .then(([farmsData, summaryData]) => {
        if (cancelled) return;
        setFarms(farmsData);
        if (summaryData) setFeedbackSummary(summaryData);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function handleCreated(farm: FarmProfile) {
    setFarms(prev => [...prev, farm]);
  }

  function handleDeleted(farmId: string) {
    setFarms(prev => prev.filter(f => f.farm_id !== farmId));
  }

  return (
    <div className="dashboard-page">
      {/* ── Ambient Blurred Background Layers ── */}
      <div className="dashboard-bg-image" aria-hidden="true" />
      <div className="dashboard-bg-overlay" aria-hidden="true" />

      <div className="dashboard-container">
        {/* ── Top Navigation Bar ── */}
        <header className="dashboard-navbar">
          <div className="dashboard-navbar__brand">
            <div className="dashboard-navbar__logo-wrap">
              <span className="dashboard-navbar__logo">🌾</span>
            </div>
            <div className="dashboard-navbar__titles">
              <h1 className="dashboard-navbar__title">AgriSense Dashboard</h1>
              <p className="dashboard-navbar__subtitle">Manage your farms and run AI-powered advisories</p>
            </div>
          </div>

          <div className="dashboard-navbar__actions">
            <UserBadge compact={true} />
            <button
              id="open-create-farm-btn"
              className="btn-create-farm"
              onClick={() => setShowModal(true)}
            >
              <span className="btn-create-farm__icon">+</span>
              <span>Create Farm</span>
              <span className="btn-create-farm__caret">⌄</span>
            </button>
          </div>
        </header>

        {/* ── Photographic Crop/Field Hero Banner ── */}
        <section className="dashboard-hero-banner" aria-label="Agronomic Overview">
          <div className="dashboard-hero-banner__bg" />
          <div className="dashboard-hero-banner__overlay" />
          <div className="dashboard-hero-banner__content">
            <span className="dashboard-hero-badge">
              🌾 Precision Agronomic Intelligence
            </span>
            <h2 className="dashboard-hero-title">
              Autonomous Crop Monitoring &amp; Decision Synthesis
            </h2>
            <p className="dashboard-hero-desc">
              Ground-level phenology tracking, multi-spectral foliar diagnostics, and cross-validated multi-agent advisories for sustainable farm yields.
            </p>
          </div>
        </section>

        {/* ── Main Content Area ── */}
        <main className="dashboard-content">
          {/* ── AI Advisory Validation & Trust Section ── */}
          <section className="dashboard-section" id="dashboard-feedback-summary" aria-label="AI Advisory Validation & Trust">
            <h2 className="dashboard-section-heading">AI Advisory Validation &amp; Trust</h2>

            <div className="metrics-glass-grid">
              {/* Card 1: Satisfaction Rate (Forest Green / Sprout) */}
              <div className="metric-glass-card metric-glass-card--emerald">
                <div className="metric-glass-card__icon-box metric-glass-card__icon-box--emerald" title="Foliar Health & Satisfaction">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/>
                    <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>
                  </svg>
                </div>
                <div className="metric-glass-card__content">
                  <div className="metric-glass-card__value metric-glass-card__value--emerald" id="dash-stat-rate">
                    {feedbackSummary && feedbackSummary.total_feedback > 0 ? `${feedbackSummary.satisfaction_rate_pct}%` : '100%'}
                  </div>
                  <div className="metric-glass-card__label">Satisfaction Rate</div>
                </div>
              </div>

              {/* Card 2: Field Reviews (Warm Soil / Strata Layers) */}
              <div className="metric-glass-card metric-glass-card--blue">
                <div className="metric-glass-card__icon-box metric-glass-card__icon-box--blue" title="Soil Strata & Field Evaluations">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M2 7l10-4 10 4-10 4-10-4Z"/>
                    <path d="M2 12l10 4 10-4"/>
                    <path d="M2 17l10 4 10-4"/>
                  </svg>
                </div>
                <div className="metric-glass-card__content">
                  <div className="metric-glass-card__value metric-glass-card__value--blue" id="dash-stat-total">
                    {feedbackSummary ? feedbackSummary.total_feedback : 1}
                  </div>
                  <div className="metric-glass-card__label">Total Field Reviews</div>
                </div>
              </div>

              {/* Card 3: Validated Advisories (Wheat Gold / Grain Stalk) */}
              <div className="metric-glass-card metric-glass-card--amber">
                <div className="metric-glass-card__icon-box metric-glass-card__icon-box--amber" title="Validated Yield Recommendations">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M12 22V8M8 6l4-4 4 4M7 11l5-3 5 3M6 16l6-3 6 3"/>
                  </svg>
                </div>
                <div className="metric-glass-card__content">
                  <div className="metric-glass-card__value metric-glass-card__value--amber" id="dash-stat-up">
                    {feedbackSummary ? feedbackSummary.thumbs_up_count : 1}
                  </div>
                  <div className="metric-glass-card__label">Helpful Advisories</div>
                </div>
              </div>

              {/* Card 4: Under Refinement (Alert Rust / Pruning Shears) */}
              <div className="metric-glass-card metric-glass-card--coral">
                <div className="metric-glass-card__icon-box metric-glass-card__icon-box--coral" title="Field Interventions & Refinements">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <circle cx="6" cy="6" r="3"/>
                    <circle cx="6" cy="18" r="3"/>
                    <path d="M8.5 7.5L20 19M8.5 16.5L20 5"/>
                  </svg>
                </div>
                <div className="metric-glass-card__content">
                  <div className="metric-glass-card__value metric-glass-card__value--coral" id="dash-stat-down">
                    {feedbackSummary ? feedbackSummary.thumbs_down_count : 0}
                  </div>
                  <div className="metric-glass-card__label">Needs Calibration</div>
                </div>
              </div>
            </div>
          </section>

          {/* ── My Farms Section ── */}
          <section className="dashboard-section" aria-label="My Farms">
            <h2 className="dashboard-section-heading">My Farms</h2>

            {loading && (
              <LoadingState
                message="Loading your farms and agronomic data…"
                submessage="Connecting to AgriSense AI backend"
              />
            )}

            {!loading && error && (
              <ErrorState
                title="Failed to Load Dashboard Farms"
                error={error}
                onRetry={loadDashboardData}
              />
            )}

            {!loading && !error && farms.length === 0 && (
              <EmptyState
                icon="🌱"
                title="No Farms Registered Yet"
                description="Create your first farm to track field conditions, monitor soil nutrients, and run multi-agent decision pipelines."
                action={{
                  label: "+ Create Your First Farm",
                  onClick: () => setShowModal(true),
                  id: "empty-create-farm-btn",
                }}
              />
            )}

            {!loading && !error && farms.length > 0 && (
              <div className="farm-grid">
                {farms.map(farm => (
                  <FarmCard
                    key={farm.farm_id}
                    farm={farm}
                    onDelete={() => handleDeleted(farm.farm_id!)}
                  />
                ))}
              </div>
            )}
          </section>
        </main>

      </div>

      {showModal && (
        <CreateFarmModal
          onClose={() => setShowModal(false)}
          onCreate={handleCreated}
        />
      )}
    </div>
  );
}
