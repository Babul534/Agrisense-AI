/**
 * src/pages/FarmDetail.tsx
 *
 * Shows one farm's fields; "Add Field" form at the bottom.
 * New field appears immediately after creation without a page refresh.
 */

import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { deleteFarm, getFarm } from '../api/farms';
import { addField, deleteField } from '../api/fields';
import UserBadge from '../components/UserBadge';
import { getCropImage } from '../utils/cropImages';
import type { FarmProfile, FieldProfile } from '../types';

// ── helpers ───────────────────────────────────────────────────────────────────

function FieldCard({
  field,
  farmId,
  onDelete,
}: {
  field: FieldProfile;
  farmId: string;
  onDelete: () => void;
}) {
  const [deleting, setDeleting] = useState(false);
  const cropImage = getCropImage(field.crop_type);
  const cropCap = field.crop_type.charAt(0).toUpperCase() + field.crop_type.slice(1);

  async function handleDelete() {
    if (!field.field_id) return;
    if (!window.confirm(`Delete field "${field.field_id}"?`)) return;
    setDeleting(true);
    try {
      await deleteField(farmId, field.field_id);
      onDelete();
    } catch (e) {
      alert(`Delete failed: ${String(e)}`);
      setDeleting(false);
    }
  }

  return (
    <div className="field-card">
      <div className="field-card__left">
        <img
          src={cropImage}
          alt={`${cropCap} field`}
          className="field-card__thumb"
        />
        <div className="field-card__info">
          <h3 className="field-card__title">{cropCap} Plot</h3>
          <div className="field-card__pills">
            <span className="field-pill field-pill--soil">
              🪨 {field.soil_type ? field.soil_type.charAt(0).toUpperCase() + field.soil_type.slice(1) : 'Standard'} Soil
            </span>
            {field.computed_stage && (
              <span className="field-pill field-pill--stage">
                🌱 {field.computed_stage}
              </span>
            )}
            <span className="field-pill field-pill--date">
              📅 Sown: {field.sowing_date}
            </span>
          </div>
          {field.field_id && (
            <span style={{ fontSize: '0.74rem', color: 'var(--secondary)', fontFamily: 'monospace' }}>
              Plot ID: {field.field_id.slice(0, 8)}…{field.field_id.slice(-4)}
            </span>
          )}
        </div>
      </div>
      <div className="farm-card__actions">
        {field.field_id && (
          <Link
            className="btn btn--primary btn--sm"
            to={`/farms/${farmId}/fields/${field.field_id}`}
          >
            Run Advisory
          </Link>
        )}
        <button
          id={`delete-field-${field.field_id}`}
          className="btn btn--danger btn--sm"
          onClick={handleDelete}
          disabled={deleting}
        >
          {deleting ? '…' : 'Remove'}
        </button>
      </div>
    </div>
  );
}


// ── add-field form ────────────────────────────────────────────────────────────

interface AddFieldFormProps {
  farmId: string;
  onAdded: (updated: FarmProfile) => void;
}

