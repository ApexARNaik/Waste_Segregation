// Dedicated static demonstration dataset for /presentation.
// Strictly isolated from live hardware, serial ports, actuators, and SQLite database.

export const PRESENTATION_HEALTH = {
  status: 'healthy',
  api_status: 'healthy',
  database_status: 'connected',
  camera_status: 'connected',
  arduino_status: 'connected',
  model_status: {
    loaded: true,
    available: true,
    status: 'ready',
    model_path: 'models/waste_models_v2.pt',
    classes: { 0: 'dry', 1: 'wet', 2: 'metal' },
    confidence_threshold: 0.25,
  },
};

export const PRESENTATION_STATS = {
  approved_captures: 48,
  pending_captures: 2,
  completed_segregation_events: 46,
  total_waste_items: 86,
  approved_dry_detections: 38,
  approved_wet_detections: 27,
  approved_metal_detections: 21,
  waste_distribution: {
    dry: 38,
    wet: 27,
    metal: 21,
  },
};

export const PRESENTATION_SENSORS = {
  connected: true,
  last_update: '2026-12-10T08:30:12Z',
  stale: false,
  sensors: {
    rain_analog_raw: 284,
    rain_analog: 1137,
    rain_digital: 0,
    ir_raw: 0,
    ir_detected: true,
    inductive_raw: 0,
    metal_detected: true,
  },
  actuators: {
    servo_angle: 90,
    stepper_angle_estimated: 120,
    stepper_speed_rpm: 6,
    stepper_busy: false,
  },
};

export const PRESENTATION_SENSOR_STATUS = {
  connected: true,
  port: 'COM4 (Demo)',
  baud: 9600,
  last_update: '2026-12-10T08:30:12Z',
  stale: false,
  last_error: null,
};

function renderItemSvg(kind, cx, cy) {
  if (kind === 'wet') {
    return `
      <ellipse cx="${cx}" cy="${cy}" rx="64" ry="48" fill="#84cc16" opacity="0.35" stroke="#16a34a" stroke-width="2" />
      <circle cx="${cx - 14}" cy="${cy - 8}" r="22" fill="#65a30d" opacity="0.55" />
      <circle cx="${cx + 22}" cy="${cy + 10}" r="16" fill="#4d7c0f" opacity="0.55" />
      <text x="${cx}" y="${cy + 68}" font-family="sans-serif" font-size="12" font-weight="700" fill="#15803d" text-anchor="middle">WET</text>
    `;
  }
  if (kind === 'dry') {
    return `
      <rect x="${cx - 56}" y="${cy - 44}" width="112" height="88" rx="8" fill="#fbbf24" opacity="0.35" stroke="#d97706" stroke-width="2" />
      <line x1="${cx - 42}" y1="${cy - 18}" x2="${cx + 42}" y2="${cy - 18}" stroke="#b45309" stroke-width="2" />
      <line x1="${cx - 42}" y1="${cy + 8}" x2="${cx + 28}" y2="${cy + 8}" stroke="#b45309" stroke-width="2" />
      <text x="${cx}" y="${cy + 68}" font-family="sans-serif" font-size="12" font-weight="700" fill="#b45309" text-anchor="middle">DRY</text>
    `;
  }
  if (kind === 'metal') {
    return `
      <rect x="${cx - 46}" y="${cy - 58}" width="92" height="116" rx="14" fill="#94a3b8" opacity="0.55" stroke="#475569" stroke-width="2" />
      <ellipse cx="${cx}" cy="${cy - 58}" rx="46" ry="11" fill="#cbd5e1" stroke="#475569" stroke-width="2" />
      <line x1="${cx - 36}" y1="${cy - 8}" x2="${cx + 36}" y2="${cy - 8}" stroke="#475569" stroke-width="2" stroke-dasharray="4 4" />
      <text x="${cx}" y="${cy + 78}" font-family="sans-serif" font-size="12" font-weight="700" fill="#334155" text-anchor="middle">METAL</text>
    `;
  }
  return `
    <text x="${cx}" y="${cy + 4}" font-family="sans-serif" font-size="13" font-weight="600" fill="#94a3b8" text-anchor="middle">EMPTY COMPARTMENT</text>
  `;
}

