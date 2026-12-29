export type UserRole = 'BEEKEEPER' | 'ADMIN';
export type DeviceStatus = 'ONLINE' | 'DELAYED' | 'OFFLINE';
export type HiveStatus = 'NORMAL' | 'WARNING' | 'CRITICAL';
export type NotificationSeverity = 'INFO' | 'WARNING' | 'CRITICAL';
export type NotificationStatus = 'ACTIVE' | 'ACKNOWLEDGED' | 'RESOLVED';
export type PredictionTier = 'PRELIMINARY' | 'TRAINED';

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  temperature_unit: 'C' | 'F';
  weight_unit: 'kg' | 'lb';
}

export interface Hive {
  id: number;
  owner_id: number;
  name: string;
  location?: string | null;
  description?: string | null;
  is_active: boolean;
  tare_weight_kg: number;
  bee_brood_baseline_kg: number;
  target_honey_yield_kg: number;
  temp_min_alert_c?: number | null;
  temp_max_alert_c?: number | null;
  humidity_min_alert_pct?: number | null;
  humidity_max_alert_pct?: number | null;
  weight_drop_alert_pct?: number | null;
  weight_drop_window_min?: number | null;
  sound_alert_multiplier?: number | null;
  created_at: string;
  updated_at: string;
}

export interface IotDevice {
  id: number;
  hive_id?: number | null;
  owner_id: number;
  device_id: string;
  fw_version?: string | null;
  is_active: boolean;
  calibration_factor?: number | null;
  tare_offset_raw?: number | null;
  last_seen_at?: string | null;
  last_seq?: number | null;
  total_readings: number;
  failed_readings: number;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SensorReading {
  id: number;
  hive_id: number;
  device_id: number;
  seq: number;
  ts: string;
  received_at: string;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  weight_kg?: number | null;
  sound_level?: number | null;
  wifi_rssi?: number | null;
  fw_version?: string | null;
  is_flagged: boolean;
  flag_reason?: string | null;
}

export interface HiveMonitoringRecord {
  id: number;
  hive_id: number;
  status: HiveStatus;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  weight_kg?: number | null;
  sound_level?: number | null;
  net_honey_estimate_kg?: number | null;
  explanations?: string[] | null;
  recommendations?: string[] | null;
  recorded_at: string;
  created_at: string;
}

export interface YieldPrediction {
  id: number;
  hive_id: number;
  tier: PredictionTier;
  model_version?: string | null;
  estimated_honey_kg?: number | null;
  daily_growth_kg?: number | null;
  weekly_growth_kg?: number | null;
  predicted_yield_kg?: number | null;
  expected_harvest_date?: string | null;
  readiness_pct?: number | null;
  confidence_score?: number | null;
  confidence_reason?: string | null;
  mae?: number | null;
  rmse?: number | null;
  training_set_size?: number | null;
  feature_names?: string[] | null;
  recommendations?: string[] | null;
  assumptions?: Record<string, any> | null;
  predicted_at: string;
}

export interface HarvestRecord {
  id: number;
  hive_id: number;
  recorded_by_id: number;
  harvest_date: string;
  quantity_kg: number;
  notes?: string | null;
  weight_before_kg?: number | null;
  weight_after_kg?: number | null;
  created_at: string;
  updated_at: string;
}

export interface Notification {
  id: number;
  hive_id: number;
  user_id: number;
  severity: NotificationSeverity;
  status: NotificationStatus;
  title: string;
  message: string;
  explanation?: string | null;
  recommended_action?: string | null;
  alert_type?: string | null;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SensorPoint {
  ts: string;
  temperature_c?: number | null;
  humidity_pct?: number | null;
  weight_kg?: number | null;
  sound_level?: number | null;
  wifi_rssi?: number | null;
  net_honey_kg?: number | null;
}
