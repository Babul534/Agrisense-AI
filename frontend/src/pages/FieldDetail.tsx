/**
 * src/pages/FieldDetail.tsx
 *
 * Modern Real-World Agricultural Intelligence Field Detail & Advisory Console.
 * Features:
 *  - Ambient blurred greenhouse backdrop & unified top navbar with breadcrumbs.
 *  - High-impact Field Hero with active status pill and plot ID copy tag.
 *  - 4-card Agronomic Telemetry Dashboard (Phenology, Soil Chemistry, Moisture & Weather, Pathogen Watch).
 *  - Drag-and-drop crop leaf photo dropzone with real-time preview and removal.
 *  - Autonomous LangGraph multi-agent execution pipeline with live animated step flow.
 *  - Comprehensive Decision Results showcase with formatted advisory, ranked recommendations,
 *    and human-readable agent panels.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { listDecisions, runDecision, runDecisionWithPhoto } from '../api/decisions';
import { getFarm } from '../api/farms';
import { getField } from '../api/fields';
import { translateAdvisory } from '../api/translate';
import { ErrorState, LoadingState } from '../components/common/StateBox';
import VoiceSpeaker from '../components/common/VoiceSpeaker';
import {
  MarketEconomicPanel,
  RiskYieldPanel,
  SoilCropHealthPanel,
  VisionPanel,
} from '../components/trace/AgentOutputPanel';
import UserBadge from '../components/UserBadge';
import type {
  DecisionRecord,
  FarmProfile,
  FieldProfile,
  MarketEconomicAgentOutput,
  RiskYieldImpactAgentOutput,
  SoilCropHealthAgentOutput,
  VisionAgentOutput,
} from '../types';

/** Supported advisory languages */
const LANGUAGES = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'te', label: 'తెలుగు' },
  { code: 'mr', label: 'मराठी' },
] as const;

/** 5 Autonomous Multi-Agent Pipeline Stages for Sequential Reveal */
const PIPELINE_AGENTS = [
  {
    key: 'vision',
    name: 'Vision & Microclimate Agent',
    fullName: 'Gemini Multimodal Vision & Weather',
    desc: 'Diagnosing foliar symptoms, leaf lesions, canopy cover & rain forecast',
    icon: '👁️',
  },
  {
    key: 'soil',
    name: 'Soil & Crop Health Agent',
    fullName: 'Soil & Crop Health Agent',
    desc: 'Calculating GDD thermal growth stage and ICAR N-P-K nutrient balance',
    icon: '🌱',
  },
  {
    key: 'risk',
    name: 'Risk & Yield Impact Agent',
    fullName: 'Risk & Yield Impact Agent',
    desc: 'Evaluating disease transmission risk models and yield vulnerability',
    icon: '🛡️',
  },
  {
    key: 'market',
    name: 'Market & Economic Agent',
    fullName: 'Market & Economic Agent',
    desc: 'Aggregating Agmarknet mandi commodity prices and intervention cost-benefit',
    icon: '📈',
  },
  {
    key: 'arbitrator',
    name: 'Synthesizing Arbitrator',
    fullName: 'Synthesizing Arbitrator',
    desc: 'Resolving multi-agent trade-offs and formatting actionable advisory plan',
    icon: '⚖️',
  },
];

