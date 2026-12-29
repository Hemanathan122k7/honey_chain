import React, { useEffect, useState } from 'react';
import { Hive, SensorReading } from '../../types';
import { api } from '../../api/client';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid } from 'recharts';
import { ArrowUpRight, ArrowDownRight, Minus, VolumeX, AlertTriangle, Activity } from 'lucide-react';

interface LiveMonitoringProps {
  selectedHive: Hive;
  latestReading: SensorReading | null;
}

export const LiveMonitoring: React.FC<LiveMonitoringProps> = ({ selectedHive, latestReading }) => {
  const [readings, setReadings] = useState<any[]>([]);

  useEffect(() => {
    let mounted = true;
    async function loadData() {
      try {
        const res = await api.getAnalytics(selectedHive.id, '1h', 'raw');
        if (!mounted) return;
        const pts = (res?.points || []).map((p: any) => ({
          time: new Date(p.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
          rawTs: p.ts,
          temperature: p.temperature_c,
          humidity: p.humidity_pct,
          weight: p.weight_kg,
          sound: p.sound_level,
        }));
        setReadings(pts);
      } catch (e) {
        console.error(e);
      }
    }

    loadData();
    const interval = setInterval(loadData, 5000);
    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, [selectedHive.id]);

  // Append new live reading
  useEffect(() => {
    if (!latestReading) return;
    setReadings((prev) => {
      const timeStr = new Date(latestReading.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
      if (prev.length > 0 && prev[prev.length - 1].rawTs === latestReading.ts) {
        return prev;
      }
      const next = [
        ...prev,
        {
          time: timeStr,
          rawTs: latestReading.ts,
          temperature: latestReading.temperature_c,
          humidity: latestReading.humidity_pct,
          weight: latestReading.weight_kg,
          sound: latestReading.sound_level,
        },
      ];
      return next.slice(-60); // keep last 60 points
    });
  }, [latestReading]);

  // Compute weight delta over available window
  let weightDelta = 0;
  if (readings.length >= 2) {
    const firstW = readings[0].weight;
    const lastW = readings[readings.length - 1].weight;
    if (firstW != null && lastW != null) {
      weightDelta = Number((lastW - firstW).toFixed(3));
    }
  }

  const latestSound = readings.length > 0 ? readings[readings.length - 1].sound : null;
  const soundCategory =
    latestSound == null ? 'N/A' : latestSound < 5 ? 'LOW' : latestSound < 30 ? 'MODERATE' : 'HIGH';
  const isAbnormalSound = latestSound != null && latestSound >= 30;

  return (
    <div className="space-y-6">
      {/* Top Banner metrics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs uppercase font-bold text-[#7A6B5D]">Weight Trend (1h Window)</p>
            <div className="flex items-center gap-2 mt-1">
              <span className="text-2xl font-extrabold text-[#2C1810]">
                {weightDelta > 0 ? `+${weightDelta}` : weightDelta} kg
              </span>
              {weightDelta > 0 ? (
                <span className="p-1 rounded bg-emerald-100 text-emerald-800">
                  <ArrowUpRight size={18} />
                </span>
              ) : weightDelta < 0 ? (
                <span className="p-1 rounded bg-rose-100 text-rose-800">
                  <ArrowDownRight size={18} />
                </span>
              ) : (
                <span className="p-1 rounded bg-gray-100 text-gray-700">
                  <Minus size={18} />
                </span>
              )}
            </div>
          </div>
          <span className="text-xs text-[#7A6B5D]">
            {weightDelta > 0 ? 'Nectar gain' : weightDelta < 0 ? 'Bees out foraging' : 'Stable'}
          </span>
        </div>

        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs uppercase font-bold text-[#7A6B5D]">Colony Activity Sentinel</p>
            <div className="flex items-center gap-2 mt-1">
              <span className="text-2xl font-extrabold text-[#2C1810]">
                {latestSound != null ? Math.round(latestSound) : 'N/A'}
              </span>
              <span className="text-xs font-semibold text-[#7A6B5D]">% Active</span>
            </div>
          </div>
          {isAbnormalSound ? (
            <span className="px-2.5 py-1 bg-rose-100 text-rose-800 font-bold text-xs rounded-full flex items-center gap-1">
              <AlertTriangle size={14} /> HIGH Activity
            </span>
          ) : soundCategory === 'MODERATE' ? (
            <span className="px-2.5 py-1 bg-amber-100 text-amber-800 font-bold text-xs rounded-full">
              MODERATE Activity
            </span>
          ) : (
            <span className="px-2.5 py-1 bg-emerald-100 text-emerald-800 font-bold text-xs rounded-full">
              LOW Activity
            </span>
          )}
        </div>

        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] flex items-center justify-between shadow-sm">
          <div>
            <p className="text-xs uppercase font-bold text-[#7A6B5D]">Sampling Stream</p>
            <div className="flex items-center gap-2 mt-1">
              <Activity size={20} className="text-amber-600 animate-pulse" />
              <span className="text-lg font-bold text-[#2C1810]">5s Telemetry Rate</span>
            </div>
          </div>
          <span className="text-xs text-[#7A6B5D]">Watchdog active</span>
        </div>
      </div>

      {/* Live Charts 2x2 Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Weight Live Chart */}
        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <h4 className="text-sm font-bold text-[#2C1810] mb-3 flex items-center justify-between">
            <span>Total Hive Weight (kg)</span>
            <span className="text-xs font-normal text-[#7A6B5D]">HX711 Load Cell</span>
          </h4>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={readings}>
                <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} tickLine={false} />
                <YAxis stroke="#7A6B5D" fontSize={10} tickLine={false} domain={['auto', 'auto']} />
                <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '6px', fontSize: '11px' }} />
                <Line type="monotone" dataKey="weight" stroke="#D97706" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Temperature Live Chart */}
        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <h4 className="text-sm font-bold text-[#2C1810] mb-3 flex items-center justify-between">
            <span>Cluster Temperature (°C)</span>
            <span className="text-xs font-normal text-[#7A6B5D]">DHT22 Sensor</span>
          </h4>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={readings}>
                <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} tickLine={false} />
                <YAxis stroke="#7A6B5D" fontSize={10} tickLine={false} domain={['auto', 'auto']} />
                <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '6px', fontSize: '11px' }} />
                <Line type="monotone" dataKey="temperature" stroke="#DC2626" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Humidity Live Chart */}
        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <h4 className="text-sm font-bold text-[#2C1810] mb-3 flex items-center justify-between">
            <span>Relative Humidity (%)</span>
            <span className="text-xs font-normal text-[#7A6B5D]">DHT22 Sensor</span>
          </h4>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={readings}>
                <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} tickLine={false} />
                <YAxis stroke="#7A6B5D" fontSize={10} tickLine={false} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '6px', fontSize: '11px' }} />
                <Line type="monotone" dataKey="humidity" stroke="#2563EB" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Colony Activity Live Chart */}
        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <h4 className="text-sm font-bold text-[#2C1810] mb-3 flex items-center justify-between">
            <span>Bee Colony Activity Level</span>
            <span className="text-xs font-normal text-[#7A6B5D]">LM393 Digital Sound Sensor (GPIO27 • % Active / 3s)</span>
          </h4>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={readings}>
                <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} tickLine={false} />
                <YAxis stroke="#7A6B5D" fontSize={10} tickLine={false} domain={['auto', 'auto']} />
                <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '6px', fontSize: '11px' }} />
                <Line type="monotone" dataKey="sound" stroke="#7C3AED" strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
