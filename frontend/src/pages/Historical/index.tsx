import React, { useEffect, useState } from 'react';
import { Hive } from '../../types';
import { api } from '../../api/client';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, Legend, CartesianGrid } from 'recharts';
import { Download, Calendar, BarChart2, Filter } from 'lucide-react';

interface HistoricalProps {
  selectedHive: Hive;
}

export const HistoricalAnalytics: React.FC<HistoricalProps> = ({ selectedHive }) => {
  const [range, setRange] = useState<'1h' | '6h' | '24h' | '7d' | '30d'>('24h');
  const [resolution, setResolution] = useState<'auto' | 'raw' | '1min' | '1hour'>('auto');
  const [dataPoints, setDataPoints] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let mounted = true;
    async function fetchHistory() {
      try {
        setLoading(true);
        const resResolution = resolution === 'auto' ? undefined : resolution;
        const res = await api.getAnalytics(selectedHive.id, range, resResolution);
        if (!mounted) return;
        const formatted = (res?.points || []).map((p: any) => ({
          time: new Date(p.ts).toLocaleString([], {
            month: 'numeric',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
          }),
          temperature: p.temperature_c,
          humidity: p.humidity_pct,
          weight: p.weight_kg,
          netHoney: p.net_honey_kg,
          sound: p.sound_level,
        }));
        setDataPoints(formatted);
      } catch (err) {
        console.error(err);
      } finally {
        if (mounted) setLoading(false);
      }
    }

    fetchHistory();
    return () => {
      mounted = false;
    };
  }, [selectedHive.id, range, resolution]);

  return (
    <div className="space-y-6">
      {/* Top Controls */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-xl font-bold text-[#2C1810]">Historical Analytics & Rollups</h3>
          <p className="text-xs text-[#7A6B5D] mt-1">
            Aggregated rollup tables (1-min & 1-hour) queried automatically for ranges &gt; 24h
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Time range buttons */}
          <div className="flex items-center bg-[#FAF6EE] p-1 rounded-lg border border-[#E8DEC8]">
            {(['1h', '6h', '24h', '7d', '30d'] as const).map((r) => (
              <button
                key={r}
                onClick={() => setRange(r)}
                className={`px-3 py-1 rounded-md text-xs font-semibold transition ${
                  range === r ? 'bg-amber-500 text-[#2C1810] shadow-sm' : 'text-[#7A6B5D] hover:text-[#2C1810]'
                }`}
              >
                {r.toUpperCase()}
              </button>
            ))}
          </div>

          {/* Export CSV button */}
          <a
            href={api.getExportUrl(selectedHive.id)}
            target="_blank"
            rel="noopener noreferrer"
            className="px-3.5 py-1.5 bg-white border border-[#E8DEC8] hover:bg-amber-50 text-[#2C1810] text-xs font-semibold rounded-lg transition flex items-center gap-2 shadow-sm"
          >
            <Download size={14} /> Export CSV Report
          </a>
        </div>
      </div>

      {/* Chart 1: Weight & Net Honey */}
      <div className="bg-white p-6 rounded-xl border border-[#E8DEC8] shadow-sm">
        <h4 className="text-base font-bold text-[#2C1810] mb-1">Total Weight vs Net Honey Estimate</h4>
        <p className="text-xs text-[#7A6B5D] mb-4">
          Shows biological colony weight baseline subtracted from total load cell reading
        </p>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={dataPoints}>
              <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
              <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} tickLine={false} />
              <YAxis stroke="#7A6B5D" fontSize={10} tickLine={false} domain={['auto', 'auto']} unit="kg" />
              <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '8px' }} />
              <Legend />
              <Line type="monotone" name="Total Weight (kg)" dataKey="weight" stroke="#D97706" strokeWidth={2} dot={false} />
              <Line type="monotone" name="Net Honey (kg)" dataKey="netHoney" stroke="#10B981" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Chart 2: Climate & Acoustics */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-6 rounded-xl border border-[#E8DEC8] shadow-sm">
          <h4 className="text-sm font-bold text-[#2C1810] mb-1">Temperature & Humidity Trends</h4>
          <p className="text-xs text-[#7A6B5D] mb-4">Thermoregulation efficiency vs ambient moisture</p>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dataPoints}>
                <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} />
                <YAxis yAxisId="left" stroke="#DC2626" fontSize={10} unit="°C" />
                <YAxis yAxisId="right" orientation="right" stroke="#2563EB" fontSize={10} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '8px' }} />
                <Legend />
                <Line yAxisId="left" type="monotone" name="Temperature (°C)" dataKey="temperature" stroke="#DC2626" dot={false} strokeWidth={1.8} />
                <Line yAxisId="right" type="monotone" name="Humidity (%)" dataKey="humidity" stroke="#2563EB" dot={false} strokeWidth={1.8} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-6 rounded-xl border border-[#E8DEC8] shadow-sm">
          <h4 className="text-sm font-bold text-[#2C1810] mb-1">Bee Colony Activity Profile (LM393)</h4>
          <p className="text-xs text-[#7A6B5D] mb-4">Colony motion, fanning & vibration index measured over time</p>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dataPoints}>
                <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
                <XAxis dataKey="time" stroke="#7A6B5D" fontSize={10} />
                <YAxis stroke="#7C3AED" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '8px' }} />
                <Legend />
                <Line type="monotone" name="Colony Activity Index" dataKey="sound" stroke="#7C3AED" dot={false} strokeWidth={1.8} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
