import React, { useState, useEffect, useCallback } from 'react';
import {
  ShieldCheck,
  Leaf,
  Camera,
  CheckCircle,
  XCircle,
  Clock,
  RefreshCw,
  LogOut,
  Cpu,
  Activity,
  Sliders,
  AlertTriangle,
  Layers,
  Eye,
  Radio,
  Droplets,
  Compass,
  RotateCw,
  Gauge,
  BarChart3,
  Settings,
  Presentation,
} from 'lucide-react';
import AuthenticatedImage from './AuthenticatedImage';
import {
  PRESENTATION_CAPTURES,
  PRESENTATION_HEALTH,
  PRESENTATION_SENSORS,
  PRESENTATION_SENSOR_STATUS,
  PRESENTATION_STATS,
} from './presentationData';

export default function App() {
  const [currentPath, setCurrentPath] = useState(window.location.pathname);

  useEffect(() => {
    const handlePopState = () => setCurrentPath(window.location.pathname);
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const navigate = (path) => {
    window.history.pushState({}, '', path);
    setCurrentPath(path);
  };

  if (currentPath.startsWith('/admin')) {
    return (
      <div className="app-layout">
        <AdminDashboard navigate={navigate} />
      </div>
    );
  }

  if (currentPath.startsWith('/presentation')) {
    return (
      <div className="app-layout">
        <PresentationDashboard navigate={navigate} />
      </div>
    );
  }

  return (
    <div className="app-layout">
      <PublicDashboard navigate={navigate} />
    </div>
  );
}

/* =====================================================================
   SHARED UI COMPONENTS
===================================================================== */

function WasteBadge({ value }) {
  const val = (value || 'empty').toLowerCase();
  const classMap = {
    dry: 'badge-dry',
    wet: 'badge-wet',
    metal: 'badge-metal',
    empty: 'badge-empty',
    conflict: 'badge-conflict',
    unavailable: 'badge-conflict',
    error: 'badge-conflict',
  };
  return <span className={`badge ${classMap[val] || 'badge-empty'}`}>{val.toUpperCase()}</span>;
}

function SegregationBadge({ status }) {
  const s = (status || 'not_started').toLowerCase();
  if (s === 'completed') {
    return (
      <span className="status-pill online">
        <span className="status-dot" />
        COMPLETED
      </span>
    );
  }
  if (s === 'pending') {
    return (
      <span className="status-pill pending">
        <span className="status-dot" />
        PENDING SORT
      </span>
    );
  }
  if (s === 'skipped') {
    return <span className="status-pill neutral">SKIPPED</span>;
  }
  return <span className="status-pill neutral">NOT STARTED</span>;
}

function ServoDial({ angle }) {
  const isAvail = angle !== null && typeof angle === 'number';
  const safeAngle = isAvail ? Math.max(0, Math.min(180, angle)) : 90;
  const needleRotation = safeAngle - 90;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
      <svg width="116" height="66" viewBox="0 0 120 70">
        <path
          d="M 15 60 A 45 45 0 0 1 105 60"
          fill="none"
          stroke="#e2e8f0"
          strokeWidth="8"
          strokeLinecap="round"
        />
        {isAvail && (
          <path
            d="M 15 60 A 45 45 0 0 1 105 60"
            fill="none"
            stroke="#14532d"
            strokeWidth="8"
            strokeDasharray="141.37"
            strokeDashoffset={141.37 - (safeAngle / 180) * 141.37}
            strokeLinecap="round"
          />
        )}
        {isAvail ? (
          <g transform={`translate(60, 60) rotate(${needleRotation})`}>
            <line x1="0" y1="0" x2="0" y2="-38" stroke="#0f172a" strokeWidth="3" strokeLinecap="round" />
            <circle cx="0" cy="0" r="4" fill="#14532d" />
          </g>
        ) : (
          <text x="60" y="54" textAnchor="middle" fill="#64748b" fontSize="10" fontFamily="var(--font-mono)">
            OFFLINE
          </text>
        )}
      </svg>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          width: '96px',
          fontSize: '0.65rem',
          color: 'var(--text-muted)',
          fontFamily: 'var(--font-mono)',
        }}
      >
        <span>0°</span>
        <span>90°</span>
        <span>180°</span>
      </div>
    </div>
  );
}

