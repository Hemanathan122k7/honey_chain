import React, { useEffect, useState } from 'react';
import { Hive, Notification, HiveMonitoringRecord } from '../../types';
import { api } from '../../api/client';
import { ShieldCheck, AlertTriangle, AlertCircle, Check, Eye, Filter } from 'lucide-react';

interface HiveHealthProps {
  selectedHive: Hive;
}

export const HiveHealth: React.FC<HiveHealthProps> = ({ selectedHive }) => {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [healthRecord, setHealthRecord] = useState<HiveMonitoringRecord | null>(null);
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'ACTIVE' | 'RESOLVED'>('ALL');
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    try {
      setLoading(true);
      const [notifs, health] = await Promise.all([
        api.listNotifications(selectedHive.id),
        api.getHiveHealth(selectedHive.id).catch(() => null),
      ]);
      setNotifications(notifs);
      setHealthRecord(health);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedHive.id]);

  const handleUpdateStatus = async (id: number, nextStatus: 'ACKNOWLEDGED' | 'RESOLVED') => {
    try {
      await api.updateNotification(id, nextStatus);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, status: nextStatus } : n))
      );
    } catch (err) {
      console.error(err);
    }
  };

  const filteredNotifs = notifications.filter((n) => {
    if (statusFilter === 'ALL') return true;
    return n.status === statusFilter;
  });

  const activeCount = notifications.filter((n) => n.status === 'ACTIVE').length;

  return (
    <div className="space-y-6">
      {/* Overview status box */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h3 className="text-xl font-bold text-[#2C1810]">Hive Health Engine Diagnostics</h3>
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                healthRecord?.status === 'NORMAL'
                  ? 'bg-emerald-100 text-emerald-800'
                  : healthRecord?.status === 'WARNING'
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-rose-100 text-rose-800'
              }`}
            >
              {healthRecord?.status || 'NORMAL'}
            </span>
          </div>
          <p className="text-xs text-[#7A6B5D] mt-1">
            Rule-based explainable sentinel with cooldown protection. Non-invasive monitoring recommendations.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {(['ALL', 'ACTIVE', 'RESOLVED'] as const).map((filter) => (
            <button
              key={filter}
              onClick={() => setStatusFilter(filter)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                statusFilter === filter
                  ? 'bg-amber-500 text-[#2C1810]'
                  : 'bg-[#FAF6EE] border border-[#E8DEC8] text-[#7A6B5D] hover:text-[#2C1810]'
              }`}
            >
              {filter === 'ACTIVE' ? `Active (${activeCount})` : filter}
            </button>
          ))}
        </div>
      </div>

      {/* Notifications list */}
      <div className="space-y-3">
        {filteredNotifs.length > 0 ? (
          filteredNotifs.map((notif) => {
            const isCritical = notif.severity === 'CRITICAL';
            const isWarning = notif.severity === 'WARNING';
            const isResolved = notif.status === 'RESOLVED';

            return (
              <div
                key={notif.id}
                className={`bg-white rounded-xl border p-5 transition shadow-sm ${
                  isResolved
                    ? 'opacity-60 border-gray-200'
                    : isCritical
                    ? 'border-rose-400 bg-rose-50/20'
                    : isWarning
                    ? 'border-amber-400 bg-amber-50/20'
                    : 'border-blue-300'
                }`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-start gap-3">
                    <div
                      className={`p-2 rounded-lg mt-0.5 ${
                        isCritical
                          ? 'bg-rose-100 text-rose-700'
                          : isWarning
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-blue-100 text-blue-700'
                      }`}
                    >
                      {isCritical ? <AlertCircle size={20} /> : <AlertTriangle size={20} />}
                    </div>

                    <div>
                      <div className="flex items-center gap-2">
                        <h4 className="text-base font-bold text-[#2C1810]">{notif.title}</h4>
                        <span
                          className={`text-[10px] uppercase font-bold px-2 py-0.5 rounded ${
                            isCritical
                              ? 'bg-rose-200 text-rose-900'
                              : isWarning
                              ? 'bg-amber-200 text-amber-900'
                              : 'bg-blue-200 text-blue-900'
                          }`}
                        >
                          {notif.severity}
                        </span>
                        <span className="text-xs text-[#7A6B5D]">
                          • {new Date(notif.created_at).toLocaleString()}
                        </span>
                      </div>

                      <p className="text-xs text-[#2C1810] mt-1 font-medium">{notif.message}</p>

                      {notif.recommended_action && (
                        <div className="mt-3 p-3 rounded-lg bg-[#FAF6EE] border border-[#E8DEC8] text-xs">
                          <span className="font-bold text-[#2C1810]">Recommended Beekeeper Action: </span>
                          <span className="text-[#7A6B5D]">{notif.recommended_action}</span>
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {notif.status === 'ACTIVE' && (
                      <>
                        <button
                          onClick={() => handleUpdateStatus(notif.id, 'ACKNOWLEDGED')}
                          className="px-3 py-1.5 rounded bg-gray-100 hover:bg-gray-200 text-[#2C1810] text-xs font-semibold transition"
                        >
                          Acknowledge
                        </button>
                        <button
                          onClick={() => handleUpdateStatus(notif.id, 'RESOLVED')}
                          className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition flex items-center gap-1"
                        >
                          <Check size={14} /> Resolve
                        </button>
                      </>
                    )}

                    {notif.status === 'ACKNOWLEDGED' && (
                      <button
                        onClick={() => handleUpdateStatus(notif.id, 'RESOLVED')}
                        className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition flex items-center gap-1"
                      >
                        <Check size={14} /> Mark Resolved
                      </button>
                    )}

                    {notif.status === 'RESOLVED' && (
                      <span className="text-xs font-semibold text-emerald-700 px-2 py-1 bg-emerald-50 rounded">
                        Resolved
                      </span>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        ) : (
          <div className="bg-white rounded-xl border border-[#E8DEC8] p-12 text-center shadow-sm">
            <ShieldCheck size={40} className="mx-auto text-emerald-600 mb-3" />
            <h4 className="text-base font-bold text-[#2C1810]">All Healthy</h4>
            <p className="text-xs text-[#7A6B5D] mt-1">
              No anomalies detected for {selectedHive.name}. Temperature, humidity, weight, and colony activity baselines are stable.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
