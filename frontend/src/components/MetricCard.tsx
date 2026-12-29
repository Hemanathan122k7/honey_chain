import React from 'react';

interface MetricCardProps {
  title: string;
  value: string | number | null | undefined;
  unit?: string;
  icon: React.ReactNode;
  subtitle?: string;
  status?: 'normal' | 'warning' | 'critical' | 'neutral';
  trend?: {
    value: string;
    isPositive: boolean;
  };
}

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  unit,
  icon,
  subtitle,
  status = 'neutral',
  trend,
}) => {
  const isMissing = value === null || value === undefined || (typeof value === 'number' && isNaN(value));

  const statusBorder = {
    normal: 'border-[#E8DEC8] hover:border-amber-400',
    warning: 'border-amber-400 bg-amber-50/50',
    critical: 'border-rose-400 bg-rose-50/50',
    neutral: 'border-[#E8DEC8]',
  }[status];

  return (
    <div
      className={`bg-white rounded-xl border p-5 transition-all shadow-sm flex flex-col justify-between ${statusBorder}`}
    >
      <div className="flex items-start justify-between">
        <p className="text-xs font-semibold uppercase tracking-wider text-[#7A6B5D]">{title}</p>
        <div className="p-2 rounded-lg bg-amber-50 text-amber-700 border border-amber-200/60">{icon}</div>
      </div>

      <div className="my-2">
        {isMissing ? (
          <div className="flex items-baseline gap-2">
            <span className="text-xl font-bold text-gray-400">No Data</span>
            <span className="text-xs text-amber-600 bg-amber-100/60 px-1.5 py-0.5 rounded">Sensor null</span>
          </div>
        ) : (
          <div className="flex items-baseline gap-1.5">
            <span className="text-3xl font-extrabold text-[#2C1810] tracking-tight">{value}</span>
            {unit && <span className="text-sm font-semibold text-[#7A6B5D]">{unit}</span>}
          </div>
        )}
      </div>

      <div className="flex items-center justify-between text-xs text-[#7A6B5D]">
        <span>{subtitle || 'Live stream'}</span>
        {trend && (
          <span
            className={`font-semibold flex items-center gap-0.5 ${
              trend.isPositive ? 'text-emerald-600' : 'text-rose-600'
            }`}
          >
            {trend.isPositive ? '↑' : '↓'} {trend.value}
          </span>
        )}
      </div>
    </div>
  );
};