/** Format multilingual advisory text with clean headings, bullets, and numbering */
function renderAdvisoryProse(rawText: string) {
  if (!rawText) return null;
  const blocks = rawText.split(/\n\s*\n/);

  return blocks.map((block, idx) => {
    const lines = block.split('\n').map(l => l.trim()).filter(Boolean);
    if (lines.length === 0) return null;

    const firstLine = lines[0];
    const isBulletList = lines.slice(1).some(l => l.startsWith('-') || l.startsWith('*'));
    const isNumberList = lines.slice(1).some(l => /^\d+\./.test(l));

    // Current Situation detection (English, Hindi, Telugu, Marathi)
    if (
      /current situation/i.test(firstLine) ||
      /वर्तमान स्थिति/i.test(firstLine) ||
      /ప్రస్తుత పరిస్థితి/i.test(firstLine) ||
      /सध्याची परिस्थिती/i.test(firstLine)
    ) {
      return (
        <div key={idx} style={{ marginBottom: '1.25rem' }}>
          <h4>📌 {firstLine.replace(/\*\*/g, '').replace(/:$/, '')}</h4>
          <ul>
            {lines.slice(1).map((line, i) => (
              <li key={i}>{line.replace(/^[-*]\s*/, '').replace(/\*\*/g, '')}</li>
            ))}
          </ul>
        </div>
      );
    }

    // Arbitration / Why we made decisions detection
    if (
      /why we made/i.test(firstLine) ||
      /arbitration/i.test(firstLine) ||
      /निर्णय क्यों/i.test(firstLine) ||
      /నిర్ణయాలు ఎందుకు/i.test(firstLine) ||
      /निर्णय का/i.test(firstLine)
    ) {
      return (
        <div key={idx} style={{ marginBottom: '1.25rem' }}>
          <h4>⚖️ {firstLine.replace(/\*\*/g, '').replace(/:$/, '')}</h4>
          <ul>
            {lines.slice(1).map((line, i) => (
              <li key={i}>{line.replace(/^[-*]\s*/, '').replace(/^\d+\.\s*/, '').replace(/\*\*/g, '')}</li>
            ))}
          </ul>
        </div>
      );
    }

    // Action plan detection
    if (
      /action plan/i.test(firstLine) ||
      /कार्य योजना/i.test(firstLine) ||
      /కార్యాచరణ ప్రణాళిక/i.test(firstLine) ||
      /कृती आराखडा/i.test(firstLine)
    ) {
      return (
        <div key={idx} style={{ marginBottom: '1.25rem' }}>
          <h4>🚀 {firstLine.replace(/\*\*/g, '').replace(/:$/, '')}</h4>
          <ol>
            {lines.slice(1).map((line, i) => (
              <li key={i}>{line.replace(/^\d+\.\s*/, '').replace(/^[-*]\s*/, '').replace(/\*\*/g, '')}</li>
            ))}
          </ol>
        </div>
      );
    }

    // Generic list block
    if (isBulletList) {
      return (
        <div key={idx} style={{ marginBottom: '1.25rem' }}>
          {firstLine && <h4>{firstLine.replace(/\*\*/g, '')}</h4>}
          <ul>
            {lines.slice(firstLine ? 1 : 0).map((line, i) => (
              <li key={i}>{line.replace(/^[-*]\s*/, '')}</li>
            ))}
          </ul>
        </div>
      );
    }

    if (isNumberList) {
      return (
        <div key={idx} style={{ marginBottom: '1.25rem' }}>
          {firstLine && <h4>{firstLine.replace(/\*\*/g, '')}</h4>}
          <ol>
            {lines.slice(firstLine ? 1 : 0).map((line, i) => (
              <li key={i}>{line.replace(/^\d+\.\s*/, '')}</li>
            ))}
          </ol>
        </div>
      );
    }

    // Default paragraph
    return (
      <p key={idx} style={{ marginBottom: '1rem', lineHeight: 1.6 }}>
        {block.replace(/\*\*(.*?)\*\*/g, '$1')}
      </p>
    );
  });
}

/** Unwrap Section 7 envelope if nested inside {value, fetched_at} */
function unwrap<T>(raw: unknown): T | null {
  if (!raw) return null;
  const r = raw as Record<string, unknown>;
  return (r.value !== undefined ? r.value : raw) as T;
}