function WasteDoughnutChart({ distribution, total }) {
  const dry = distribution?.dry || 0;
  const wet = distribution?.wet || 0;
  const metal = distribution?.metal || 0;
  const sum = dry + wet + metal;

  const radius = 52;
  const circumference = 2 * Math.PI * radius;

  const segments = [
    { label: 'Dry', count: dry, color: '#d97706' },
    { label: 'Wet', count: wet, color: '#16a34a' },
    { label: 'Metal', count: metal, color: '#475569' },
  ];

  let cumulativeOffset = 0;

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem', flexWrap: 'wrap' }}>
      <div style={{ position: 'relative', width: 136, height: 136, flexShrink: 0 }}>
        <svg width="136" height="136" viewBox="0 0 136 136">
          <circle cx="68" cy="68" r={radius} fill="none" stroke="#f1f5f9" strokeWidth="18" />
          {sum > 0 &&
            segments.map((seg) => {
              if (seg.count === 0) return null;
              const segLen = (seg.count / sum) * circumference;
              const strokeDasharray = `${segLen} ${circumference - segLen}`;
              const strokeDashoffset = -cumulativeOffset;
              cumulativeOffset += segLen;
              return (
                <circle
                  key={seg.label}
                  cx="68"
                  cy="68"
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth="18"
                  strokeDasharray={strokeDasharray}
                  strokeDashoffset={strokeDashoffset}
                  transform="rotate(-90 68 68)"
                />
              );
            })}
        </svg>
        <div
          style={{
            position: 'absolute',
            inset: 0,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <span style={{ fontSize: '1.35rem', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>{total}</span>
          <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Items</span>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem', flex: 1, minWidth: '150px' }}>
        {segments.map((seg) => {
          const pct = sum > 0 ? Math.round((seg.count / sum) * 100) : 0;
          return (
            <div key={seg.label} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.85rem' }}>
                <span
                  style={{
                    width: 10,
                    height: 10,
                    borderRadius: '3px',
                    backgroundColor: seg.color,
                    display: 'inline-block',
                  }}
                />
                <span style={{ fontWeight: 600 }}>{seg.label}</span>
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                {seg.count} ({pct}%)
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function RecentActivityChart({ captures }) {
  const recent = (captures || []).slice(0, 8).reverse();
  if (recent.length === 0) {
    return (
      <div style={{ padding: '1.5rem 0', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.85rem' }}>
        No approved activity recorded yet.
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: '0.65rem', height: 110, paddingTop: '0.75rem' }}>
      {recent.map((cap) => {
        const dets = cap.detections || [];
        const dry = dets.filter((d) => (d.final_class || d.ai_class) === 'dry').length;
        const wet = dets.filter((d) => (d.final_class || d.ai_class) === 'wet').length;
        const metal = dets.filter((d) => (d.final_class || d.ai_class) === 'metal').length;
        const total = Math.max(1, dets.length);
        const barHeight = Math.min(80, Math.max(14, total * 24));
        const timeStr = new Date(cap.captured_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        return (
          <div
            key={cap.id}
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '0.35rem',
            }}
            title={`${timeStr}: Dry ${dry}, Wet ${wet}, Metal ${metal}`}
          >
            <div
              style={{
                width: '100%',
                maxWidth: '28px',
                height: `${barHeight}px`,
                backgroundColor: dets.length === 0 ? '#e2e8f0' : undefined,
                borderRadius: '4px 4px 2px 2px',
                overflow: 'hidden',
                display: 'flex',
                flexDirection: 'column-reverse',
              }}
            >
              {dry > 0 && <div style={{ flex: dry, backgroundColor: '#d97706' }} />}
              {wet > 0 && <div style={{ flex: wet, backgroundColor: '#16a34a' }} />}
              {metal > 0 && <div style={{ flex: metal, backgroundColor: '#475569' }} />}
            </div>
            <span style={{ fontSize: '0.65rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              {timeStr}
            </span>
          </div>
        );
      })}
    </div>
  );
}

function normalizePublicCompartment(rawValue, detections, side) {
  const val = (rawValue || '').toLowerCase();
  if (val === 'dry' || val === 'wet' || val === 'metal' || val === 'empty') {
    return val;
  }
  const sideDets = (detections || []).filter((d) => d.compartment === side);
  if (sideDets.length > 0) {
    const cls = (sideDets[0].final_class || sideDets[0].ai_class || '').toLowerCase();
    if (cls === 'dry' || cls === 'wet' || cls === 'metal') return cls;
  }
  return 'empty';
}

function DualCompartmentViewer({ capture, midpointX = 0.5, showOverlay = true, onOpenModal }) {
  if (!capture) {
    return (
      <div className="card">
        <div className="card-header">
          <span className="section-title">
            <Camera size={18} color="var(--primary)" />
            Latest Waste Detection
          </span>
        </div>
        <div className="card-body" style={{ textAlign: 'center', padding: '2.5rem 1.25rem', color: 'var(--text-muted)' }}>
          <Camera size={36} style={{ opacity: 0.35, marginBottom: '0.5rem' }} />
          <p style={{ fontWeight: 600, color: 'var(--text-secondary)' }}>Ready to detect waste.</p>
        </div>
      </div>
    );
  }

  const leftPct = Math.round(midpointX * 100);
  const detections = capture.detections || [];
  const leftClass = normalizePublicCompartment(capture.left_result, detections, 'left');
  const rightClass = normalizePublicCompartment(capture.right_result, detections, 'right');

  const formatClassTitle = (cls) => {
    const c = (cls || '').toLowerCase();
    return c ? c.charAt(0).toUpperCase() + c.slice(1) : 'Unknown';
  };

  return (
    <div className="card">
      <div className="card-header">
        <span className="section-title">
          <Camera size={18} color="var(--primary)" />
          Latest Waste Detection
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            {new Date(capture.captured_at).toLocaleString()}
          </span>
          {onOpenModal && (
            <button className="btn btn-secondary" style={{ padding: '0.25rem 0.55rem', fontSize: '0.75rem' }} onClick={() => onOpenModal(capture.image_url)}>
              <Eye size={13} /> Zoom
            </button>
          )}
        </div>
      </div>

      <div className="card-body">
        <div className="camera-frame-wrapper">
          <img src={capture.image_url} alt="Latest waste detection" />
          {showOverlay && (
            <div className="compartment-divider-line" style={{ left: `${leftPct}%` }} />
          )}
        </div>

        {/* Independent Left & Right Compartment Results */}
        <div className="compartment-pair">
          <div className="compartment-box">
            <div className="compartment-box-label">Left Compartment (Wet / Dry)</div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
              <WasteBadge value={leftClass} />
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                {detections.filter((d) => d.compartment === 'left').length} item(s)
              </span>
            </div>
          </div>

          <div className="compartment-box">
            <div className="compartment-box-label">Right Compartment (Metal)</div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
              <WasteBadge value={rightClass} />
              <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                {detections.filter((d) => d.compartment === 'right').length} item(s)
              </span>
            </div>
          </div>
        </div>

        {/* Clean detection labels (e.g. Dry · 85%, Wet · 92%, Metal · 50%) */}
        <div
          style={{
            marginTop: '0.9rem',
            paddingTop: '0.85rem',
            borderTop: '1px solid var(--border-color)',
            display: 'flex',
            flexWrap: 'wrap',
            gap: '0.4rem',
            alignItems: 'center',
          }}
        >
          <span style={{ fontSize: '0.76rem', color: 'var(--text-muted)', marginRight: '0.25rem' }}>Detections:</span>
          {detections.length === 0 ? (
            <WasteBadge value="empty" />
          ) : (
            detections.map((d) => {
              const cls = (d.final_class || d.ai_class || '').toLowerCase();
              const pct = (d.ai_confidence * 100).toFixed(0);
              return (
                <span
                  key={d.id}
                  className={`badge ${
                    cls === 'metal'
                      ? 'badge-metal'
                      : cls === 'dry'
                      ? 'badge-dry'
                      : 'badge-wet'
                  }`}
                >
                  {formatClassTitle(cls)} · {pct}%
                </span>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}

function SensorActuatorSection({ sensorData, sensorStatus }) {
  const isConnected = Boolean(sensorStatus?.connected && !sensorStatus?.stale);
  const isStale = Boolean(sensorStatus?.connected && sensorStatus?.stale);
  const { sensors = {}, actuators = {} } = sensorData || {};

  const rainRaw10 = sensors.rain_analog_raw;
  const rainScaled12 = sensors.rain_analog;
  const rainPct =
    isConnected && rainRaw10 !== null && rainRaw10 !== undefined
      ? Math.min(100, Math.max(0, (rainRaw10 / 1023) * 100))
      : 0;

  return (
    <section style={{ marginBottom: '1.5rem' }}>
      <div className="section-header">
        <div>
          <h2 className="section-title">
            <Activity size={19} color="var(--primary)" />
            Sensor & Actuator Telemetry (Arduino Uno R3)
          </h2>
          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            Port: {sensorStatus?.port || 'Not configured'} · Baud: {sensorStatus?.baud || 9600} ·{' '}
            Last update: {sensorData?.last_update ? new Date(sensorData.last_update).toLocaleTimeString() : '—'}
          </span>
        </div>

        <span className={`status-pill ${isConnected ? 'online' : isStale ? 'pending' : 'offline'}`}>
          <span className="status-dot" />
          {isConnected ? 'ARDUINO ONLINE' : isStale ? 'TELEMETRY STALE' : 'ARDUINO OFFLINE'}
        </span>
      </div>

      {(!isConnected || isStale) && (
        <div className="callout callout-warning">
          <AlertTriangle size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Arduino Uno Offline or Telemetry Stale:</strong> Live sensor readings are unavailable. Connect the Arduino Uno controller and configure <code>SENSOR_CONTROLLER_PORT</code> in <code>.env</code>.
          </div>
        </div>
      )}

      <div className="sensor-grid">
        {/* 1. Raindrop / Moisture */}
        <div className="sensor-card">
          <div className="sensor-card-header">
            <div className="sensor-title-wrap">
              <Droplets size={17} color="var(--wet-accent)" />
              <span>Raindrop Moisture</span>
            </div>
            <span className="sensor-pin-badge">A0 / D2</span>
          </div>

          <div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem' }}>
              <span className="sensor-value-main">
                {isConnected && rainRaw10 !== null && rainRaw10 !== undefined ? rainRaw10 : '—'}
              </span>
              <span className="sensor-value-sub">/ 1023 (10-bit ADC)</span>
            </div>
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', marginBottom: '0.4rem' }}>
              Scaled 12-bit: {isConnected && rainScaled12 !== null && rainScaled12 !== undefined ? rainScaled12 : '—'} / 4095 · DO:{' '}
              {isConnected && sensors.rain_digital !== null && sensors.rain_digital !== undefined
                ? sensors.rain_digital === 0
                  ? 'LOW'
                  : 'HIGH'
                : '—'}
            </div>
            <div className="analog-gauge-track">
              <div className="analog-gauge-fill" style={{ width: `${rainPct}%` }} />
            </div>
          </div>

          <div className="sensor-note">Raw ADC reading; requires physical calibration before moisture percentage is assigned.</div>
        </div>

        {/* 2. IR Obstacle */}
        <div className="sensor-card">
          <div className="sensor-card-header">
            <div className="sensor-title-wrap">
              <Radio size={17} color="var(--dry-accent)" />
              <span>IR Presence</span>
            </div>
            <span className="sensor-pin-badge">D3</span>
          </div>

          <div>
            <div className="sensor-value-main" style={{ fontSize: '1.25rem', marginBottom: '0.4rem' }}>
              {isConnected && sensors.ir_raw !== null && sensors.ir_raw !== undefined
                ? sensors.ir_raw === 0
                  ? 'LOW (0)'
                  : 'HIGH (1)'
                : '—'}
            </div>
            {isConnected && sensors.ir_detected !== null && sensors.ir_detected !== undefined ? (
              <span className={`status-pill ${sensors.ir_detected ? 'online' : 'neutral'}`}>
                <span className="status-dot" />
                {sensors.ir_detected ? 'OBJECT DETECTED' : 'NO OBSTACLE'}
              </span>
            ) : (
              <span className="status-pill offline">UNAVAILABLE</span>
            )}
          </div>

          <div className="sensor-note">Active-LOW infrared presence sensor for chute intake monitoring.</div>
        </div>

        {/* 3. Inductive Proximity */}
        <div className="sensor-card">
          <div className="sensor-card-header">
            <div className="sensor-title-wrap">
              <Compass size={17} color="var(--metal-accent)" />
              <span>Inductive Metal</span>
            </div>
            <span className="sensor-pin-badge">D4</span>
          </div>

          <div>
            <div className="sensor-value-main" style={{ fontSize: '1.25rem', marginBottom: '0.4rem' }}>
              {isConnected && sensors.inductive_raw !== null && sensors.inductive_raw !== undefined
                ? sensors.inductive_raw === 0
                  ? 'LOW (0)'
                  : 'HIGH (1)'
                : '—'}
            </div>
            {isConnected && sensors.metal_detected !== null && sensors.metal_detected !== undefined ? (
              <span className={`status-pill ${sensors.metal_detected ? 'online' : 'neutral'}`}>
                <span className="status-dot" />
                {sensors.metal_detected ? 'METAL DETECTED' : 'NO METAL'}
              </span>
            ) : (
              <span className="status-pill offline">UNAVAILABLE</span>
            )}
          </div>

          <div className="sensor-note">LJ18A3-8-Z/BX NPN inductive sensor (active-LOW on metal).</div>
        </div>

        {/* 4. Trap Door Servo */}
        <div className="sensor-card">
          <div className="sensor-card-header">
            <div className="sensor-title-wrap">
              <Gauge size={17} color="var(--primary)" />
              <span>Trap Door Servo</span>
            </div>
            <span className="sensor-pin-badge">D11</span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
            <div>
              <div className="sensor-value-main">
                {isConnected && actuators.servo_angle !== null && actuators.servo_angle !== undefined
                  ? `${actuators.servo_angle}°`
                  : '—'}
              </div>
              <div className="sensor-value-sub">commanded state</div>
            </div>
            <ServoDial angle={isConnected ? actuators.servo_angle : null} />
          </div>

          <div className="sensor-note">Single trap-door servo; holding torque preserved unless detach is enabled.</div>
        </div>

        {/* 5. Stepper Motor */}
        <div className="sensor-card">
          <div className="sensor-card-header">
            <div className="sensor-title-wrap">
              <RotateCw size={17} color="var(--primary)" />
              <span>Bin Stepper</span>
            </div>
            <span className="sensor-pin-badge">D5–D8</span>
          </div>

          <div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem' }}>
              <span className="sensor-value-main">
                {isConnected && actuators.stepper_angle_estimated !== null && actuators.stepper_angle_estimated !== undefined
                  ? `${actuators.stepper_angle_estimated > 0 ? '+' : ''}${actuators.stepper_angle_estimated}°`
                  : '—'}
              </span>
              <span className="sensor-value-sub">estimated</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.4rem' }}>
              <span className="badge badge-empty">{isConnected && actuators.stepper_speed_rpm ? `${actuators.stepper_speed_rpm} RPM` : '— RPM'}</span>
              <span className={`status-pill ${isConnected ? (actuators.stepper_busy ? 'pending' : 'online') : 'offline'}`}>
                {isConnected ? (actuators.stepper_busy ? 'MOVING' : 'IDLE') : 'OFFLINE'}
              </span>
            </div>
          </div>

          <div className="sensor-note">Estimated commanded rotation since boot (no encoder feedback).</div>
        </div>
      </div>
    </section>
  );
}

function RecentActivityTable({ captures, onViewImage, subtitle = 'Latest waste detections', publicMode = false }) {
  return (
    <div className="card">
      <div className="card-header">
        <span className="section-title">
          <Layers size={18} color="var(--primary)" />
          Recent Waste Detection Activity
        </span>
        <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
          {subtitle}
        </span>
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Left Compartment</th>
              <th>Right Compartment</th>
              {!publicMode && <th>Review Status</th>}
              {!publicMode && <th>Physical Segregation</th>}
              <th>Image</th>
            </tr>
          </thead>
          <tbody>
            {(!captures || captures.length === 0) ? (
              <tr>
                <td colSpan={publicMode ? 4 : 6} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                  {publicMode ? 'Ready to detect waste.' : 'No activity records yet.'}
                </td>
              </tr>
            ) : (
              captures.map((cap) => {
                const statusVal = (cap.status || 'approved').toLowerCase();
                const statusClass = statusVal === 'approved' ? 'online' : statusVal === 'rejected' ? 'offline' : 'pending';
                const leftVal = publicMode
                  ? normalizePublicCompartment(cap.left_result, cap.detections, 'left')
                  : (cap.left_final_class || cap.left_result || 'empty');
                const rightVal = publicMode
                  ? normalizePublicCompartment(cap.right_result, cap.detections, 'right')
                  : (cap.right_final_class || cap.right_result || 'empty');
                return (
                  <tr key={cap.id}>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}>
                      {new Date(cap.captured_at).toLocaleString()}
                    </td>
                    <td>
                      <WasteBadge value={leftVal} />
                    </td>
                    <td>
                      <WasteBadge value={rightVal} />
                    </td>
                    {!publicMode && (
                      <td>
                        <span className={`status-pill ${statusClass}`}>{statusVal.toUpperCase()}</span>
                      </td>
                    )}
                    {!publicMode && (
                      <td>
                        <SegregationBadge status={cap.segregation_status} />
                      </td>
                    )}
                    <td>
                      <button
                        className="btn btn-secondary"
                        style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                        onClick={() => onViewImage(cap.image_url || cap)}
                      >
                        <Eye size={13} /> View
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* =====================================================================
   PUBLIC DASHBOARD (/)
===================================================================== */

function PublicDashboard({ navigate }) {
  const [stats, setStats] = useState({
    approved_captures: 0,
    pending_captures: 0,
    completed_segregation_events: 0,
    total_waste_items: 0,
    approved_wet_detections: 0,
    approved_dry_detections: 0,
    approved_metal_detections: 0,
    waste_distribution: { dry: 0, wet: 0, metal: 0 },
  });
  const [captures, setCaptures] = useState([]);
  const [health, setHealth] = useState(null);
  const [displayCfg, setDisplayCfg] = useState({ compartment_midpoint_x: 0.5, show_compartment_overlay: true });
  const [sensorData, setSensorData] = useState(null);
  const [sensorStatus, setSensorStatus] = useState(null);
  const [selectedImage, setSelectedImage] = useState(null);

  const fetchPublicData = useCallback(async () => {
    try {
      const [statsRes, capturesRes, healthRes, cfgRes] = await Promise.all([
        fetch('/api/public/stats'),
        fetch('/api/public/captures?limit=12'),
        fetch('/api/health'),
        fetch('/api/public/config'),
      ]);
      if (statsRes.ok) setStats(await statsRes.json());
      if (capturesRes.ok) setCaptures(await capturesRes.json());
      if (healthRes.ok) setHealth(await healthRes.json());
      if (cfgRes.ok) setDisplayCfg(await cfgRes.json());
    } catch (err) {
      console.error('Failed to fetch public dashboard data:', err);
    }
  }, []);

  useEffect(() => {
    fetchPublicData();
    const interval = setInterval(fetchPublicData, 1000);
    return () => clearInterval(interval);
  }, [fetchPublicData]);

  useEffect(() => {
    const fetchSensors = async () => {
      try {
        const [latestRes, statusRes] = await Promise.all([
          fetch('/api/sensors/latest'),
          fetch('/api/sensors/status'),
        ]);
        if (latestRes.ok) setSensorData(await latestRes.json());
        if (statusRes.ok) setSensorStatus(await statusRes.json());
      } catch (err) {
        console.debug('Sensor polling error:', err);
      }
    };
    fetchSensors();
    const sensorTimer = setInterval(fetchSensors, 900);
    return () => clearInterval(sensorTimer);
  }, []);

  const modelAvailable = Boolean(health?.model_status?.available);
  const camConnected = health?.camera_status === 'connected' || health?.camera_status === 'capturing';
  const arduinoConnected = Boolean(sensorStatus?.connected && !sensorStatus?.stale);

  return (
    <>
      <header className="app-header">
        <div className="brand-section">
          <div className="brand-icon">
            <Leaf size={22} />
          </div>
          <div>
            <h1 className="brand-title">WasteSort AI</h1>
            <div className="brand-subtitle">Intelligent Waste Segregation System</div>
          </div>
        </div>

        <div className="nav-actions">
          <span className={`status-pill ${arduinoConnected ? 'online' : 'offline'}`}>
            <span className="status-dot" />
            Arduino: {arduinoConnected ? 'Online' : 'Offline'}
          </span>
          <span className={`status-pill ${camConnected ? 'online' : 'offline'}`}>
            <span className="status-dot" />
            ESP32-CAM: {camConnected ? 'Online' : 'Offline'}
          </span>
          <span className={`status-pill ${modelAvailable ? 'online' : 'pending'}`}>
            <span className="status-dot" />
            3-Class Model: {modelAvailable ? 'Ready' : 'Unavailable'}
          </span>
          <button className="btn btn-secondary" onClick={() => navigate('/presentation')}>
            <Presentation size={14} /> Presentation
          </button>
        </div>
      </header>

      <main className="main-container">
        {!modelAvailable && (
          <div className="callout callout-warning">
            <AlertTriangle size={18} style={{ flexShrink: 0 }} />
            <div>
              <strong>3-Class YOLO Model Unavailable:</strong> Compatible <code>dry / wet / metal</code> weights are not loaded. Real classification and automatic sorting are disabled; legacy 2-class fallback is off.
            </div>
          </div>
        )}

        {/* B. Summary Cards */}
        <div className="metrics-grid">
          <div className="metric-card">
            <div className="metric-header">
              <span>Total Waste Items</span>
              <Layers size={18} color="var(--primary)" />
            </div>
            <div className="metric-value">{stats.total_waste_items}</div>
            <div className="metric-footer">Classified waste items</div>
          </div>

          <div className="metric-card">
            <div className="metric-header">
              <span>Dry Waste</span>
              <span className="badge badge-dry">DRY</span>
            </div>
            <div className="metric-value" style={{ color: 'var(--dry-color)' }}>
              {stats.approved_dry_detections}
            </div>
            <div className="metric-footer">Paper, plastic, cardboard</div>
          </div>

          <div className="metric-card">
            <div className="metric-header">
              <span>Wet Waste</span>
              <span className="badge badge-wet">WET</span>
            </div>
            <div className="metric-value" style={{ color: 'var(--wet-color)' }}>
              {stats.approved_wet_detections}
            </div>
            <div className="metric-footer">Organic &amp; moist waste (Left)</div>
          </div>

          <div className="metric-card">
            <div className="metric-header">
              <span>Metal Waste</span>
              <span className="badge badge-metal">METAL</span>
            </div>
            <div className="metric-value" style={{ color: 'var(--metal-color)' }}>
              {stats.approved_metal_detections}
            </div>
            <div className="metric-footer">Cans, foil &amp; ferrous items (Right)</div>
          </div>
        </div>

        {/* C. Main Camera Section + D. Analytics Section */}
        <div className="dashboard-split">
          <DualCompartmentViewer
            capture={captures[0] || null}
            midpointX={displayCfg.compartment_midpoint_x}
            showOverlay={displayCfg.show_compartment_overlay}
            onOpenModal={setSelectedImage}
          />

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <div className="card">
              <div className="card-header">
                <span className="section-title">
                  <BarChart3 size={18} color="var(--primary)" />
                  Waste Distribution
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>All detected items</span>
              </div>
              <div className="card-body">
                <WasteDoughnutChart distribution={stats.waste_distribution} total={stats.total_waste_items} />
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <span className="section-title">
                  <Activity size={18} color="var(--primary)" />
                  Recent Activity Breakdown
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Latest 8 captures</span>
              </div>
              <div className="card-body">
                <RecentActivityChart captures={captures} />
              </div>
            </div>
          </div>
        </div>

        {/* E. Sensor & Actuator Section */}
        <SensorActuatorSection sensorData={sensorData} sensorStatus={sensorStatus} />

        {/* F. Recent Activity Table */}
        <RecentActivityTable captures={captures} onViewImage={setSelectedImage} publicMode={true} />
      </main>

      {selectedImage && (
        <div className="modal-overlay" onClick={() => setSelectedImage(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="card-header">
              <span style={{ fontWeight: 700 }}>Annotated Inspection Image</span>
              <button className="btn btn-secondary" onClick={() => setSelectedImage(null)}>
                ✕
              </button>
            </div>
            <div style={{ padding: '1rem', background: '#0f172a', textAlign: 'center' }}>
              <img
                src={selectedImage}
                alt="Detailed classification"
                style={{ maxWidth: '100%', maxHeight: '75vh', objectFit: 'contain' }}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}

/* =====================================================================
   PRESENTATION DASHBOARD (/presentation) - Static Isolated Dataset
===================================================================== */

function PresentationDashboard({ navigate }) {
  const [selectedImage, setSelectedImage] = useState(null);
  const stats = PRESENTATION_STATS;
  const captures = PRESENTATION_CAPTURES;
  const health = PRESENTATION_HEALTH;

  return (
    <>
      <header className="app-header">
        <div className="brand-section">
          <div className="brand-icon">
            <Leaf size={22} />
          </div>
          <div>
            <h1 className="brand-title">WasteSort AI</h1>
            <div className="brand-subtitle">Intelligent Waste Segregation System</div>
          </div>
        </div>

        <div className="nav-actions">
          <span className="status-pill neutral">
            <Presentation size={12} />
            Demonstration Mode · Static Dataset
          </span>
          <span className="status-pill online">
            <span className="status-dot" />
            Arduino: Online
          </span>
          <span className="status-pill online">
            <span className="status-dot" />
            ESP32-CAM: Online
          </span>
          <span className="status-pill online">
            <span className="status-dot" />
            3-Class Model: Ready
          </span>
          <button className="btn btn-secondary" onClick={() => navigate('/')}>
            Live Dashboard
          </button>
        </div>
      </header>

      <main className="main-container">
        {/* B. Summary Cards */}
        <div className="metrics-grid">
          <div className="metric-card">
            <div className="metric-header">
              <span>Total Waste Items</span>
              <Layers size={18} color="var(--primary)" />
            </div>
            <div className="metric-value">{stats.total_waste_items}</div>
            <div className="metric-footer">Classified waste items</div>
          </div>

          <div className="metric-card">
            <div className="metric-header">
              <span>Dry Waste</span>
              <span className="badge badge-dry">DRY</span>
            </div>
            <div className="metric-value" style={{ color: 'var(--dry-color)' }}>
              {stats.approved_dry_detections}
            </div>
            <div className="metric-footer">Paper, plastic, cardboard</div>
          </div>

          <div className="metric-card">
            <div className="metric-header">
              <span>Wet Waste</span>
              <span className="badge badge-wet">WET</span>
            </div>
            <div className="metric-value" style={{ color: 'var(--wet-color)' }}>
              {stats.approved_wet_detections}
            </div>
            <div className="metric-footer">Organic &amp; moist waste (Left)</div>
          </div>

          <div className="metric-card">
            <div className="metric-header">
              <span>Metal Waste</span>
              <span className="badge badge-metal">METAL</span>
            </div>
            <div className="metric-value" style={{ color: 'var(--metal-color)' }}>
              {stats.approved_metal_detections}
            </div>
            <div className="metric-footer">Cans, foil &amp; ferrous items (Right)</div>
          </div>
        </div>

        {/* C. Main Camera + D. Analytics */}
        <div className="dashboard-split">
          <DualCompartmentViewer
            capture={captures[0]}
            midpointX={0.5}
            showOverlay={true}
            onOpenModal={setSelectedImage}
          />

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <div className="card">
              <div className="card-header">
                <span className="section-title">
                  <BarChart3 size={18} color="var(--primary)" />
                  Waste Distribution
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  {health.model_status.model_path}
                </span>
              </div>
              <div className="card-body">
                <WasteDoughnutChart distribution={stats.waste_distribution} total={stats.total_waste_items} />
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <span className="section-title">
                  <Activity size={18} color="var(--primary)" />
                  Recent Activity Breakdown
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Representative cycles</span>
              </div>
              <div className="card-body">
                <RecentActivityChart captures={captures} />
              </div>
            </div>
          </div>
        </div>

        {/* E. Sensor & Actuator Section */}
        <SensorActuatorSection sensorData={PRESENTATION_SENSORS} sensorStatus={PRESENTATION_SENSOR_STATUS} />

        {/* F. Recent Activity Table */}
        <RecentActivityTable captures={captures} onViewImage={setSelectedImage} publicMode={true} />
      </main>

      {selectedImage && (
        <div className="modal-overlay" onClick={() => setSelectedImage(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="card-header">
              <span style={{ fontWeight: 700 }}>Demonstration Dual-Compartment Preview</span>
              <button className="btn btn-secondary" onClick={() => setSelectedImage(null)}>
                ✕
              </button>
            </div>
            <div style={{ padding: '1rem', background: '#0f172a', textAlign: 'center' }}>
              <img
                src={selectedImage}
                alt="Presentation visual"
                style={{ maxWidth: '100%', maxHeight: '75vh', objectFit: 'contain' }}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}

/* =====================================================================
   ADMIN DASHBOARD (/admin)
===================================================================== */

function AdminDashboard({ navigate }) {
  const [token, setToken] = useState(() => sessionStorage.getItem('waste_admin_token') || '');
  const [password, setPassword] = useState('');
  const [loginError, setLoginError] = useState('');
  const [isLoggingIn, setIsLoggingIn] = useState(false);

  const [activeTab, setActiveTab] = useState('overview'); // 'overview' | 'review' | 'actuators' | 'calibration' | 'model'
  const [dashboard, setDashboard] = useState(null);
  const [pendingCaptures, setPendingCaptures] = useState([]);
  const [allCaptures, setAllCaptures] = useState([]);
  const [adminSensorData, setAdminSensorData] = useState(null);
  const [adminSensorStatus, setAdminSensorStatus] = useState(null);
  const [runtimeConfig, setRuntimeConfig] = useState({
    moisture_threshold_raw: '',
    compartment_midpoint_x: 0.5,
    compartment_barrier_margin: 0.04,
    show_compartment_overlay: true,
    model_confidence: 0.25,
    uncertain_confidence_threshold: 0.45,
  });

  const [actionMessage, setActionMessage] = useState(null);
  const [reviewNotes, setReviewNotes] = useState({});
  const [previewModes, setPreviewModes] = useState({}); // { [captureId]: 'prediction' | 'raw' }
  const [selectedImage, setSelectedImage] = useState(null);
  const [isCapturing, setIsCapturing] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [autoApprovalInfo, setAutoApprovalInfo] = useState({ enabled: true, delay_seconds: 5 });

  // Actuator & Segregation control states
  const [servoAngle, setServoAngle] = useState(83);
  const [stepperAngle, setStepperAngle] = useState(90);
  const [stepperSpeed, setStepperSpeed] = useState(3);
  const [actuatorLoading, setActuatorLoading] = useState(false);
  const [segregationStatus, setSegregationStatus] = useState(null);

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoginError('');
    setIsLoggingIn(true);
    try {
      const res = await fetch('/api/admin/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Authentication failed');
      sessionStorage.setItem('waste_admin_token', data.access_token);
      setToken(data.access_token);
      setPassword('');
    } catch (err) {
      setLoginError(err.message);
    } finally {
      setIsLoggingIn(false);
    }
  };

  const handleLogout = useCallback(() => {
    sessionStorage.removeItem('waste_admin_token');
    setToken('');
  }, []);

  const fetchAdminData = useCallback(async () => {
    if (!token) return;
    try {
      const headers = { Authorization: `Bearer ${token}` };
      const [dashRes, pendingRes, allRes, cfgRes, segRes, sensorLatestRes, sensorStatusRes] = await Promise.all([
        fetch('/api/admin/dashboard', { headers }),
        fetch('/api/admin/captures?status=pending&limit=50', { headers }),
        fetch('/api/admin/captures?limit=50', { headers }),
        fetch('/api/admin/config', { headers }),
        fetch('/api/admin/segregation/status', { headers }),
        fetch('/api/sensors/latest'),
        fetch('/api/sensors/status'),
      ]);

      if (dashRes.status === 401 || pendingRes.status === 401) {
        handleLogout();
        return;
      }

      if (dashRes.ok) setDashboard(await dashRes.json());
      if (pendingRes.ok) setPendingCaptures(await pendingRes.json());
      if (allRes.ok) setAllCaptures(await allRes.json());
      if (cfgRes.ok) {
        const cfgPayload = await cfgRes.json();
        const rc = cfgPayload.runtime_config || {};
        setRuntimeConfig({
          moisture_threshold_raw: rc.moisture_threshold_raw ?? '',
          compartment_midpoint_x: rc.compartment_midpoint_x ?? 0.5,
          compartment_barrier_margin: rc.compartment_barrier_margin ?? 0.04,
          show_compartment_overlay: rc.show_compartment_overlay ?? true,
          model_confidence: rc.model_confidence ?? 0.10,
          uncertain_confidence_threshold: rc.uncertain_confidence_threshold ?? 0.10,
        });
        if (cfgPayload.auto_approval) {
          setAutoApprovalInfo(cfgPayload.auto_approval);
        }
      }
      if (sensorLatestRes.ok) setAdminSensorData(await sensorLatestRes.json());
      if (sensorStatusRes.ok) setAdminSensorStatus(await sensorStatusRes.json());
      if (segRes.ok) setSegregationStatus(await segRes.json());
    } catch (err) {
      console.error('Failed to load admin data:', err);
    }
  }, [token]);

  useEffect(() => {
    fetchAdminData();
    const interval = setInterval(fetchAdminData, 1500);
    return () => clearInterval(interval);
  }, [fetchAdminData]);

  useEffect(() => {
    const tick = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(tick);
  }, []);

  const triggerCapture = async () => {
    setIsCapturing(true);
    setActionMessage(null);
    try {
      const res = await fetch('/api/admin/camera/capture', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await res.json();
      if (res.ok) {
        setActionMessage({
          type: 'success',
          text: `Capture executed (${data.inference_state || 'ok'}): ${data.detection_count} item(s) — Left: ${(data.left_result || 'empty').toUpperCase()}, Right: ${(data.right_result || 'empty').toUpperCase()}.`,
        });
        fetchAdminData();
      } else {
        setActionMessage({ type: 'error', text: data.detail || 'Camera capture failed' });
      }
    } catch (err) {
      setActionMessage({ type: 'error', text: err.message });
    } finally {
      setIsCapturing(false);
    }
  };

  const handleApprove = async (captureId) => {
    const res = await fetch(`/api/admin/captures/${captureId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ admin_note: reviewNotes[captureId] || '' }),
    });
    if (res.ok) {
      setActionMessage({ type: 'success', text: `Capture ${captureId.slice(0, 8)} approved.` });
      fetchAdminData();
    }
  };

  const handleReject = async (captureId) => {
    const res = await fetch(`/api/admin/captures/${captureId}/reject`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ admin_note: reviewNotes[captureId] || '' }),
    });
    if (res.ok) {
      setActionMessage({ type: 'success', text: `Capture ${captureId.slice(0, 8)} rejected.` });
      fetchAdminData();
    }
  };

  const handleCompartmentCorrection = async (captureId, side, value) => {
    const body = side === 'left' ? { left_final_class: value } : { right_final_class: value };
    const res = await fetch(`/api/admin/captures/${captureId}/compartments`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(body),
    });
    if (res.ok) {
      setActionMessage({ type: 'success', text: `Updated ${side} compartment to ${value}.` });
      fetchAdminData();
    }
  };

  const handleSegregationUpdate = async (captureId, segStatus) => {
    const res = await fetch(`/api/admin/captures/${captureId}/segregation`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ segregation_status: segStatus }),
    });
    if (res.ok) {
      setActionMessage({ type: 'success', text: `Physical segregation marked as ${segStatus}.` });
      fetchAdminData();
    }
  };

  const sendActuatorCommand = async (endpoint, body, successText) => {
    setActuatorLoading(true);
    setActionMessage(null);
    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (res.ok) {
        setActionMessage({ type: 'success', text: data.message || successText });
        fetchAdminData();
      } else {
        setActionMessage({ type: 'error', text: data.detail || 'Actuator command failed' });
      }
    } catch (err) {
      setActionMessage({ type: 'error', text: err.message });
    } finally {
      setActuatorLoading(false);
    }
  };

  const handleSegregationAction = async (endpoint, method = 'POST', body = null, okMsg = 'Updated') => {
    setActionMessage(null);
    try {
      const res = await fetch(endpoint, {
        method,
        headers: {
          ...(body ? { 'Content-Type': 'application/json' } : {}),
          Authorization: `Bearer ${token}`,
        },
        body: body ? JSON.stringify(body) : undefined,
      });
      const data = await res.json();
      if (res.ok) {
        setActionMessage({ type: 'success', text: okMsg });
        fetchAdminData();
      } else {
        setActionMessage({ type: 'error', text: data.detail || 'Segregation action failed' });
      }
    } catch (err) {
      setActionMessage({ type: 'error', text: err.message });
    }
  };

  const computeShortestRelativeDeg = (currentDeg, targetDeg) => {
    let diff = ((targetDeg - currentDeg) % 360 + 360) % 360;
    if (diff > 180) diff -= 360;
    return diff;
  };

  const handleSaveConfig = async (e) => {
    e.preventDefault();
    const payload = {
      moisture_threshold_raw:
        runtimeConfig.moisture_threshold_raw === '' ? null : Number(runtimeConfig.moisture_threshold_raw),
      compartment_midpoint_x: Number(runtimeConfig.compartment_midpoint_x),
      compartment_barrier_margin: Number(runtimeConfig.compartment_barrier_margin),
      show_compartment_overlay: Boolean(runtimeConfig.show_compartment_overlay),
      model_confidence: Number(runtimeConfig.model_confidence),
      uncertain_confidence_threshold: Number(runtimeConfig.uncertain_confidence_threshold),
    };
    const res = await fetch('/api/admin/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      setActionMessage({ type: 'success', text: 'Calibration & configuration saved.' });
      fetchAdminData();
    } else {
      const err = await res.json();
      setActionMessage({ type: 'error', text: err.detail || 'Failed to save configuration' });
    }
  };

  const handleReloadModel = async () => {
    const res = await fetch('/api/admin/model/reload', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await res.json();
    if (res.ok) {
      setActionMessage({
        type: data.loaded ? 'success' : 'error',
        text: data.loaded ? '3-class YOLO model loaded successfully.' : data.model_status?.error || 'Model unavailable.',
      });
      fetchAdminData();
    }
  };

  if (!token) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1.5rem' }}>
        <div className="card" style={{ maxWidth: '400px', width: '100%' }}>
          <div className="card-body" style={{ padding: '2rem' }}>
            <div style={{ textAlign: 'center', marginBottom: '1.5rem' }}>
              <div className="brand-icon" style={{ margin: '0 auto 0.85rem' }}>
                <ShieldCheck size={22} />
              </div>
              <h2 style={{ fontSize: '1.3rem', fontWeight: 700 }}>WasteSort AI Admin</h2>
              <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
                Sign in to review classifications &amp; calibrate hardware
              </p>
            </div>

            {loginError && (
              <div className="callout callout-error">
                <AlertTriangle size={16} />
                <span>{loginError}</span>
              </div>
            )}

            <form onSubmit={handleLogin}>
              <div style={{ marginBottom: '1.1rem' }}>
                <label style={{ display: 'block', fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                  ADMIN PASSWORD
                </label>
                <input
                  type="password"
                  className="form-input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary" style={{ width: '100%' }} disabled={isLoggingIn}>
                {isLoggingIn ? 'Authenticating...' : 'Sign In'}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ width: '100%', marginTop: '0.65rem' }}
                onClick={() => navigate('/')}
              >
                Back to Public Dashboard
              </button>
            </form>
          </div>
        </div>
      </div>
    );
  }

  const arduinoOnline = Boolean(adminSensorStatus?.connected && !adminSensorStatus?.stale);

  return (
    <>
      <header className="app-header">
        <div className="brand-section">
          <div className="brand-icon">
            <ShieldCheck size={22} />
          </div>
          <div>
            <h1 className="brand-title">WasteSort AI — Admin Console</h1>
            <div className="brand-subtitle">Review, Calibration, Actuators &amp; Model Control</div>
          </div>
        </div>

        <div className="nav-actions">
          <button className="btn btn-secondary" onClick={fetchAdminData} title="Refresh">
            <RefreshCw size={15} />
          </button>
          <button className="btn btn-secondary" onClick={() => navigate('/')}>
            Public View
          </button>
          <button className="btn btn-danger" onClick={handleLogout}>
            <LogOut size={15} /> Logout
          </button>
        </div>
      </header>

      <main className="main-container">
        {actionMessage && (
          <div className={`callout ${actionMessage.type === 'success' ? 'callout-success' : 'callout-error'}`}>
            {actionMessage.type === 'success' ? <CheckCircle size={17} /> : <AlertTriangle size={17} />}
            <span style={{ flex: 1 }}>{actionMessage.text}</span>
            <button onClick={() => setActionMessage(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit' }}>
              ✕
            </button>
          </div>
        )}

        {/* Organized 5-Section Admin Tabs */}
        <div className="admin-tabs">
          <button className={`btn ${activeTab === 'overview' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setActiveTab('overview')}>
            <Cpu size={15} /> System Overview
          </button>
          <button className={`btn ${activeTab === 'review' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setActiveTab('review')}>
            <Clock size={15} /> Classification Review ({pendingCaptures.length})
          </button>
          <button className={`btn ${activeTab === 'actuators' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setActiveTab('actuators')}>
            <Sliders size={15} /> Manual Actuator Controls
          </button>
          <button className={`btn ${activeTab === 'calibration' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setActiveTab('calibration')}>
            <Droplets size={15} /> Sensor Calibration
          </button>
          <button className={`btn ${activeTab === 'model' ? 'btn-primary' : 'btn-secondary'}`} onClick={() => setActiveTab('model')}>
            <Settings size={15} /> Model Configuration
          </button>
        </div>

        {/* 1. SYSTEM OVERVIEW */}
        {activeTab === 'overview' && dashboard && (
          <>
            <div className="metrics-grid">
              <div className="metric-card">
                <div className="metric-header">
                  <span>Pending Review</span>
                  <Clock size={17} color="var(--dry-accent)" />
                </div>
                <div className="metric-value" style={{ color: 'var(--dry-color)' }}>
                  {dashboard.pending_captures}
                </div>
                <div className="metric-footer">Awaiting admin approval</div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <span>Approved Captures</span>
                  <CheckCircle size={17} color="var(--wet-accent)" />
                </div>
                <div className="metric-value">{dashboard.approved_captures}</div>
                <div className="metric-footer">
                  Dry: {dashboard.dry_detections} · Wet: {dashboard.wet_detections} · Metal: {dashboard.metal_detections}
                </div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <span>Rejected Captures</span>
                  <XCircle size={17} color="var(--danger-color)" />
                </div>
                <div className="metric-value">{dashboard.rejected_captures}</div>
                <div className="metric-footer">Excluded from public dashboard</div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <span>Hardware &amp; Model</span>
                  <Cpu size={17} color="var(--primary)" />
                </div>
                <div style={{ fontSize: '0.8rem', fontFamily: 'var(--font-mono)', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                  <div>
                    CAM: <strong>{dashboard.camera_status?.status?.toUpperCase()}</strong> ({dashboard.camera_status?.port})
                  </div>
                  <div>
                    ARDUINO: <strong>{arduinoOnline ? 'ONLINE' : 'OFFLINE'}</strong> ({adminSensorStatus?.port || 'unconfigured'})
                  </div>
                  <div>
                    MODEL: <strong>{dashboard.model_status?.available ? '3-CLASS READY' : 'UNAVAILABLE'}</strong>
                  </div>
                </div>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <span className="section-title">
                  <Camera size={18} color="var(--primary)" /> ESP32-CAM Manual Capture
                </span>
                <button className="btn btn-primary" onClick={triggerCapture} disabled={isCapturing}>
                  {isCapturing ? <RefreshCw size={15} className="spin" /> : <Camera size={15} />}
                  {isCapturing ? 'Capturing...' : 'Capture Image Now'}
                </button>
              </div>
              <div className="card-body" style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                Triggers an on-demand chute capture on the configured camera port and runs 3-class YOLO + sensor fusion evaluation (if model weights are loaded).
              </div>
            </div>
          </>
        )}

        {/* 2. CLASSIFICATION REVIEW */}
        {activeTab === 'review' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {pendingCaptures.length === 0 ? (
              <div className="card" style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-muted)' }}>
                <CheckCircle size={36} style={{ margin: '0 auto 0.65rem', color: 'var(--wet-accent)' }} />
                <p style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Pending Review Queue is Empty</p>
              </div>
            ) : (
              pendingCaptures.map((cap) => {
                const autoSecondsLeft =
                  autoApprovalInfo.enabled && cap.auto_approve_at
                    ? Math.max(0, Math.ceil((new Date(cap.auto_approve_at).getTime() - nowMs) / 1000))
                    : null;
                const currentLeft = cap.left_final_class || cap.left_result || 'empty';
                const currentRight = cap.right_final_class || cap.right_result || 'empty';
                const isSupportedArrangement = ['empty/empty', 'dry/empty', 'wet/empty', 'empty/metal', 'dry/metal', 'wet/metal'].includes(
                  `${currentLeft.toLowerCase()}/${currentRight.toLowerCase()}`
                );

                return (
                <div key={cap.id} className="card">
                  <div className="card-header">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                      <span className="status-pill pending">PENDING</span>
                      {autoSecondsLeft !== null && (
                        <span className="status-pill online">
                          <Clock size={12} />
                          {autoSecondsLeft > 0 ? `Auto-approving in ${autoSecondsLeft}s` : 'Auto-approving...'}
                        </span>
                      )}
                      {!isSupportedArrangement && (
                        <span className="badge badge-conflict">UNSUPPORTED ARRANGEMENT</span>
                      )}
                      {cap.review_required ? <span className="badge badge-conflict">FLAGGED: {cap.review_reason || 'REVIEW'}</span> : null}
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                        ID: {cap.id.slice(0, 8)}...
                      </span>
                    </div>
                    <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                      {new Date(cap.captured_at).toLocaleString()}
                    </span>
                  </div>

                  <div className="card-body">
                    <div className="dashboard-split" style={{ marginBottom: 0 }}>
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', gap: '0.5rem' }}>
                          <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                            {(previewModes[cap.id] || 'prediction') === 'prediction' ? 'ANNOTATED PREDICTION' : 'RAW CAMERA CAPTURE'}
                          </span>
                          <div style={{ display: 'flex', gap: '0.35rem' }}>
                            <button
                              type="button"
                              className={`preset-btn`}
                              style={{
                                borderColor: (previewModes[cap.id] || 'prediction') === 'prediction' ? 'var(--primary)' : undefined,
                                color: (previewModes[cap.id] || 'prediction') === 'prediction' ? 'var(--primary)' : undefined,
                              }}
                              onClick={() => setPreviewModes({ ...previewModes, [cap.id]: 'prediction' })}
                            >
                              Prediction
                            </button>
                            <button
                              type="button"
                              className={`preset-btn`}
                              style={{
                                borderColor: previewModes[cap.id] === 'raw' ? 'var(--primary)' : undefined,
                                color: previewModes[cap.id] === 'raw' ? 'var(--primary)' : undefined,
                              }}
                              onClick={() => setPreviewModes({ ...previewModes, [cap.id]: 'raw' })}
                            >
                              Raw
                            </button>
                          </div>
                        </div>

                        <div
                          className="camera-frame-wrapper"
                          onClick={() =>
                            setSelectedImage({
                              primary: (previewModes[cap.id] || 'prediction') === 'raw' ? cap.raw_image_url : cap.prediction_image_url,
                              fallback: cap.raw_image_url,
                              rawUrl: cap.raw_image_url,
                              predUrl: cap.prediction_image_url,
                              mode: previewModes[cap.id] || 'prediction',
                            })
                          }
                          style={{ cursor: 'pointer' }}
                        >
                          <AuthenticatedImage
                            src={(previewModes[cap.id] || 'prediction') === 'raw' ? cap.raw_image_url : cap.prediction_image_url}
                            fallbackSrc={cap.raw_image_url}
                            token={token}
                            alt={`Capture ${cap.id.slice(0, 8)}`}
                            onAuthError={handleLogout}
                          />
                        </div>
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                        <div className="compartment-pair" style={{ marginTop: 0 }}>
                          <div className="compartment-box">
                            <div className="compartment-box-label">Left Compartment (Wet / Dry)</div>
                            <select
                              className="form-select"
                              value={currentLeft}
                              onChange={(e) => handleCompartmentCorrection(cap.id, 'left', e.target.value)}
                            >
                              {!['empty', 'wet', 'dry'].includes(currentLeft) && (
                                <option value={currentLeft} disabled>{currentLeft.toUpperCase()} (Unsupported)</option>
                              )}
                              <option value="empty">EMPTY</option>
                              <option value="wet">WET</option>
                              <option value="dry">DRY</option>
                            </select>
                          </div>

                          <div className="compartment-box">
                            <div className="compartment-box-label">Right Compartment (Metal)</div>
                            <select
                              className="form-select"
                              value={currentRight}
                              onChange={(e) => handleCompartmentCorrection(cap.id, 'right', e.target.value)}
                            >
                              {!['empty', 'metal'].includes(currentRight) && (
                                <option value={currentRight} disabled>{currentRight.toUpperCase()} (Unsupported)</option>
                              )}
                              <option value="empty">EMPTY</option>
                              <option value="metal">METAL</option>
                            </select>
                          </div>
                        </div>

                        {/* Detections, Confidence Scores & Bounding Boxes */}
                        <div style={{ background: 'var(--bg-subtle)', border: '1px solid var(--border-color)', borderRadius: '8px', padding: '0.65rem 0.75rem' }}>
                          <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-muted)', marginBottom: '0.35rem', textTransform: 'uppercase' }}>
                            Detections ({(cap.detections || []).length}) · State: {(cap.inference_state || 'detected').toUpperCase()}
                          </div>
                          {(!cap.detections || cap.detections.length === 0) ? (
                            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>No object detections recorded.</div>
                          ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                              {cap.detections.map((d) => (
                                <div key={d.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.76rem', gap: '0.5rem', flexWrap: 'wrap' }}>
                                  <span>
                                    <WasteBadge value={d.final_class || d.ai_class} />{' '}
                                    <strong style={{ fontFamily: 'var(--font-mono)' }}>{(d.ai_confidence * 100).toFixed(1)}%</strong>{' '}
                                    <span style={{ color: 'var(--text-muted)' }}>({d.compartment || 'unknown'})</span>
                                  </span>
                                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                                    bbox: [{Math.round(d.bbox_x)}, {Math.round(d.bbox_y)}, {Math.round(d.bbox_width)}×{Math.round(d.bbox_height)}]
                                  </span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>

                        <div>
                          <label style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem' }}>
                            PHYSICAL SEGREGATION STATUS
                          </label>
                          <select
                            className="form-select"
                            value={cap.segregation_status || 'not_started'}
                            onChange={(e) => handleSegregationUpdate(cap.id, e.target.value)}
                          >
                            <option value="not_started">NOT STARTED</option>
                            <option value="pending">PENDING SORT</option>
                            <option value="completed">COMPLETED</option>
                            <option value="skipped">SKIPPED</option>
                          </select>
                        </div>

                        <input
                          type="text"
                          className="form-input"
                          placeholder="Optional reviewer note..."
                          value={reviewNotes[cap.id] || ''}
                          onChange={(e) => setReviewNotes({ ...reviewNotes, [cap.id]: e.target.value })}
                        />

                        <div style={{ display: 'flex', gap: '0.75rem' }}>
                          <button className="btn btn-success" style={{ flex: 1 }} onClick={() => handleApprove(cap.id)}>
                            <CheckCircle size={15} /> Approve
                          </button>
                          <button className="btn btn-danger" style={{ flex: 1 }} onClick={() => handleReject(cap.id)}>
                            <XCircle size={15} /> Reject
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                );
              })
            )}

            {/* Audit History Table */}
            <RecentActivityTable
              captures={allCaptures}
              subtitle="All captured records (protected admin previews)"
              onViewImage={(cap) =>
                setSelectedImage({
                  primary: cap.prediction_image_url,
                  fallback: cap.raw_image_url,
                  rawUrl: cap.raw_image_url,
                  predUrl: cap.prediction_image_url,
                  mode: 'prediction',
                })
              }
            />
          </div>
        )}

        {/* 3. MANUAL ACTUATOR CONTROLS & AUTOMATIC SEGREGATION */}
        {activeTab === 'actuators' && (
          <div>
            {!arduinoOnline && (
              <div className="callout callout-warning">
                <AlertTriangle size={18} />
                <span>
                  <strong>Arduino Uno Disconnected:</strong> Physical actuator commands are disabled until the controller connects on {adminSensorStatus?.port || 'configured port'}.
                </span>
              </div>
            )}

            {/* Compact Automatic Segregation Control Panel */}
            <div className="card" style={{ marginBottom: '1.25rem' }}>
              <div className="card-header">
                <span className="section-title">
                  <RotateCw size={18} color="var(--primary)" />
                  Automatic Segregation Control Panel
                </span>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
                  <span className={`status-pill ${segregationStatus?.auto_segregation_enabled ? 'online' : 'neutral'}`}>
                    {segregationStatus?.auto_segregation_enabled ? 'AUTO SEGREGATION: ON' : 'AUTO SEGREGATION: OFF'}
                  </span>
                  <span className={`status-pill ${segregationStatus?.emergency_stopped ? 'offline' : segregationStatus?.busy ? 'pending' : 'online'}`}>
                    STATE: {(segregationStatus?.state || 'idle').toUpperCase()}
                  </span>
                </div>
              </div>

              <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                {segregationStatus?.last_error && (
                  <div className="callout callout-error" style={{ marginBottom: 0 }}>
                    <AlertTriangle size={16} />
                    <span>{segregationStatus.last_error}</span>
                  </div>
                )}

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem', fontSize: '0.82rem' }}>
                  <div className="compartment-box">
                    <div className="compartment-box-label">Estimated Stepper Position</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '1.05rem' }}>
                      {segregationStatus?.estimated_stepper_position_deg !== null && segregationStatus?.estimated_stepper_position_deg !== undefined
                        ? `${segregationStatus.estimated_stepper_position_deg}°`
                        : '—'}
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      Dry Zero: {segregationStatus?.dry_zero_established ? 'Established' : 'Not Set (Required)'}
                    </div>
                  </div>

                  <div className="compartment-box">
                    <div className="compartment-box-label">Target Bin &amp; Progress</div>
                    <div style={{ fontWeight: 700 }}>
                      {segregationStatus?.target_bin ? segregationStatus.target_bin.toUpperCase() : 'NONE'}
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                      {segregationStatus?.progress_message || 'Ready'}
                    </div>
                  </div>

                  <div className="compartment-box">
                    <div className="compartment-box-label">Opening Angles (Calibrated)</div>
                    <div style={{ display: 'flex', gap: '0.4rem', marginTop: '0.25rem' }}>
                      <select
                        className="form-select"
                        value={segregationStatus?.left_open_angle ?? 15}
                        onChange={(e) =>
                          handleSegregationAction('/api/admin/config', 'PUT', { left_open_angle: Number(e.target.value) }, 'Left opening angle updated.')
                        }
                      >
                        <option value={15}>Left: 15°</option>
                        <option value={165}>Left: 165°</option>
                      </select>
                      <select
                        className="form-select"
                        value={segregationStatus?.right_open_angle ?? 165}
                        onChange={(e) =>
                          handleSegregationAction('/api/admin/config', 'PUT', { right_open_angle: Number(e.target.value) }, 'Right opening angle updated.')
                        }
                      >
                        <option value={165}>Right: 165°</option>
                        <option value={15}>Right: 15°</option>
                      </select>
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.8rem', fontWeight: 600 }}>
                    <input
                      type="checkbox"
                      checked={Boolean(segregationStatus?.independent_discharge_confirmed)}
                      onChange={(e) =>
                        handleSegregationAction(
                          '/api/admin/config',
                          'PUT',
                          { independent_discharge_confirmed: e.target.checked },
                          'Dual-compartment discharge setting updated.'
                        )
                      }
                    />
                    Independent dual-compartment discharge confirmed
                  </label>

                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={!arduinoOnline || segregationStatus?.busy}
                      onClick={() =>
                        handleSegregationAction('/api/admin/segregation/zero', 'POST', null, 'Dry bin zero reference established (0°).')
                      }
                    >
                      Set Dry Zero Reference
                    </button>

                    <button
                      type="button"
                      className={`btn ${segregationStatus?.auto_segregation_enabled ? 'btn-secondary' : 'btn-primary'}`}
                      onClick={() =>
                        handleSegregationAction(
                          '/api/admin/config',
                          'PUT',
                          { auto_segregation_enabled: !segregationStatus?.auto_segregation_enabled },
                          `Automatic segregation ${!segregationStatus?.auto_segregation_enabled ? 'enabled' : 'disabled'}.`
                        )
                      }
                    >
                      {segregationStatus?.auto_segregation_enabled ? 'Disable Auto Segregation' : 'Enable Auto Segregation'}
                    </button>

                    <button
                      type="button"
                      className="btn btn-danger"
                      onClick={() =>
                        handleSegregationAction('/api/admin/segregation/stop', 'POST', null, 'Emergency software stop activated.')
                      }
                    >
                      Emergency Stop
                    </button>

                    {(segregationStatus?.emergency_stopped || segregationStatus?.state === 'error' || segregationStatus?.state === 'aborted') && (
                      <button
                        type="button"
                        className="btn btn-success"
                        onClick={() =>
                          handleSegregationAction('/api/admin/segregation/recover', 'POST', null, 'Segregation state recovered to Ready.')
                        }
                      >
                        Clear / Recover
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>

            <div className="actuator-grid">
              <div className="actuator-control-card">
                <div className="sensor-card-header">
                  <strong>Trap Door Servo (D11)</strong>
                  <span className="sensor-pin-badge">0° – 180°</span>
                </div>
                <ServoDial angle={adminSensorData?.actuators?.servo_angle ?? servoAngle} />
                <div className="control-input-row">
                  <input
                    type="range"
                    min="0"
                    max="180"
                    value={servoAngle}
                    onChange={(e) => setServoAngle(Number(e.target.value))}
                    style={{ flex: 1 }}
                    disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                  />
                  <input
                    type="number"
                    className="form-input"
                    style={{ width: '74px' }}
                    min="0"
                    max="180"
                    value={servoAngle}
                    onChange={(e) => setServoAngle(Math.max(0, Math.min(180, Number(e.target.value))))}
                    disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                  />
                </div>
                <div className="preset-btn-group">
                  {[
                    { angle: 15, label: 'Open 1 (15°)' },
                    { angle: 83, label: 'Close (83°)' },
                    { angle: 165, label: 'Open 2 (165°)' },
                  ].map(({ angle, label }) => (
                    <button
                      key={angle}
                      className="preset-btn"
                      disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                      onClick={() => {
                        setServoAngle(angle);
                        sendActuatorCommand('/api/admin/actuators/servo', { angle }, `Servo set to ${angle}°`);
                      }}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <button
                  className="btn btn-primary"
                  disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                  onClick={() => sendActuatorCommand('/api/admin/actuators/servo', { angle: servoAngle }, `Servo set to ${servoAngle}°`)}
                >
                  Set Servo to {servoAngle}°
                </button>
              </div>

              <div className="actuator-control-card">
                <div className="sensor-card-header">
                  <strong>Bin Platform Stepper (D5–D8)</strong>
                  <span className="sensor-pin-badge">-360° to +360°</span>
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                  Estimated position:{' '}
                  <strong style={{ fontFamily: 'var(--font-mono)' }}>
                    {segregationStatus?.estimated_stepper_position_deg ?? adminSensorData?.actuators?.stepper_angle_estimated ?? '—'}°
                  </strong>
                </div>
                <input
                  type="number"
                  className="form-input"
                  min="-360"
                  max="360"
                  value={stepperAngle}
                  onChange={(e) => setStepperAngle(Math.max(-360, Math.min(360, Number(e.target.value))))}
                  disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                />
                <div className="preset-btn-group">
                  {[
                    { label: 'Dry (0°)', target: 0 },
                    { label: 'Wet (160°)', target: 160 },
                    { label: 'Metal (-20°)', target: -20 },
                  ].map(({ label, target }) => (
                    <button
                      key={label}
                      className="preset-btn"
                      disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                      onClick={() => {
                        const cur = segregationStatus?.estimated_stepper_position_deg ?? 0;
                        const delta = computeShortestRelativeDeg(cur, target);
                        setStepperAngle(delta);
                        sendActuatorCommand('/api/admin/actuators/stepper', { angle: delta }, `Moved to ${label} (Δ ${delta}°)`);
                      }}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <div className="preset-btn-group">
                  {[-90, -45, 45, 90, 180].map((deg) => (
                    <button
                      key={deg}
                      className="preset-btn"
                      disabled={actuatorLoading || !arduinoOnline || segregationStatus?.busy}
                      onClick={() => {
                        setStepperAngle(deg);
                        sendActuatorCommand('/api/admin/actuators/stepper', { angle: deg }, `Stepper rotated ${deg}°`);
                      }}
                    >
                      {deg > 0 ? `+${deg}°` : `${deg}°`}
                    </button>
                  ))}
                </div>
                <button
                  className="btn btn-primary"
                  disabled={actuatorLoading || !arduinoOnline}
                  onClick={() =>
                    sendActuatorCommand('/api/admin/actuators/stepper', { angle: stepperAngle }, `Stepper rotated ${stepperAngle}°`)
                  }
                >
                  Rotate Stepper {stepperAngle > 0 ? `+${stepperAngle}°` : `${stepperAngle}°`}
                </button>
              </div>

              <div className="actuator-control-card">
                <div className="sensor-card-header">
                  <strong>Stepper Speed (RPM)</strong>
                  <span className="sensor-pin-badge">1 – 10 RPM</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="10"
                  value={stepperSpeed}
                  onChange={(e) => setStepperSpeed(Number(e.target.value))}
                  disabled={actuatorLoading || !arduinoOnline}
                />
                <div className="preset-btn-group">
                  {[2, 5, 8, 10].map((rpm) => (
                    <button
                      key={rpm}
                      className="preset-btn"
                      disabled={actuatorLoading || !arduinoOnline}
                      onClick={() => {
                        setStepperSpeed(rpm);
                        sendActuatorCommand('/api/admin/actuators/stepper/speed', { rpm }, `Speed set to ${rpm} RPM`);
                      }}
                    >
                      {rpm} RPM
                    </button>
                  ))}
                </div>
                <button
                  className="btn btn-secondary"
                  disabled={actuatorLoading || !arduinoOnline}
                  onClick={() =>
                    sendActuatorCommand('/api/admin/actuators/stepper/speed', { rpm: stepperSpeed }, `Speed set to ${stepperSpeed} RPM`)
                  }
                >
                  Apply Speed ({stepperSpeed} RPM)
                </button>
              </div>
            </div>
          </div>
        )}

        {/* 4. SENSOR CALIBRATION */}
        {activeTab === 'calibration' && (
          <form className="card" onSubmit={handleSaveConfig}>
            <div className="card-header">
              <span className="section-title">
                <Droplets size={18} color="var(--primary)" /> Sensor &amp; Compartment Boundary Calibration
              </span>
            </div>
            <div className="card-body" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1.1rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '0.35rem' }}>
                  Moisture Threshold (10-bit ADC raw, 0–1023)
                </label>
                <input
                  type="number"
                  className="form-input"
                  min="0"
                  max="1023"
                  placeholder="Uncalibrated (leave blank)"
                  value={runtimeConfig.moisture_threshold_raw}
                  onChange={(e) => setRuntimeConfig({ ...runtimeConfig, moisture_threshold_raw: e.target.value })}
                />
                <div className="sensor-note">Leave empty until physically calibrated with wet vs dry samples.</div>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '0.35rem' }}>
                  Compartment Midpoint X (0.10 – 0.90)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.1"
                  max="0.9"
                  className="form-input"
                  value={runtimeConfig.compartment_midpoint_x}
                  onChange={(e) => setRuntimeConfig({ ...runtimeConfig, compartment_midpoint_x: e.target.value })}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '0.35rem' }}>
                  Barrier Overlap Margin (0.00 – 0.20)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="0.2"
                  className="form-input"
                  value={runtimeConfig.compartment_barrier_margin}
                  onChange={(e) => setRuntimeConfig({ ...runtimeConfig, compartment_barrier_margin: e.target.value })}
                />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingTop: '1.25rem' }}>
                <input
                  type="checkbox"
                  id="showOverlayChk"
                  checked={Boolean(runtimeConfig.show_compartment_overlay)}
                  onChange={(e) => setRuntimeConfig({ ...runtimeConfig, show_compartment_overlay: e.target.checked })}
                />
                <label htmlFor="showOverlayChk" style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                  Show Compartment Divider Overlay
                </label>
              </div>
            </div>
            <div className="card-header" style={{ borderTop: '1px solid var(--border-color)', borderBottom: 'none' }}>
              <span className="sensor-note">Changes persist in SQLite app_config without overwriting .env.</span>
              <button type="submit" className="btn btn-primary">
                Save Calibration
              </button>
            </div>
          </form>
        )}

        {/* 5. MODEL CONFIGURATION & STATUS */}
        {activeTab === 'model' && (
          <form className="card" onSubmit={handleSaveConfig}>
            <div className="card-header">
              <span className="section-title">
                <Settings size={18} color="var(--primary)" /> 3-Class YOLO Model Configuration
              </span>
              <button type="button" className="btn btn-secondary" onClick={handleReloadModel}>
                <RefreshCw size={14} /> Reload Model Weights
              </button>
            </div>
            <div className="card-body">
              <div style={{ marginBottom: '1rem', fontSize: '0.85rem', fontFamily: 'var(--font-mono)' }}>
                <div>
                  Status:{' '}
                  <span className={`status-pill ${dashboard?.model_status?.available ? 'online' : 'offline'}`}>
                    {dashboard?.model_status?.available ? 'READY (3-CLASS)' : 'UNAVAILABLE'}
                  </span>
                </div>
                <div style={{ marginTop: '0.5rem' }}>
                  Required Classes: <strong>dry, wet, metal</strong>
                </div>
                {dashboard?.model_status?.error && (
                  <div className="callout callout-warning" style={{ marginTop: '0.75rem' }}>
                    <AlertTriangle size={16} />
                    <span>{dashboard.model_status.error}</span>
                  </div>
                )}
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '0.35rem' }}>
                    Detection Confidence Threshold (0.05 – 0.95)
                  </label>
                  <input
                    type="number"
                    step="0.05"
                    min="0.05"
                    max="0.95"
                    className="form-input"
                    value={runtimeConfig.model_confidence}
                    onChange={(e) => setRuntimeConfig({ ...runtimeConfig, model_confidence: e.target.value })}
                  />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '0.35rem' }}>
                    Uncertainty Review Threshold (0.05 – 0.95)
                  </label>
                  <input
                    type="number"
                    step="0.05"
                    min="0.05"
                    max="0.95"
                    className="form-input"
                    value={runtimeConfig.uncertain_confidence_threshold}
                    onChange={(e) => setRuntimeConfig({ ...runtimeConfig, uncertain_confidence_threshold: e.target.value })}
                  />
                </div>
              </div>

              <div style={{ marginTop: '1.25rem' }}>
                <button type="submit" className="btn btn-primary">
                  Save Model Thresholds
                </button>
              </div>
            </div>
          </form>
        )}
      </main>

      {selectedImage && (
        <div className="modal-overlay" onClick={() => setSelectedImage(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="card-header">
              <span style={{ fontWeight: 700 }}>
                Image Inspection ({selectedImage.mode === 'raw' ? 'Raw Camera' : 'Annotated Prediction'})
              </span>
              <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                {selectedImage.predUrl && selectedImage.rawUrl && (
                  <>
                    <button
                      type="button"
                      className={`btn ${selectedImage.mode !== 'raw' ? 'btn-primary' : 'btn-secondary'}`}
                      style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                      onClick={() => setSelectedImage({ ...selectedImage, primary: selectedImage.predUrl, mode: 'prediction' })}
                    >
                      Prediction
                    </button>
                    <button
                      type="button"
                      className={`btn ${selectedImage.mode === 'raw' ? 'btn-primary' : 'btn-secondary'}`}
                      style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                      onClick={() => setSelectedImage({ ...selectedImage, primary: selectedImage.rawUrl, mode: 'raw' })}
                    >
                      Raw
                    </button>
                  </>
                )}
                <button className="btn btn-secondary" onClick={() => setSelectedImage(null)}>
                  ✕
                </button>
              </div>
            </div>
            <div style={{ padding: '1rem', background: '#0f172a', textAlign: 'center', minHeight: '240px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <AuthenticatedImage
                src={selectedImage.primary}
                fallbackSrc={selectedImage.fallback}
                token={token}
                alt="Detailed inspection"
                style={{ maxWidth: '100%', maxHeight: '75vh', objectFit: 'contain' }}
                onAuthError={handleLogout}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
