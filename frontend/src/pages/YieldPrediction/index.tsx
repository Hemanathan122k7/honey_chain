import React, { useEffect, useState } from 'react';
import { Hive, YieldPrediction } from '../../types';
import { api } from '../../api/client';
import { TrendingUp, Calendar, Sparkles, CheckCircle2, AlertCircle, RefreshCw, Info } from 'lucide-react';
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';

interface YieldPredictionProps {
  selectedHive: Hive;
}

export const YieldPredictionPage: React.FC<YieldPredictionProps> = ({ selectedHive }) => {
  const [prediction, setPrediction] = useState<YieldPrediction | null>(null);
  const [loading, setLoading] = useState(true);
  const [triggering, setTriggering] = useState(false);

  useEffect(() => {
    let mounted = true;
    async function load() {
      try {
        setLoading(true);
        const data = await api.getPrediction(selectedHive.id);
        if (mounted) setPrediction(data);
      } catch (err) {
        console.error(err);
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, [selectedHive.id]);

  const handleRetrain = async () => {
    try {
      setTriggering(true);
      const res = await api.triggerPrediction(selectedHive.id);
      setPrediction(res);
    } catch (err) {
      console.error(err);
    } finally {
      setTriggering(false);
    }
  };

  const isTrained = prediction?.tier === 'TRAINED';

  // Projection mock curve based on prediction metrics
  const projectionPoints = [];
  const currentEst = prediction?.estimated_honey_kg || 0;
  const dailyG = prediction?.daily_growth_kg || 0.1;
  for (let i = 0; i <= 21; i += 3) {
    const d = new Date();
    d.setDate(d.getDate() + i);
    projectionPoints.push({
      day: `+${i}d`,
      projectedHoney: Number((currentEst + dailyG * i).toFixed(2)),
      targetYield: selectedHive.target_honey_yield_kg,
    });
  }

  return (
    <div className="space-y-6">
      {/* Header Banner & Model Badge */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h3 className="text-xl font-bold text-[#2C1810]">Yield & Harvest Date Forecast</h3>
            {isTrained ? (
              <span className="px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-emerald-100 text-emerald-800 border border-emerald-300 flex items-center gap-1.5">
                <Sparkles size={14} /> Trained ML Model ({prediction?.model_version || 'v1.0'})
              </span>
            ) : (
              <span className="px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-amber-100 text-amber-900 border border-amber-300 flex items-center gap-1.5">
                <Info size={14} /> Preliminary Estimate (Linear Extrapolation)
              </span>
            )}
          </div>
          <p className="text-xs text-[#7A6B5D] mt-1">
            {isTrained
              ? `Trained on ${prediction?.training_set_size || 0} days with time-series CV. MAE: ${prediction?.mae ?? 'N/A'} kg`
              : 'Data collection in progress (< 14 days or no harvest records). Transparent trend projection.'}
          </p>
        </div>

        <button
          onClick={handleRetrain}
          disabled={triggering}
          className="px-4 py-2 bg-amber-500 hover:bg-amber-600 disabled:opacity-50 text-[#2C1810] font-bold text-xs rounded-lg transition flex items-center gap-2 shadow-sm"
        >
          <RefreshCw size={14} className={triggering ? 'animate-spin' : ''} />
          {triggering ? 'Evaluating...' : 'Recalculate Forecast'}
        </button>
      </div>

      {/* 4 Forecast Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <p className="text-xs uppercase font-bold text-[#7A6B5D]">Net Honey Accumulated</p>
          <div className="flex items-baseline gap-1 mt-2">
            <span className="text-3xl font-extrabold text-amber-600">
              {prediction?.estimated_honey_kg != null ? prediction.estimated_honey_kg.toFixed(2) : '0.00'}
            </span>
            <span className="text-sm font-semibold text-[#7A6B5D]">kg</span>
          </div>
          <p className="text-[11px] text-[#7A6B5D] mt-2">
            Target: {selectedHive.target_honey_yield_kg} kg
          </p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <p className="text-xs uppercase font-bold text-[#7A6B5D]">Harvest Readiness</p>
          <div className="flex items-baseline gap-1 mt-2">
            <span className="text-3xl font-extrabold text-[#2C1810]">
              {prediction?.readiness_pct != null ? `${prediction.readiness_pct}%` : '0%'}
            </span>
          </div>
          <div className="w-full bg-gray-200 h-2 rounded-full mt-3 overflow-hidden">
            <div
              className="bg-amber-500 h-full rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, Math.max(0, prediction?.readiness_pct || 0))}%` }}
            ></div>
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <p className="text-xs uppercase font-bold text-[#7A6B5D]">Expected Harvest Window</p>
          <div className="flex items-center gap-2 mt-2">
            <Calendar size={22} className="text-amber-700" />
            <span className="text-xl font-extrabold text-[#2C1810]">
              {prediction?.expected_harvest_date ? prediction.expected_harvest_date : 'Calculating...'}
            </span>
          </div>
          <p className="text-[11px] text-[#7A6B5D] mt-2">
            Based on {prediction?.daily_growth_kg != null ? `+${prediction.daily_growth_kg} kg/day` : 'current rate'}
          </p>
        </div>

        <div className="bg-white p-5 rounded-xl border border-[#E8DEC8] shadow-sm">
          <p className="text-xs uppercase font-bold text-[#7A6B5D]">Confidence Score</p>
          <div className="flex items-baseline gap-1 mt-2">
            <span className="text-3xl font-extrabold text-amber-700">
              {prediction?.confidence_score != null ? `${Math.round(prediction.confidence_score * 100)}%` : '5%'}
            </span>
          </div>
          <p className="text-[11px] text-[#7A6B5D] mt-2 line-clamp-1" title={prediction?.confidence_reason || ''}>
            {prediction?.confidence_reason || 'Preliminary confidence'}
          </p>
        </div>
      </div>

      {/* Growth Projection Chart */}
      <div className="bg-white p-6 rounded-xl border border-[#E8DEC8] shadow-sm">
        <h4 className="text-base font-bold text-[#2C1810] mb-2">Honey Yield Accumulation Projection</h4>
        <p className="text-xs text-[#7A6B5D] mb-4">
          Smoothed net honey trajectory projected towards harvest capacity ({selectedHive.target_honey_yield_kg} kg)
        </p>

        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={projectionPoints}>
              <CartesianGrid strokeDasharray="3 3" stroke="#F0E9DB" />
              <XAxis dataKey="day" stroke="#7A6B5D" fontSize={11} />
              <YAxis stroke="#7A6B5D" fontSize={11} unit="kg" />
              <Tooltip contentStyle={{ backgroundColor: '#FAF6EE', borderColor: '#E8DEC8', borderRadius: '8px' }} />
              <Area type="monotone" dataKey="projectedHoney" stroke="#D97706" strokeWidth={2.5} fill="#FDE68A" fillOpacity={0.6} />
              <Area type="monotone" dataKey="targetYield" stroke="#9CA3AF" strokeDasharray="4 4" strokeWidth={1.5} fillOpacity={0} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Assumptions & Formula Transparency */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-[#FAF6EE] p-6 rounded-xl border border-[#E8DEC8]">
          <h4 className="font-bold text-sm text-[#2C1810] flex items-center gap-2 mb-3">
            <Info size={16} className="text-amber-700" />
            Core Calculation Formula
          </h4>
          <div className="bg-white p-3 rounded-lg border border-[#E8DEC8] font-mono text-xs text-[#2C1810] mb-3">
            Net Honey = Total Weight - Tare ({selectedHive.tare_weight_kg}kg) - Bee Mass ({selectedHive.bee_brood_baseline_kg}kg)
          </div>
          <p className="text-xs text-[#7A6B5D] leading-relaxed">
            The load cell measures total hardware and colony mass. HoneyChain isolates consumable honey by removing structural tare and biological colony weight, and filters out daily foraging fluctuations.
          </p>
        </div>

        <div className="bg-[#FAF6EE] p-6 rounded-xl border border-[#E8DEC8]">
          <h4 className="font-bold text-sm text-[#2C1810] flex items-center gap-2 mb-3">
            <CheckCircle2 size={16} className="text-emerald-700" />
            Beekeeper Guidance & Recommendations
          </h4>
          <ul className="space-y-2">
            {(prediction?.recommendations || [
              'Continue periodic checks as honey supers fill.',
              'Ensure load cell calibration is verified before honey flow peak.',
            ]).map((rec, i) => (
              <li key={i} className="text-xs text-[#2C1810] flex items-start gap-2">
                <span className="text-amber-600 font-bold">•</span>
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