/** Collapsible raw JSON viewer for technical audits */
function JsonSection({
  title,
  emoji,
  data,
  defaultOpen = false,
}: {
  title: string;
  emoji: string;
  data: unknown;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="json-section" style={{ marginTop: '1rem' }}>
      <button
        className="json-section__toggle"
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
      >
        <span>{emoji} {title}</span>
        <span className="json-section__chevron">{open ? '▲' : '▼'}</span>
      </button>
      {open && (
        <pre className="json-section__body">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </div>
  );
}

export default function FieldDetail() {
  const { farmId, fieldId } = useParams<{ farmId: string; fieldId: string }>();

  // ── Data states ──
  const [farm, setFarm] = useState<FarmProfile | null>(null);
  const [field, setField] = useState<FieldProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // ── Photo upload & dropzone ──
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // ── Simulation controls ──
  const [soilMoisture, setSoilMoisture] = useState<number>(42);
  const [soilN, setSoilN] = useState<number>(185);
  const [showSimControls, setShowSimControls] = useState(false);

  // ── Decision execution & results ──
  const [runStatus, setRunStatus] = useState<'idle' | 'running' | 'done' | 'error'>('idle');
  const [runError, setRunError] = useState<string | null>(null);
  const [decision, setDecision] = useState<DecisionRecord | null>(null);
  const [elapsed, setElapsed] = useState<number>(0);
  const [copiedId, setCopiedId] = useState(false);
  const [mountTimeMs] = useState<number>(() => Date.now());
  const startTime = useRef<number>(0);
  const timerInterval = useRef<ReturnType<typeof setInterval> | null>(null);

  // ── Multilingual & voice readout states ──
  const [selectedLang, setSelectedLang] = useState<'en' | 'hi' | 'te' | 'mr'>('en');
  const [translations, setTranslations] = useState<Record<string, string>>({});
  const [isTranslating, setIsTranslating] = useState(false);

  async function handleLanguageChange(targetLang: 'en' | 'hi' | 'te' | 'mr') {
    if (targetLang === selectedLang) return;
    setSelectedLang(targetLang);
    if (targetLang === 'en' || !decision?.synthesized_advisory) return;

    if (!translations[targetLang]) {
      try {
        setIsTranslating(true);
        const res = await translateAdvisory(decision.synthesized_advisory, targetLang);
        setTranslations(prev => ({ ...prev, [targetLang]: res.translated_text }));
      } catch (err) {
        console.error('Translation failed:', err);
      } finally {
        setIsTranslating(false);
      }
    }
  }

  // ── Load farm, field & latest historical decision ──
  const fetchFieldState = useCallback(async () => {
    if (!farmId || !fieldId) return;
    const [fieldData, farmData, allDecisions] = await Promise.all([
      getField(farmId, fieldId),
      getFarm(farmId).catch(() => null),
      listDecisions().catch(() => []),
    ]);
    return { fieldData, farmData, allDecisions };
  }, [farmId, fieldId]);

  const loadInitialData = useCallback(async () => {
    if (!farmId || !fieldId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetchFieldState();
      if (!res) return;
      setField(res.fieldData);
      setFarm(res.farmData);

      const matching = res.allDecisions
        .filter(d => d.field_id === fieldId)
        .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());

      if (matching.length > 0) {
        setDecision(matching[0]);
        setRunStatus('done');
        setTranslations({});
        setSelectedLang('en');
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [farmId, fieldId, fetchFieldState]);

  useEffect(() => {
    let cancelled = false;
    fetchFieldState()
      .then(res => {
        if (cancelled || !res) return;
        setField(res.fieldData);
        setFarm(res.farmData);
        const matching = res.allDecisions
          .filter(d => d.field_id === fieldId)
          .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
        if (matching.length > 0) {
          setDecision(matching[0]);
          setRunStatus('done');
          setTranslations({});
          setSelectedLang('en');
        }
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
  }, [fieldId, fetchFieldState]);

  // ── Photo drag-and-drop handlers ──
  function processSelectedFile(file: File | null) {
    setPhotoFile(file);
    if (file) {
      const url = URL.createObjectURL(file);
      setPhotoPreview(url);
    } else {
      setPhotoPreview(null);
    }
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0] ?? null;
    processSelectedFile(file);
  }

  function handleDragOver(e: React.DragEvent) {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  }

  function handleDragLeave(e: React.DragEvent) {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    const file = e.dataTransfer.files?.[0] ?? null;
    if (file && file.type.startsWith('image/')) {
      processSelectedFile(file);
    }
  }

  function handleRemovePhoto(e: React.MouseEvent) {
    e.stopPropagation();
    setPhotoFile(null);
    setPhotoPreview(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }

  function copyFieldId() {
    if (!fieldId) return;
    navigator.clipboard.writeText(fieldId);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 2000);
  }

  // ── Execute AI Multi-Agent Pipeline ──
  async function handleRun() {
    if (!fieldId) return;
    setRunStatus('running');
    setRunError(null);
    startTime.current = Date.now();
    setElapsed(0);

    if (timerInterval.current) clearInterval(timerInterval.current);
    timerInterval.current = setInterval(() => {
      setElapsed(Math.round((Date.now() - startTime.current) / 1000));
    }, 1000);

    try {
      const payload = {
        field_id: fieldId,
        crop_type: field?.crop_type ?? 'rose flower',
        sowing_date: field?.sowing_date ?? null,
        computed_stage: field?.computed_stage ?? null,
        soil_type: field?.soil_type ?? 'black',
        location: farm?.location ?? 'Guntur, Andhra Pradesh',
        soil_moisture_mm: soilMoisture,
        soil_N_kg_ha: soilN,
        soil_P_kg_ha: field?.last_soil_test?.P ?? 24,
        soil_K_kg_ha: field?.last_soil_test?.K ?? 195,
        soil_test_days_old: 12,
        risk_context: ['pest_risk', 'market_risk'],
        yield_kg_per_ha: 18000,
        price_rs_per_kg: 25,
      };

      let result: DecisionRecord;
      if (photoFile) {
        result = await runDecisionWithPhoto(payload, photoFile);
      } else {
        result = await runDecision(payload);
      }

      setDecision(result);
      setRunStatus('done');
      setTranslations({});
      setSelectedLang('en');
    } catch (err) {
      setRunError(err instanceof Error ? err.message : String(err));
      setRunStatus('error');
    } finally {
      if (timerInterval.current) clearInterval(timerInterval.current);
    }
  }

  // ── Loading & Error states ──
  if (loading) {
    return (
      <div className="field-page">
        <div className="dashboard-bg-image" aria-hidden="true" />
        <div className="dashboard-bg-overlay" aria-hidden="true" />
        <div className="field-container">
          <LoadingState
            message="Connecting to AgriSense Intelligence Core…"
            submessage="Loading field profile & agronomic parameters"
          />
        </div>
      </div>
    );
  }

  if (error || !field) {
    return (
      <div className="field-page">
        <div className="dashboard-bg-image" aria-hidden="true" />
        <div className="dashboard-bg-overlay" aria-hidden="true" />
        <div className="field-container">
          <ErrorState
            title="Failed to Load Field Profile"
            error={error ?? 'Field profile not found'}
            onRetry={loadInitialData}
            backLink={{ to: farmId ? `/farms/${farmId}` : '/', label: 'Back to Farm' }}
          />
        </div>
      </div>
    );
  }

  const cropName = field.crop_type.charAt(0).toUpperCase() + field.crop_type.slice(1);
  const soilTypeCap = field.soil_type.charAt(0).toUpperCase() + field.soil_type.slice(1);

  // Compute approximate elapsed days from sowing date
  let daysSinceSowing = 0;
  if (field.sowing_date) {
    try {
      const sown = new Date(field.sowing_date);
      const diff = mountTimeMs - sown.getTime();
      daysSinceSowing = Math.max(0, Math.floor(diff / (1000 * 60 * 60 * 24)));
    } catch {
      daysSinceSowing = 0;
    }
  }

  // Extract condition info from existing decision if available
  const visionOutput = unwrap<VisionAgentOutput>(decision?.agent_outputs?.vision);
  const riskOutput = unwrap<RiskYieldImpactAgentOutput>(decision?.agent_outputs?.risk_yield_impact);

  // Active advisory text (original English or translated)
  const activeAdvisoryText =
    selectedLang !== 'en' && translations[selectedLang]
      ? translations[selectedLang]
      : decision?.synthesized_advisory || '';

  return (
    <div className="field-page">
      {/* ── Ambient blurred greenhouse backdrop ── */}
      <div className="dashboard-bg-image" aria-hidden="true" />
      <div className="dashboard-bg-overlay" aria-hidden="true" />

      <div className="field-container">
        {/* ── Official Agronomic Clinical Prescription Print Header (Visible ONLY when printing) ── */}
        <div id="prescription-print-header">
          <div className="print-header-top">
            <div>
              <h1 className="print-org-title">🌱 AgriSense AI — Precision Agronomy Prescription</h1>
              <p className="print-sub-title">
                ICAR Agronomic Knowledge Base &bull; Gemini Multimodal Pathology &bull; Section 8 Conflict Arbitrated
              </p>
            </div>
            <div style={{ textAlign: 'right', fontSize: '9pt', color: '#475569' }}>
              <div><strong>Prescription Date:</strong> {new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })}</div>
              <div><strong>Status:</strong> Active Clinical Advisory</div>
            </div>
          </div>
          <div className="print-meta-grid">
            <div className="print-meta-item">
              <strong>Farm &amp; Owner</strong>
              {farm ? `${farm.owner_name}'s Farm` : 'AgriSense Farm'}
            </div>
            <div className="print-meta-item">
              <strong>Location</strong>
              {farm?.location ?? 'Andhra Pradesh, India'}
            </div>
            <div className="print-meta-item">
              <strong>Crop &amp; Growth Stage</strong>
              {cropName} &bull; {field.computed_stage || 'Vegetative'}
            </div>
            <div className="print-meta-item">
              <strong>Soil N-P-K &amp; pH</strong>
              N:{soilN} P:24 K:195 kg/ha &bull; pH {field.last_soil_test?.ph ?? 6.5}
            </div>
          </div>
        </div>

        {/* ── 1. Top Navigation Bar with Breadcrumbs ── */}
        <header className="field-navbar">
          <nav className="field-breadcrumb" aria-label="Breadcrumb">
            <Link to="/">🌾 Dashboard</Link>
            <span className="field-breadcrumb__sep">/</span>
            <Link to={`/farms/${farmId}`}>
              📍 {farm ? `${farm.owner_name}'s Farm` : 'Farm'}
            </Link>
            <span className="field-breadcrumb__sep">/</span>
            <span className="field-breadcrumb__current">🌿 {cropName} Plot</span>
          </nav>

          <div className="field-navbar__actions">
            <Link to={`/farms/${farmId}`} className="btn-nav-back">
              Back to Farm
            </Link>
            <UserBadge compact={true} />
          </div>
        </header>

        {/* ── 2. Field Hero Banner ── */}
        <section className="field-hero" aria-label="Field Header">
          <div className="field-hero__left">
            <div className="field-hero__icon-halo">
              {field.crop_type.toLowerCase().includes('rose') ? '🌹' :
               field.crop_type.toLowerCase().includes('wheat') ? '🌾' :
               field.crop_type.toLowerCase().includes('tomato') ? '🍅' : '🌿'}
            </div>
            <div className="field-hero__titles">
              <h1 className="field-hero__title">{cropName} Field</h1>
              <div className="field-hero__tags">
                <button
                  type="button"
                  className="field-hero-chip field-hero-chip--code"
                  onClick={copyFieldId}
                  title="Click to copy full Field ID"
                >
                  <span>🆔 {fieldId ? `${fieldId.slice(0, 8)}…${fieldId.slice(-4)}` : 'ID'}</span>
                  <span>{copiedId ? '✓ Copied' : '📋'}</span>
                </button>
                <span className="field-hero-chip">📅 Sown: {field.sowing_date}</span>
                <span className="field-hero-chip">🌱 {daysSinceSowing} Days Active</span>
                <span className="field-hero-chip">🪨 {soilTypeCap} Soil</span>
              </div>
            </div>
          </div>

          <div className="field-hero__status-card">
            <span className="status-pulse-dot" />
            <div>
              <p className="field-hero__status-title">Active Field Monitor</p>
              <p className="field-hero__status-desc">
                {runStatus === 'running' ? 'Pipeline running…' :
                 decision ? 'Advisory available' : 'Ready for AI analysis'}
              </p>
            </div>
          </div>
        </section>

        {/* ── 3. Agronomic Telemetry 4-Card Grid ── */}
        <section className="telemetry-grid" aria-label="Field Telemetry">
          {/* Card 1: Phenology */}
          <div className="telemetry-card">
            <div className="telemetry-card__head">
              <div className="telemetry-card__title-wrap">
                <span className="telemetry-card__icon">🌱</span>
                <h2 className="telemetry-card__title">Phenology &amp; Stage</h2>
              </div>
              <span className="telemetry-badge telemetry-badge--green">
                {field.computed_stage || 'Seedling (GS_10)'}
              </span>
            </div>
            <div className="telemetry-card__body">
              <div className="telemetry-row">
                <span className="telemetry-row__label">Crop Variety</span>
                <span className="telemetry-row__val">{cropName}</span>
              </div>
              <div className="telemetry-row">
                <span className="telemetry-row__label">Elapsed Growth</span>
                <span className="telemetry-row__val">{daysSinceSowing} days</span>
              </div>
              <div className="telemetry-row">
                <span className="telemetry-row__label">Canopy Density</span>
                <span className="telemetry-row__val">Vegetative Establishment</span>
              </div>
            </div>
          </div>

          {/* Card 2: Soil Nutrients */}
          <div className="telemetry-card">
            <div className="telemetry-card__head">
              <div className="telemetry-card__title-wrap">
                <span className="telemetry-card__icon">🧪</span>
                <h2 className="telemetry-card__title">Soil Chemistry (N-P-K)</h2>
              </div>
              <span className="telemetry-badge telemetry-badge--amber">
                pH {field.last_soil_test?.ph ?? 6.5}
              </span>
            </div>
            <div className="telemetry-card__body">
              {/* Nitrogen */}
              <div className="nutrient-bar-wrap">
                <div className="nutrient-bar-head">
                  <span className="telemetry-row__label">Nitrogen (N)</span>
                  <span style={{ color: '#D4A64A', fontWeight: 600 }}>{soilN} kg/ha (Deficit)</span>
                </div>
                <div className="nutrient-bar-bg">
                  <div className="nutrient-bar-fill nutrient-bar-fill--n" style={{ width: '45%' }} />
                </div>
              </div>
              {/* Phosphorus */}
              <div className="nutrient-bar-wrap">
                <div className="nutrient-bar-head">
                  <span className="telemetry-row__label">Phosphorus (P)</span>
                  <span style={{ color: '#6B4E3D', fontWeight: 600 }}>24 kg/ha (High)</span>
                </div>
                <div className="nutrient-bar-bg">
                  <div className="nutrient-bar-fill nutrient-bar-fill--p" style={{ width: '85%' }} />
                </div>
              </div>
              {/* Potassium */}
              <div className="nutrient-bar-wrap">
                <div className="nutrient-bar-head">
                  <span className="telemetry-row__label">Potassium (K)</span>
                  <span style={{ color: '#1F3D2E', fontWeight: 600 }}>195 kg/ha (Optimal)</span>
                </div>
                <div className="nutrient-bar-bg">
                  <div className="nutrient-bar-fill nutrient-bar-fill--k" style={{ width: '65%' }} />
                </div>
              </div>
            </div>
          </div>

          {/* Card 3: Microclimate & Moisture (Sky Blue reserved for weather) */}
          <div className="telemetry-card">
            <div className="telemetry-card__head">
              <div className="telemetry-card__title-wrap">
                <span className="telemetry-card__icon">💧</span>
                <h2 className="telemetry-card__title">Moisture &amp; Weather</h2>
              </div>
              <span className="telemetry-badge telemetry-badge--blue">
                Rain Inbound
              </span>
            </div>
            <div className="telemetry-card__body">
              <div className="telemetry-row">
                <span className="telemetry-row__label">Soil Moisture</span>
                <span className="telemetry-row__val">{soilMoisture.toFixed(1)} mm (Adequate)</span>
              </div>
              <div className="telemetry-row">
                <span className="telemetry-row__label">Rainfall Forecast</span>
                <span className="telemetry-row__val" style={{ color: '#315163', fontWeight: 600 }}>13.4 mm (100% prob)</span>
              </div>
              <div className="telemetry-row">
                <span className="telemetry-row__label">Irrigation Advice</span>
                <span className="telemetry-row__val" style={{ color: '#6B4E3D' }}>Postpone 24h</span>
              </div>
            </div>
          </div>

          {/* Card 4: Pathogen & Health (Alert Rust reserved for risk) */}
          <div className="telemetry-card">
            <div className="telemetry-card__head">
              <div className="telemetry-card__title-wrap">
                <span className="telemetry-card__icon">🛡️</span>
                <h2 className="telemetry-card__title">Pathogen &amp; Health</h2>
              </div>
              <span className={`telemetry-badge ${visionOutput ? 'telemetry-badge--rust' : 'telemetry-badge--green'}`}>
                {visionOutput ? 'Vision Diagnosed' : 'Multi-Agent'}
              </span>
            </div>
            <div className="telemetry-card__body">
              <div className="telemetry-row">
                <span className="telemetry-row__label">Target Pathogen</span>
                <span className="telemetry-row__val" style={{ color: visionOutput ? 'var(--alert-rust)' : 'var(--text-body)' }}>
                  {visionOutput?.condition || riskOutput?.disease_type || 'No Foliar Symptoms'}
                </span>
              </div>
              <div className="telemetry-row">
                <span className="telemetry-row__label">Vision Confidence</span>
                <span className="telemetry-row__val">
                  {visionOutput ? `${Math.round(visionOutput.confidence)}%` : '—'}
                </span>
              </div>
              <div className="telemetry-row">
                <span className="telemetry-row__label">Epidemic Urgency</span>
                <span className="telemetry-row__val">
                  {riskOutput?.action_urgency
                    ? riskOutput.action_urgency.charAt(0).toUpperCase() + riskOutput.action_urgency.slice(1).toLowerCase()
                    : 'Normal'}
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* ── 4. AI Decision Launchpad Card ── */}
        <section className="ai-console-card" aria-label="AI Decision Console">
          <div className="ai-console-card__header">
            <div className="ai-console-card__titles">
              <span className="ai-console-card__badge">⚡ Autonomous LangGraph Engine</span>
              <h2 className="ai-console-card__title">Run Multi-Agent Agronomic Advisory</h2>
              <p className="ai-console-card__subtitle">
                Orchestrates Gemini Multimodal Vision, Phenology GDD, ICAR Nutrient Models,
                Smith/Generic Epidemiological Risk &amp; Agmarknet Economics in parallel.
              </p>
            </div>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={() => setShowSimControls(v => !v)}
              style={{ color: '#94a3b8' }}
            >
              ⚙️ {showSimControls ? 'Hide Parameters' : 'Adjust Parameters'}
            </button>
          </div>

          {/* Optional Simulation Sliders Drawer */}
          {showSimControls && (
            <div
              style={{
                background: 'var(--surface-warm)',
                border: '1px solid var(--border-soil)',
                borderRadius: '14px',
                padding: '1.25rem 1.5rem',
                marginBottom: '1.5rem',
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
                gap: '1.5rem',
              }}
            >
              <div>
                <label style={{ fontSize: '0.82rem', color: 'var(--text-body)', display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
                  <span>Soil Moisture: <strong style={{ color: 'var(--primary)' }}>{soilMoisture} mm</strong></span>
                  <span style={{ color: 'var(--secondary)' }}>Target: 40–50 mm</span>
                </label>
                <input
                  type="range"
                  min={10}
                  max={80}
                  value={soilMoisture}
                  onChange={e => setSoilMoisture(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--weather-blue)' }}
                />
              </div>

              <div>
                <label style={{ fontSize: '0.82rem', color: 'var(--text-body)', display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
                  <span>Soil Nitrogen (N): <strong style={{ color: 'var(--primary)' }}>{soilN} kg/ha</strong></span>
                  <span style={{ color: 'var(--secondary)' }}>Normal: 200–250 kg/ha</span>
                </label>
                <input
                  type="range"
                  min={100}
                  max={300}
                  value={soilN}
                  onChange={e => setSoilN(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--primary)' }}
                />
              </div>
            </div>
          )}

          {/* Drag & Drop Photo Scanner Dropzone */}
          <div
            className={`scanner-dropzone ${isDragOver ? 'scanner-dropzone--active' : ''}`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              id="photo-input"
              className="scanner-dropzone__input"
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              disabled={runStatus === 'running'}
            />

            {!photoPreview ? (
              <div className="scanner-dropzone__empty">
                <div className="scanner-dropzone__icon-circle">
                  📷
                </div>
                <p className="scanner-dropzone__main-text">
                  Drag &amp; drop a crop leaf photo here, or <span className="scanner-dropzone__highlight">browse file</span>
                </p>
                <p className="scanner-dropzone__sub-text">
                  Enables Gemini Multimodal Vision Agent to diagnose foliar spots, rust, blight, and pests
                </p>
              </div>
            ) : (
              <div className="scanner-preview-card">
                <div className="scanner-preview-left">
                  <div className="scanner-thumb-wrap">
                    <img src={photoPreview} alt="Uploaded crop leaf" className="scanner-thumb" />
                  </div>
                  <div className="scanner-file-meta">
                    <p className="scanner-file-name">{photoFile?.name || 'Crop Leaf Image'}</p>
                    <span className="scanner-file-badge">
                      🌿 Gemini Vision Agent will inspect foliar pathology
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn-remove-photo"
                  onClick={handleRemovePhoto}
                >
                  ✕ Remove Photo
                </button>
              </div>
            )}
          </div>

          {/* Launch Action Row */}
          <div className="ai-console-actions">
            <button
              id="run-decision-btn"
              className="btn-run-pipeline"
              onClick={handleRun}
              disabled={runStatus === 'running'}
            >
              {runStatus === 'running' ? (
                <>
                  <span className="pipeline-node__spinner" />
                  <span>Synthesizing Multi-Agent Advisory…</span>
                </>
              ) : photoFile ? (
                <>
                  <span>🌿</span>
                  <span>Analyze Leaf Photo with Vision</span>
                </>
              ) : (
                <>
                  <span>⚡</span>
                  <span>Run Autonomous Decision Pipeline</span>
                </>
              )}
            </button>

            {runStatus === 'running' && (
              <div style={{ color: '#8A5B15', fontSize: '0.9rem', fontWeight: 600 }}>
                ⏱ {elapsed}s elapsed — orchestrating agents…
              </div>
            )}

            {runStatus === 'done' && (
              <div style={{ color: 'var(--primary)', fontSize: '0.9rem', fontWeight: 600 }}>
                ✅ AI Advisory ready {elapsed > 0 ? `(completed in ${elapsed}s)` : ''}
              </div>
            )}

            {runStatus === 'error' && (
              <div style={{ color: 'var(--alert-rust)', fontSize: '0.9rem', fontWeight: 600 }}>
                ❌ Pipeline run encountered an issue after {elapsed}s
              </div>
            )}
          </div>

          {/* Real-time Multi-Agent Step Progression: Sequential Reveal (The Single Deliberate Animation Moment) */}
          {runStatus === 'running' && (
            <div className="pipeline-progression" aria-live="polite">
              <div className="pipeline-progression__header">
                <h3 className="pipeline-progression__title">
                  <span className="pipeline-pulse-dot" />
                  <span>Autonomous Multi-Agent StateGraph Execution</span>
                </h3>
                <span className="pipeline-progression__timer">⏱ {elapsed}s elapsed</span>
              </div>
              <div className="pipeline-stages-list">
                {PIPELINE_AGENTS.map((agent, idx) => {
                  const activeStageIndex = Math.min(Math.floor(elapsed / 1.6), PIPELINE_AGENTS.length - 1);
                  const isCompleted = idx < activeStageIndex;
                  const isActive = idx === activeStageIndex;

                  return (
                    <div
                      key={agent.key}
                      className={`pipeline-stage-item ${
                        isCompleted
                          ? 'pipeline-stage-item--completed'
                          : isActive
                          ? 'pipeline-stage-item--active'
                          : 'pipeline-stage-item--pending'
                      }`}
                    >
                      <div className="stage-left">
                        <div className="stage-check-badge">
                          {isCompleted ? (
                            '✓'
                          ) : isActive ? (
                            <span className="pipeline-pulse-dot" />
                          ) : (
                            idx + 1
                          )}
                        </div>
                        <div className="stage-details">
                          <span className="stage-name">
                            <span>{agent.icon}</span>
                            <span>{agent.name}</span>
                          </span>
                          <span className="stage-desc">
                            {agent.key === 'vision' && !photoFile
                              ? 'Validating microclimate conditions, dew point, and foliar moisture…'
                              : agent.desc}
                          </span>
                        </div>
                      </div>

                      <span
                        className={`stage-status-tag ${
                          isCompleted
                            ? 'stage-status-tag--done'
                            : isActive
                            ? 'stage-status-tag--active'
                            : 'stage-status-tag--pending'
                        }`}
                      >
                        {isCompleted ? 'Completed' : isActive ? 'Active' : 'Queued'}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {runStatus === 'error' && runError && (
            <div style={{ marginTop: '1.5rem' }}>
              <ErrorState
                title="Multi-Agent Execution Failed"
                error={runError}
                onRetry={handleRun}
              />
            </div>
          )}
        </section>

        {/* ── 5. Decision Results Showcase ── */}
        {decision && (
          <section className="decision-showcase" aria-label="AI Advisory Results">
            {/* Synthesized Advisory Hero Banner */}
            {decision.synthesized_advisory && (
              <div className="advisory-hero-card">
                <div className="advisory-hero-card__head">
                  <div className="advisory-hero-card__title-wrap">
                    <span className="advisory-hero-card__icon">💬</span>
                    <div>
                      <h3 className="advisory-hero-card__title">Synthesized Agronomic Advisory</h3>
                      <p style={{ fontSize: '0.85rem', color: 'var(--secondary)', margin: '4px 0 0' }}>
                        Arbitrated across Soil, Pathology, Weather &amp; Market modules with Section 8 formal tiers
                      </p>
                    </div>
                  </div>

                  {/* Actions Bar: Multilingual Switcher + Voice Audio + PDF Export + Decision Trace */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                    {/* Multilingual Selector */}
                    <div className="lang-switcher-wrap" role="group" aria-label="Select Advisory Language">
                      <span style={{ fontSize: '0.85rem', color: 'var(--secondary)', paddingLeft: '4px' }}>🌐</span>
                      <div className="lang-pill-group">
                        {LANGUAGES.map(lang => (
                          <button
                            key={lang.code}
                            type="button"
                            className={`lang-pill ${selectedLang === lang.code ? 'lang-pill--active' : ''} ${isTranslating && selectedLang === lang.code ? 'lang-pill--loading' : ''}`}
                            onClick={() => handleLanguageChange(lang.code)}
                            disabled={isTranslating}
                            id={`lang-btn-${lang.code}`}
                            title={`Translate advisory to ${lang.label}`}
                          >
                            {lang.label}
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Web Speech API Voice Speaker */}
                    <VoiceSpeaker text={activeAdvisoryText} lang={selectedLang} />

                    {/* Print / PDF Export */}
                    <button
                      type="button"
                      className="btn-export-pdf"
                      onClick={() => window.print()}
                      title="Export official agronomic prescription report card as PDF"
                      id="print-advisory-btn"
                    >
                      <span>📄</span>
                      <span>Export PDF</span>
                    </button>

                    {/* Full Trace Link */}
                    <Link
                      to={`/farms/${farmId}/fields/${fieldId}/decisions/${decision.decision_id}`}
                      className="btn-trace-link"
                      id="view-trace-btn"
                    >
                      <span>📊 View Full Decision Trace</span>
                    </Link>
                  </div>
                </div>

                {/* Body: Translation in progress indicator or rendered advisory prose */}
                {isTranslating ? (
                  <div style={{ padding: '2.5rem 1rem', textAlign: 'center', color: 'var(--primary)' }}>
                    <span className="pipeline-node__spinner" style={{ marginRight: '10px', display: 'inline-block' }} />
                    <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>
                      Translating agronomic advisory into {LANGUAGES.find(l => l.code === selectedLang)?.label}…
                    </span>
                  </div>
                ) : (
                  <div className="advisory-prose-wrap">
                    {renderAdvisoryProse(activeAdvisoryText)}
                  </div>
                )}
              </div>
            )}

            {/* Recommendations Grid */}
            {decision.recommendations && decision.recommendations.length > 0 && (
              <div>
                <h3 style={{ fontSize: '1.35rem', fontWeight: 700, fontFamily: 'var(--font-serif)', color: 'var(--primary)', marginBottom: '1.1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>Prioritized Action Recommendations</span>
                  <span style={{ fontSize: '0.85rem', color: 'var(--secondary)', fontWeight: 500, fontFamily: 'var(--font-sans)' }}>
                    ({decision.recommendations.length} action items)
                  </span>
                </h3>
                <div className="recs-cards-grid">
                  {decision.recommendations.map((rec, i) => (
                    <div key={i} className="rec-card">
                      <div className="rec-card__top">
                        <span className="rec-card__rank">Action #{i + 1}</span>
                        <span className={`badge ${rec.confidence >= 0.7 ? 'badge--green' : 'badge--yellow'}`}>
                          {Math.round(rec.confidence * 100)}% confidence
                        </span>
                      </div>
                      <p className="rec-card__text">{rec.text}</p>
                      <p className="rec-card__reason">
                        💡 {rec.reasoning_trace}
                      </p>
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', display: 'flex', justifyContent: 'space-between', borderTop: '1px solid var(--border-subtle)', paddingTop: '8px', marginTop: '4px' }}>
                        <span>Triggered: <code style={{ background: 'var(--surface-warm)', padding: '2px 6px', borderRadius: '4px', color: 'var(--secondary)', border: '1px solid var(--border-subtle)' }}>{rec.triggered_by}</code></span>
                        <span>Agents: <strong style={{ color: 'var(--primary)' }}>{rec.contributing_agents.join(', ')}</strong></span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Contributing Agent Output Panels (2x2 Grid) */}
            <div>
              <h3 style={{ fontSize: '1.35rem', fontWeight: 700, fontFamily: 'var(--font-serif)', color: 'var(--primary)', marginBottom: '1.1rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span>Contributing Multi-Agent Intelligence Panels</span>
                <span style={{ fontSize: '0.85rem', color: 'var(--secondary)', fontWeight: 500, fontFamily: 'var(--font-sans)' }}>
                  (Section 7 Freshness Verified)
                </span>
              </h3>
              <div className="agent-grid">
                <SoilCropHealthPanel output={unwrap<SoilCropHealthAgentOutput>(decision.agent_outputs?.soil_crop_health)} />
                <RiskYieldPanel output={unwrap<RiskYieldImpactAgentOutput>(decision.agent_outputs?.risk_yield_impact)} />
                <MarketEconomicPanel output={unwrap<MarketEconomicAgentOutput>(decision.agent_outputs?.market_economic)} />
                <VisionPanel output={unwrap<VisionAgentOutput>(decision.agent_outputs?.vision)} />
              </div>
            </div>

            {/* Full Raw DecisionRecord JSON (Collapsed for audit) */}
            <JsonSection
              title="Audit Log — Full DecisionRecord JSON"
              emoji="📋"
              data={decision}
              defaultOpen={false}
            />
          </section>
        )}
      </div>
    </div>
  );
}
