import React from 'react';
import {
  LayoutDashboard,
  Activity,
  TrendingUp,
  ShieldAlert,
  BarChart3,
  CalendarCheck,
  Cpu,
  Settings as SettingsIcon,
  LogOut,
} from 'lucide-react';

export type TabType =
  | 'dashboard'
  | 'live'
  | 'predictions'
  | 'health'
  | 'historical'
  | 'harvests'
  | 'devices'
  | 'settings';

interface SidebarProps {
  activeTab: TabType;
  setActiveTab: (tab: TabType) => void;
  onLogout: () => void;
  unreadAlertsCount: number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  setActiveTab,
  onLogout,
  unreadAlertsCount,
}) => {
  const navItems: { id: TabType; label: string; icon: React.ReactNode; badge?: number }[] = [
    { id: 'dashboard', label: 'Dashboard', icon: <LayoutDashboard size={20} /> },
    { id: 'live', label: 'Live Monitoring', icon: <Activity size={20} /> },
    { id: 'predictions', label: 'AI Yield Prediction', icon: <TrendingUp size={20} /> },
    {
      id: 'health',
      label: 'Hive Health',
      icon: <ShieldAlert size={20} />,
      badge: unreadAlertsCount > 0 ? unreadAlertsCount : undefined,
    },
    { id: 'historical', label: 'Analytics & History', icon: <BarChart3 size={20} /> },
    { id: 'harvests', label: 'Harvest Records', icon: <CalendarCheck size={20} /> },
    { id: 'devices', label: 'Device Management', icon: <Cpu size={20} /> },
    { id: 'settings', label: 'Settings', icon: <SettingsIcon size={20} /> },
  ];

  return (
    <aside className="w-64 bg-[#3D2817] text-[#FAF6EE] flex flex-col justify-between h-screen fixed left-0 top-0 select-none shadow-xl z-20">
      <div>
        {/* Brand */}
        <div className="p-6 border-b border-[#523722] flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-amber-500/20 border border-amber-500/40 flex items-center justify-center text-2xl shadow-inner">
            🍯
          </div>
          <div>
            <h1 className="font-bold text-lg text-amber-400 tracking-wider">HONEY CHAIN</h1>
            <p className="text-xs text-amber-200/70">AI-IoT Apiary Intelligence</p>
          </div>
        </div>

        {/* Navigation items */}
        <nav className="p-3 space-y-1">
          {navItems.map((item) => {
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-amber-500 text-[#2C1810] font-semibold shadow-md'
                    : 'text-[#FAF6EE]/80 hover:bg-[#523722] hover:text-amber-300'
                }`}
              >
                <div className="flex items-center gap-3">
                  <span className={isActive ? 'text-[#2C1810]' : 'text-amber-400'}>{item.icon}</span>
                  <span>{item.label}</span>
                </div>
                {item.badge !== undefined && (
                  <span className="bg-rose-500 text-white text-xs px-2 py-0.5 rounded-full font-bold">
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer / Logout */}
      <div className="p-4 border-t border-[#523722]">
        <button
          onClick={onLogout}
          className="w-full flex items-center gap-3 px-3 py-2 text-sm text-amber-200/70 hover:text-amber-400 hover:bg-[#523722] rounded-lg transition"
        >
          <LogOut size={18} />
          <span>Sign Out</span>
        </button>
      </div>
    </aside>
  );
};