function buildDualBoxSvg(leftKind, rightKind) {
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 400" width="640" height="400">
      <rect width="640" height="400" fill="#e2e8f0" />
      <rect x="20" y="20" width="290" height="360" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="2" />
      <rect x="330" y="20" width="290" height="360" rx="8" fill="#f8fafc" stroke="#cbd5e1" stroke-width="2" />
      <rect x="310" y="16" width="20" height="368" rx="4" fill="#334155" />
      <text x="165" y="46" font-family="sans-serif" font-size="13" font-weight="700" fill="#475569" text-anchor="middle">LEFT COMPARTMENT (WET / DRY)</text>
      <text x="475" y="46" font-family="sans-serif" font-size="13" font-weight="700" fill="#475569" text-anchor="middle">RIGHT COMPARTMENT (METAL / DRY)</text>
      ${renderItemSvg(leftKind, 165, 215)}
      ${renderItemSvg(rightKind, 475, 215)}
    </svg>
  `;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export const PRESENTATION_CAPTURES = [
  {
    id: 'demo-cap-001',
    captured_at: '2026-12-10T08:30:10Z',
    status: 'approved',
    model_id: 'waste_models_v2',
    left_result: 'wet',
    right_result: 'metal',
    inference_state: 'detected',
    review_required: 0,
    decision_source: 'vision_and_sensors_agree',
    segregation_status: 'completed',
    image_url: buildDualBoxSvg('wet', 'metal'),
    image_width: 640,
    image_height: 400,
    detections: [
      { id: 'demo-det-1', item_index: 0, final_class: 'wet', ai_confidence: 0.94, bbox_x: 88, bbox_y: 152, bbox_width: 154, bbox_height: 126, compartment: 'left', compartment_conflict: 0 },
      { id: 'demo-det-2', item_index: 1, final_class: 'metal', ai_confidence: 0.96, bbox_x: 416, bbox_y: 138, bbox_width: 114, bbox_height: 152, compartment: 'right', compartment_conflict: 0 },
    ],
  },
  {
    id: 'demo-cap-002',
    captured_at: '2026-12-10T08:22:45Z',
    status: 'approved',
    model_id: 'waste_models_v2',
    left_result: 'dry',
    right_result: 'metal',
    inference_state: 'detected',
    review_required: 0,
    decision_source: 'vision_and_sensors_agree',
    segregation_status: 'completed',
    image_url: buildDualBoxSvg('dry', 'metal'),
    detections: [
      { id: 'demo-det-3', item_index: 0, final_class: 'dry', ai_confidence: 0.91, bbox_x: 90, bbox_y: 150, bbox_width: 130, bbox_height: 110, compartment: 'left', compartment_conflict: 0 },
      { id: 'demo-det-4', item_index: 1, final_class: 'metal', ai_confidence: 0.93, bbox_x: 420, bbox_y: 145, bbox_width: 100, bbox_height: 140, compartment: 'right', compartment_conflict: 0 },
    ],
  },
  {
    id: 'demo-cap-003',
    captured_at: '2026-12-10T08:15:20Z',
    status: 'approved',
    model_id: 'waste_models_v2',
    left_result: 'wet',
    right_result: 'dry',
    inference_state: 'detected',
    review_required: 0,
    decision_source: 'vision_and_sensors_agree',
    segregation_status: 'completed',
    image_url: buildDualBoxSvg('wet', 'dry'),
    detections: [
      { id: 'demo-det-5', item_index: 0, final_class: 'wet', ai_confidence: 0.89, bbox_x: 100, bbox_y: 160, bbox_width: 120, bbox_height: 110, compartment: 'left', compartment_conflict: 0 },
      { id: 'demo-det-6', item_index: 1, final_class: 'dry', ai_confidence: 0.88, bbox_x: 430, bbox_y: 165, bbox_width: 110, bbox_height: 105, compartment: 'right', compartment_conflict: 0 },
    ],
  },
  {
    id: 'demo-cap-004',
    captured_at: '2026-12-10T08:06:05Z',
    status: 'approved',
    model_id: 'waste_models_v2',
    left_result: 'dry',
    right_result: 'empty',
    inference_state: 'detected',
    review_required: 0,
    decision_source: 'vision_only',
    segregation_status: 'completed',
    image_url: buildDualBoxSvg('dry', 'empty'),
    detections: [
      { id: 'demo-det-7', item_index: 0, final_class: 'dry', ai_confidence: 0.92, bbox_x: 110, bbox_y: 170, bbox_width: 115, bbox_height: 100, compartment: 'left', compartment_conflict: 0 },
    ],
  },
  {
    id: 'demo-cap-005',
    captured_at: '2026-12-10T07:54:12Z',
    status: 'approved',
    model_id: 'waste_models_v2',
    left_result: 'empty',
    right_result: 'metal',
    inference_state: 'detected',
    review_required: 0,
    decision_source: 'vision_and_sensors_agree',
    segregation_status: 'pending',
    image_url: buildDualBoxSvg('empty', 'metal'),
    detections: [
      { id: 'demo-det-8', item_index: 0, final_class: 'metal', ai_confidence: 0.95, bbox_x: 425, bbox_y: 150, bbox_width: 105, bbox_height: 130, compartment: 'right', compartment_conflict: 0 },
    ],
  },
];
