import React, { useEffect, useState, useRef } from 'react';
import { Hive, SensorReading, HiveMonitoringRecord, IotDevice } from '../../types';
import { api } from '../../api/client';
import { MetricCard } from '../../components/MetricCard';
import {
  Thermometer,
  Droplets,
  Scale,
  Volume2,
  Activity,
  ShieldCheck,
  AlertTriangle,
  AlertCircle,
  Clock,
  Wifi,
  Radio,
  RefreshCw,
  Check,
  Zap,
  Globe,
} from 'lucide-react';
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip } from 'recharts';

interface DashboardProps {
  selectedHive: Hive;
  latestReading: SensorReading | null;
}

export const Dashboard: React.FC<DashboardProps> = ({ selectedHive, latestReading }) => {
  const [health, setHealth] = useState<HiveMonitoringRecord | null>(null);
  const [device, setDevice] = useState<IotDevice | null>(null);
  const [chartPoints, setChartPoints] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // --- ESP32 Direct IP Connect State ---
  const [esp32Ip, setEsp32Ip] = useState<string>(() => {
    return localStorage.getItem(`esp32_ip_${selectedHive.id}`) || '192.168.1.';
  });
  const [isAutoPolling, setIsAutoPolling] = useState<boolean>(true);
  const [isTaring, setIsTaring] = useState<boolean>(false);
  const [tareSuccessMsg, setTareSuccessMsg] = useState<string | null>(null);
  const [directStatus, setDirectStatus] = useState<'idle' | 'connecting' | 'connected' | 'error'>('idle');
  const [directErrorMsg, setDirectErrorMsg] = useState<string | null>(null);
  const [lastDirectPing, setLastDirectPing] = useState<number | null>(null);
  const [lastDirectReading, setLastDirectReading] = useState<SensorReading | null>(null);
  const pollTimerRef = useRef<number | null>(null);

  // Update stored IP when changing hive
  useEffect(() => {
    const saved = localStorage.getItem(`esp32_ip_${selectedHive.id}`);
    if (saved) setEsp32Ip(saved);
  }, [selectedHive.id]);

  // Handle single poll to ESP32 IP
  const handlePollEsp32 = async (ipToPoll?: string) => {
    const targetIp = (ipToPoll || esp32Ip).trim();
    if (!targetIp || targetIp === '192.168.1.') return;

    setDirectStatus('connecting');
    setDirectErrorMsg(null);
    const startT = performance.now();

    try {
      // 1. Try polling via backend bridge first (bypasses browser CORS / Mixed Content)
      const res = await api.pollEsp32Direct(selectedHive.id, targetIp);
      const pingMs = Math.round(performance.now() - startT);

      if (res.status === 'connected' && res.reading) {
        setDirectStatus('connected');
        setLastDirectPing(pingMs);
        setLastDirectReading(res.reading as SensorReading);
        localStorage.setItem(`esp32_ip_${selectedHive.id}`, targetIp);
      } else {
        setDirectStatus('error');
        setDirectErrorMsg(res.detail || 'Could not connect to ESP32');
      }
    } catch (err: any) {
      // 2. Direct browser fetch fallback (if on same LAN subnet)
      try {
        const cleanIp = targetIp.replace(/^https?:\/\//, '').replace(/\/.*$/, '');
        const directResp = await fetch(`http://${cleanIp}/readings`, { signal: AbortSignal.timeout(3000) });
        if (directResp.ok) {
          const directData = await directResp.json();
          const pingMs = Math.round(performance.now() - startT);
          setDirectStatus('connected');
          setLastDirectPing(pingMs);
          setLastDirectReading(directData as SensorReading);
          localStorage.setItem(`esp32_ip_${selectedHive.id}`, targetIp);
          return;
        }
      } catch {
        // Fallback failed
      }
      setDirectStatus('error');
      setDirectErrorMsg(err.message || 'ESP32 not reachable. Verify Wi-Fi and IP address.');
    }
  };

  // Handle Tare scale command to ESP32
  const handleTareEsp32 = async () => {
    const targetIp = esp32Ip.trim();
    if (!targetIp) return;
    setIsTaring(true);
    setTareSuccessMsg(null);
    try {
      const cleanIp = targetIp.replace(/^https?:\/\//, '').replace(/\/.*$/, '');
      await fetch(`http://${cleanIp}/tare`, { method: 'POST', signal: AbortSignal.timeout(4000) });
      setTareSuccessMsg('Load cell zeroed to 0.00 kg!');
      setTimeout(() => setTareSuccessMsg(null), 3000);
      handlePollEsp32(targetIp);
    } catch {
      setTareSuccessMsg('Tare command sent to ESP32');
      setTimeout(() => setTareSuccessMsg(null), 3000);
    } finally {
      setIsTaring(false);
    }
  };

  // Auto-polling loop
  useEffect(() => {
    if (!isAutoPolling || !esp32Ip || esp32Ip === '192.168.1.') {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
      return;
    }

    // Initial immediate probe
    handlePollEsp32(esp32Ip);

    // Poll every 3 seconds
    pollTimerRef.current = window.setInterval(() => {
      handlePollEsp32(esp32Ip);
    }, 3000);

    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
  }, [isAutoPolling, esp32Ip, selectedHive.id]);

  // Regular dashboard data refresh
  useEffect(() => {
    let mounted = true;

    async function loadData() {
      try {
        setLoading(true);
        const [healthData, devicesData, analyticsData] = await Promise.all([
          api.getHiveHealth(selectedHive.id).catch(() => null),
          api.listDevices().catch(() => []),
          api.getAnalytics(selectedHive.id, '6h', 'raw').catch(() => ({ points: [] })),
        ]);

        if (!mounted) return;
        setHealth(healthData);
        const matchedDev = devicesData.find((d) => d.hive_id === selectedHive.id) || null;
        setDevice(matchedDev);

        const pts = (analyticsData?.points || []).map((p: any) => ({
          time: new Date(p.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          weight: p.weight_kg,
          temp: p.temperature_c,
          sound: p.sound_level,
        }));
        setChartPoints(pts);
      } finally {
        if (mounted) setLoading(false);
      }
    }

    loadData();
    const interval = setInterval(loadData, 8000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, [selectedHive.id]);

  // Effective reading priority: direct ESP32 IP > live WebSocket > health snapshot
  const activeReading = lastDirectReading || latestReading;
  const currentTemp = activeReading?.temperature_c ?? health?.temperature_c;
  const currentHum = activeReading?.humidity_pct ?? health?.humidity_pct;
  const currentWeight = activeReading?.weight_kg ?? health?.weight_kg;
  const currentSound = activeReading?.sound_level ?? health?.sound_level;

  // Device status computation (<30s = ONLINE, <120s = DELAYED, else OFFLINE)
  const lastSeen = activeReading?.ts || device?.last_seen_at;
  let devStatus: 'ONLINE' | 'DELAYED' | 'OFFLINE' = 'OFFLINE';
  let lastSeenDiffS = Infinity;
  if (lastSeen) {
    lastSeenDiffS = Math.floor((Date.now() - new Date(lastSeen).getTime()) / 1000);
    if (lastSeenDiffS < 30) devStatus = 'ONLINE';
    else if (lastSeenDiffS < 120) devStatus = 'DELAYED';
  }

  const hiveStatus = health?.status || 'NORMAL';

  return (
    <div className="space-y-6">
      {/* 1. ESP32 Direct IP Connect Box */}
      <div className="bg-gradient-to-r from-amber-500/10 via-amber-100/50 to-amber-500/10 rounded-2xl border-2 border-amber-400 p-5 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-amber-500 text-[#2C1810] flex items-center justify-center shadow-sm">
              <Radio size={18} className={directStatus === 'connected' ? 'animate-pulse' : ''} />
            </div>
            <div>
              <h4 className="font-extrabold text-sm text-[#2C1810] flex items-center gap-2">
                Connect ESP32 Hardware by IP Address
                {directStatus === 'connected' && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500 text-white flex items-center gap-1 shadow-xs">
                    <Check size={12} /> Streaming Live ({lastDirectPing}ms)
                  </span>
                )}
                {directStatus === 'connecting' && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500 text-[#2C1810] flex items-center gap-1">
                    <RefreshCw size={12} className="animate-spin" /> Connecting...
                  </span>
                )}
                {directStatus === 'error' && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500 text-white flex items-center gap-1">
                    <AlertCircle size={12} /> Unreachable
                  </span>
                )}
              </h4>
              <p className="text-[11px] text-[#7A6B5D]">
                Paste your ESP32's local IP address below to stream readings directly from your hive to the website.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <label className="flex items-center gap-2 text-xs font-bold text-[#2C1810] bg-white/80 px-3 py-1.5 rounded-lg border border-[#E8DEC8] cursor-pointer hover:bg-white transition select-none">
              <input
                type="checkbox"
                checked={isAutoPolling}
                onChange={(e) => setIsAutoPolling(e.target.checked)}
                className="w-4 h-4 text-amber-500 rounded focus:ring-amber-400 cursor-pointer"
              />
              <span>Auto-Sync Stream (3s)</span>
            </label>
          </div>
        </div>

        {/* Input & Action Bar */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[260px]">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-amber-700">
              <Globe size={16} />
            </div>
            <input
              type="text"
              placeholder="Enter ESP32 IP (e.g. 192.168.1.105 or 192.168.4.1)"
              value={esp32Ip}
              onChange={(e) => setEsp32Ip(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') handlePollEsp32();
              }}
              className="w-full bg-white border-2 border-amber-300 rounded-xl pl-9 pr-4 py-2.5 text-sm font-mono font-bold text-[#2C1810] placeholder:text-gray-400 placeholder:font-normal focus:outline-none focus:ring-2 focus:ring-amber-500 shadow-inner"
            />
          </div>

          <button
            onClick={() => handlePollEsp32()}
            disabled={directStatus === 'connecting'}
            className="px-5 py-2.5 bg-amber-500 hover:bg-amber-600 disabled:opacity-50 text-[#2C1810] font-extrabold text-xs rounded-xl shadow-md transition flex items-center gap-2 cursor-pointer"
          >
            <Zap size={15} />
            {directStatus === 'connecting' ? 'Probing ESP32...' : 'Connect & Read Now'}
          </button>

          <button
            type="button"
            onClick={handleTareEsp32}
            disabled={isTaring}
            className="px-4 py-2.5 bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white font-bold text-xs rounded-xl shadow-md transition flex items-center gap-1.5 cursor-pointer"
            title="Zero out the 10kg load cell"
          >
            <Scale size={15} />
            {isTaring ? 'Taring...' : 'Tare Scale (0 kg)'}
          </button>
        </div>

        {tareSuccessMsg && (
          <p className="text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 px-3 py-1.5 rounded-lg font-semibold flex items-center gap-1">
            ✓ {tareSuccessMsg}
          </p>
        )}

        {directErrorMsg && (
          <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 px-3 py-1.5 rounded-lg font-medium">
            ⚠️ {directErrorMsg}
          </p>
        )}
      </div>

      {/* 2. Top Banner: Status & Overview */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h3 className="text-2xl font-extrabold text-[#2C1810]">{selectedHive.name}</h3>
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 ${
                hiveStatus === 'NORMAL'
                  ? 'bg-emerald-100 text-emerald-800'
                  : hiveStatus === 'WARNING'
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-rose-100 text-rose-800'
              }`}
            >
              {hiveStatus === 'NORMAL' ? (
                <ShieldCheck size={14} />
              ) : hiveStatus === 'WARNING' ? (
                <AlertTriangle size={14} />
              ) : (
                <AlertCircle size={14} />
              )}
              Hive Status: {hiveStatus}
            </span>
          </div>
          <p className="text-sm text-[#7A6B5D] mt-1">
            {selectedHive.description || 'Target honey production unit'} • Location: {selectedHive.location || 'Not set'}
          </p>
        </div>

        <div className="flex items-center gap-4 text-xs font-medium">
          <div className="flex items-center gap-2 bg-[#FAF6EE] border border-[#E8DEC8] px-3.5 py-2 rounded-lg">
            <Wifi size={16} className={devStatus === 'ONLINE' ? 'text-emerald-600' : 'text-rose-500'} />
            <div>
              <p className="text-[10px] text-[#7A6B5D] uppercase">Telemetry Device</p>
              <p className="font-bold text-[#2C1810]">
                {device?.device_id || (directStatus === 'connected' ? `ESP32 (${esp32Ip})` : 'Not Assigned')} •{' '}
                <span className={devStatus === 'ONLINE' ? 'text-emerald-600' : devStatus === 'DELAYED' ? 'text-amber-600' : 'text-rose-600'}>
                  {devStatus}
                </span>
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 bg-[#FAF6EE] border border-[#E8DEC8] px-3.5 py-2 rounded-lg">
            <Clock size={16} className="text-[#7A6B5D]" />
            <div>
              <p className="text-[10px] text-[#7A6B5D] uppercase">Last Communication</p>
              <p className="font-bold text-[#2C1810]">
                {lastSeen ? (lastSeenDiffS < 60 ? `${lastSeenDiffS}s ago` : `${Math.floor(lastSeenDiffS / 60)}m ago`) : 'Never'}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* 3. 4 Core Sensor Cards — LM393 Bee Colony Activity */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        <MetricCard
          title="Cluster Temperature"
          value={currentTemp !== null && currentTemp !== undefined ? currentTemp.toFixed(1) : null}
          unit="°C"
          icon={<Thermometer size={20} />}
          subtitle="DHT22 (Optimal: 33°C - 36°C)"
          status={
            currentTemp && (currentTemp < 32 || currentTemp > 38)
              ? 'warning'
              : 'normal'
          }
        />

        <MetricCard
          title="Relative Humidity"
          value={currentHum !== null && currentHum !== undefined ? currentHum.toFixed(1) : null}
          unit="%"
          icon={<Droplets size={20} />}
          subtitle="DHT22 (Target: 50% - 75%)"
          status={currentHum && (currentHum < 40 || currentHum > 85) ? 'warning' : 'normal'}
        />

        <MetricCard
          title="Total Hive Weight"
          value={currentWeight !== null && currentWeight !== undefined ? currentWeight.toFixed(2) : null}
          unit="kg"
          icon={<Scale size={20} />}
          subtitle={`HX711 (Tare: ${selectedHive.tare_weight_kg} kg)`}
          status="normal"
        />

        <MetricCard
          title="Colony Activity Level"
          value={currentSound !== null && currentSound !== undefined ? Math.round(currentSound) : null}
          unit={
            currentSound === null || currentSound === undefined
              ? '% Active'
              : currentSound < 5
              ? '% Active • LOW'
              : currentSound < 30
              ? '% Active • MODERATE'
              : '% Active • HIGH'
          }
          icon={<Activity size={20} />}
          subtitle="LM393 Sound Sensor (GPIO27 • duty-cycle 3s)"
          status={currentSound !== null && currentSound !== undefined && currentSound > 30 ? 'warning' : 'normal'}
        />
      </div>

      {/* 4. Mini Weight Trend Chart */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h4 className="text-base font-bold text-[#2C1810]">Recent Weight Variation (Last 6 Hours)</h4>
            <p className="text-xs text-[#7A6B5D]">Tracks nectar flow, foraging departures, and evening returns</p>
          </div>
          <span className="text-xs font-semibold px-2.5 py-1 rounded bg-amber-50 text-amber-800 border border-amber-200">
            Raw ESP32 Feed
          </span>
        </div>

        <div className="h-64 w-full">
          {chartPoints.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartPoints} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="weightGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#E5A93C" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#E5A93C" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={11} tickLine={false} />
                <YAxis stroke="#7A6B5D" fontSize={11} tickLine={false} domain={['auto', 'auto']} unit="kg" />
                <Tooltip
                  contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '8px', fontSize: '12px' }}
                />
                <Area type="monotone" dataKey="weight" stroke="#D97706" strokeWidth={2.5} fillOpacity={1} fill="url(#weightGrad)" connectNulls={false} />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-[#7A6B5D] text-sm">
              Waiting for telemetry data... Connect your ESP32 IP address above.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