function AddFieldForm({ farmId, onAdded }: AddFieldFormProps) {
  const [selectedCrop, setSelectedCrop] = useState('wheat');
  const [customCrop, setCustomCrop] = useState('');
  const [sowingDate, setSowingDate] = useState('');
  const [soilType, setSoilType] = useState('loamy');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const effectiveCrop = selectedCrop === 'other' ? customCrop.trim() : selectedCrop;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(false);
    if (!effectiveCrop || !sowingDate) {
      setError('Crop type and sowing date are required.');
      return;
    }
    setLoading(true);
    try {
      const updated = await addField(farmId, {
        crop_type: effectiveCrop.toLowerCase(),
        sowing_date: sowingDate,
        soil_type: soilType,
        computed_stage: null,
        last_soil_test: null,
      });
      onAdded(updated);
      setSelectedCrop('wheat');
      setCustomCrop('');
      setSowingDate('');
      setSoilType('loamy');
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
    } catch (err) {
      setError(String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="add-field-section">
      <h2 className="section-title">➕ Add Field</h2>
      <form className="add-field-form" onSubmit={handleSubmit} noValidate>
        <div className="form-row">
          <div className="form-group">
            <label className="form-label" htmlFor="crop-select">Crop Type</label>
            <select
              id="crop-select"
              className="form-input"
              value={selectedCrop}
              onChange={e => setSelectedCrop(e.target.value)}
            >
              <option value="wheat">🌾 Wheat</option>
              <option value="tomato">🍅 Tomato</option>
              <option value="rice">🍚 Rice (Paddy)</option>
              <option value="cotton">🧶 Cotton</option>
              <option value="maize">🌽 Maize (Corn)</option>
              <option value="potato">🥔 Potato</option>
              <option value="mustard">🌼 Mustard</option>
              <option value="soybean">🌱 Soybean</option>
              <option value="other">🌸 Other (Flowers, Vegetables, etc.)</option>
            </select>
            {selectedCrop === 'other' && (
              <input
                id="custom-crop-input"
                className="form-input"
                type="text"
                style={{ marginTop: '.5rem' }}
                placeholder="Type crop name (e.g. Flower, Chilli, Marigold)"
                value={customCrop}
                onChange={e => setCustomCrop(e.target.value)}
                required
              />
            )}
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="sowing-date-input">Sowing Date</label>
            <input
              id="sowing-date-input"
              className="form-input"
              type="date"
              value={sowingDate}
              onChange={e => setSowingDate(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="soil-type-select">Soil Type</label>
            <select
              id="soil-type-select"
              className="form-input"
              value={soilType}
              onChange={e => setSoilType(e.target.value)}
            >
              <option value="loamy">Loamy</option>
              <option value="clayey">Clayey</option>
              <option value="sandy">Sandy</option>
              <option value="silty">Silty</option>
              <option value="black">Black</option>
              <option value="red">Red</option>
            </select>
          </div>
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}
        {success && <p className="form-success" role="status">✅ Field added successfully!</p>}

        <button id="add-field-submit-btn" type="submit" className="btn btn--primary" disabled={loading}>
          {loading ? 'Adding…' : 'Add Field'}
        </button>
      </form>
    </section>
  );
}

import { EmptyState, ErrorState, LoadingState } from '../components/common/StateBox';

export default function FarmDetail() {
  const { farmId } = useParams<{ farmId: string }>();
  const navigate = useNavigate();
  const [farm, setFarm] = useState<FarmProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadFarmData = useCallback(async () => {
    if (!farmId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getFarm(farmId);
      setFarm(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [farmId]);

  useEffect(() => {
    if (!farmId) return;
    let cancelled = false;
    getFarm(farmId)
      .then(data => {
        if (!cancelled) setFarm(data);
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
  }, [farmId]);

  async function handleDeleteFarm() {
    if (!farm?.farm_id) return;
    if (!window.confirm(`Delete "${farm.owner_name}'s farm" and all its fields?`)) return;
    setDeleting(true);
    try {
      await deleteFarm(farm.farm_id);
      navigate('/');
    } catch (e) {
      alert(`Delete failed: ${String(e)}`);
      setDeleting(false);
    }
  }

  function handleFieldDeleted(fieldId: string) {
    setFarm(prev =>
      prev
        ? { ...prev, fields: prev.fields.filter(f => f.field_id !== fieldId) }
        : prev,
    );
  }

  function handleFieldAdded(updated: FarmProfile) {
    setFarm(updated);
  }

  if (loading) {
    return (
      <div className="page">
        <LoadingState message="Loading farm details and fields…" submessage="Fetching from AgriSense database" />
      </div>
    );
  }

  if (error || !farm) {
    return (
      <div className="page">
        <ErrorState
          title="Failed to Load Farm"
          error={error ?? 'Farm profile not found'}
          onRetry={loadFarmData}
          backLink={{ to: '/', label: 'Back to Dashboard' }}
        />
      </div>
    );
  }

  return (
    <div className="field-page">
      {/* ── Ambient blurred greenhouse backdrop ── */}
      <div className="dashboard-bg-image" aria-hidden="true" />
      <div className="dashboard-bg-overlay" aria-hidden="true" />

      <div className="field-container">
        {/* ── Top Navigation Bar ── */}
        <header className="field-navbar">
          <nav className="field-breadcrumb" aria-label="Breadcrumb">
            <Link to="/">🌾 Dashboard</Link>
            <span className="field-breadcrumb__sep">/</span>
            <span className="field-breadcrumb__current">📍 {farm.owner_name}'s Farm</span>
          </nav>

          <div className="field-navbar__actions">
            <Link to="/" className="btn-nav-back">
              Back to Dashboard
            </Link>
            <UserBadge compact={true} />
          </div>
        </header>

        {/* ── Farm Hero Banner ── */}
        <section className="field-hero" aria-label="Farm Header">
          <div className="field-hero__left">
            <div className="field-hero__icon-halo">🌾</div>
            <div className="field-hero__titles">
              <h1 className="field-hero__title">{farm.owner_name}'s Farm</h1>
              <div className="field-hero__tags">
                <span className="field-hero-chip">📍 Location: {farm.location}</span>
                <span className="field-hero-chip">🌱 {farm.fields.length} Active Field{farm.fields.length !== 1 ? 's' : ''}</span>
                <span className="field-hero-chip field-hero-chip--code">🆔 {farm.farm_id?.slice(0, 8)}…</span>
              </div>
            </div>
          </div>

          <button
            id="delete-farm-detail-btn"
            className="btn btn--danger"
            onClick={handleDeleteFarm}
            disabled={deleting}
          >
            {deleting ? 'Deleting…' : 'Delete Farm'}
          </button>
        </section>

        <main className="page-main">
          {/* ── fields list ── */}
          <section className="fields-section">
            <h2 className="section-title">
              Fields ({farm.fields.length})
            </h2>

            {farm.fields.length === 0 ? (
              <EmptyState
                icon="🌿"
                title="No Fields Registered"
                description="This farm doesn't have any fields yet. Use the form below to register your first crop field and start running AI advisories."
              />
            ) : (
              <div className="field-list">
                {farm.fields.map(field => (
                  <FieldCard
                    key={field.field_id ?? field.crop_type}
                    field={field}
                    farmId={farm.farm_id!}
                    onDelete={() => handleFieldDeleted(field.field_id!)}
                  />
                ))}
              </div>
            )}
          </section>

          {/* ── add field form ── */}
          {farmId && (
            <AddFieldForm farmId={farmId} onAdded={handleFieldAdded} />
          )}
        </main>
      </div>
    </div>
  );
}
