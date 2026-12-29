import {
  User,
  Hive,
  IotDevice,
  SensorReading,
  HiveMonitoringRecord,
  YieldPrediction,
  HarvestRecord,
  Notification,
  SensorPoint,
} from '../types';

const BASE_URL = '/api/v1';

class ApiClient {
  private token: string | null = null;

  constructor() {
    this.token = localStorage.getItem('hc_token');
  }

  setToken(token: string | null) {
    this.token = token;
    if (token) {
      localStorage.setItem('hc_token', token);
    } else {
      localStorage.removeItem('hc_token');
    }
  }

  getToken(): string | null {
    return this.token;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string>),
    };

    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    const res = await fetch(`${BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });

    if (res.status === 401) {
      this.setToken(null);
      window.dispatchEvent(new Event('hc_auth_expired'));
      throw new Error('Unauthorized');
    }

    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Request failed' }));
      throw new Error(err.detail || `Error ${res.status}`);
    }

    if (res.status === 204) {
      return {} as T;
    }

    return res.json();
  }

  // --- Auth ---
  async login(email: string, password: string) {
    const res = await this.request<{ access_token: string; refresh_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    this.setToken(res.access_token);
    return res;
  }

  async register(data: { email: string; password: string; full_name: string }) {
    return this.request<User>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getMe() {
    return this.request<User>('/auth/me');
  }

  async updateMe(data: Partial<User>) {
    return this.request<User>('/auth/me', {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  // --- Hives ---
  async listHives() {
    return this.request<Hive[]>('/hives');
  }

  async getHive(id: number) {
    return this.request<Hive>(`/hives/${id}`);
  }

  async createHive(data: Partial<Hive>) {
    return this.request<Hive>('/hives', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateHive(id: number, data: Partial<Hive>) {
    return this.request<Hive>(`/hives/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  // --- Devices ---
  async listDevices() {
    return this.request<IotDevice[]>('/devices');
  }

  async pollEsp32Direct(hiveId: number, esp32Ip: string) {
    return this.request<{
      status: string;
      ip: string;
      reading?: SensorReading;
      detail?: string;
    }>('/devices/poll-esp32', {
      method: 'POST',
      body: JSON.stringify({ hive_id: hiveId, esp32_ip: esp32Ip }),
    });
  }

  async registerDevice(data: { device_id: string; hive_id?: number | null; notes?: string }) {
    return this.request<{ device_id: string; raw_api_key: string }>('/devices', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async rotateApiKey(devicePk: number) {
    return this.request<{ device_id: string; raw_api_key: string }>(`/devices/${devicePk}/rotate-key`, {
      method: 'POST',
    });
  }

  async updateDevice(devicePk: number, data: Partial<IotDevice>) {
    return this.request<IotDevice>(`/devices/${devicePk}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async deleteDevice(devicePk: number) {
    return this.request<void>(`/devices/${devicePk}`, {
      method: 'DELETE',
    });
  }

  // --- Monitoring & Health ---
  async getHiveHealth(hiveId: number) {
    return this.request<HiveMonitoringRecord>(`/monitoring/health/${hiveId}`);
  }

  async listNotifications(hiveId?: number, status?: string) {
    const params = new URLSearchParams();
    if (hiveId) params.append('hive_id', hiveId.toString());
    if (status) params.append('status', status);
    return this.request<Notification[]>(`/notifications?${params.toString()}`);
  }

  async updateNotification(id: number, status: string) {
    return this.request<Notification>(`/notifications/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
  }

  // --- Predictions ---
  async getPrediction(hiveId: number) {
    return this.request<YieldPrediction>(`/predictions/${hiveId}`);
  }

  async triggerPrediction(hiveId: number) {
    return this.request<YieldPrediction>(`/predictions/${hiveId}/trigger`, {
      method: 'POST',
    });
  }

  async getPredictionHistory(hiveId: number) {
    return this.request<YieldPrediction[]>(`/predictions/${hiveId}/history`);
  }

  // --- Harvests ---
  async listHarvests(hiveId?: number) {
    const params = hiveId ? `?hive_id=${hiveId}` : '';
    return this.request<HarvestRecord[]>(`/harvests${params}`);
  }

  async createHarvest(data: Partial<HarvestRecord>) {
    return this.request<HarvestRecord>('/harvests', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async deleteHarvest(id: number) {
    return this.request<void>(`/harvests/${id}`, {
      method: 'DELETE',
    });
  }

  // --- Analytics ---
  async getAnalytics(hiveId: number, range: string, resolution?: string) {
    const params = new URLSearchParams({ time_range: range });
    if (resolution) params.append('resolution', resolution);
    return this.request<{ hive_id: number; range: string; resolution: string; points: SensorPoint[] }>(
      `/analytics/hives/${hiveId}/readings?${params.toString()}`
    );
  }

  getExportUrl(hiveId: number): string {
    return `${BASE_URL}/analytics/hives/${hiveId}/export`;
  }
}

export const api = new ApiClient();
