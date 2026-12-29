import React, { useEffect, useState } from 'react';
import { api } from './api/client';
import { Hive, User, SensorReading, Notification } from './types';
import { useHiveWebSocket } from './hooks/useHiveWebSocket';
import { Sidebar, TabType } from './components/Sidebar';
import { Header } from './components/Header';

import { Dashboard } from './pages/Dashboard';
import { LiveMonitoring } from './pages/LiveMonitoring';
import { YieldPredictionPage } from './pages/YieldPrediction';
import { HiveHealth } from './pages/HiveHealth';
import { HistoricalAnalytics } from './pages/Historical';
import { HarvestRecordsPage } from './pages/HarvestRecords';
import { DeviceManagement } from './pages/DeviceManagement';
import { SettingsPage } from './pages/Settings';

export function App() {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [hives, setHives] = useState<Hive[]>([]);
  const [selectedHive, setSelectedHive] = useState<Hive | null>(null);
  const [activeTab, setActiveTab] = useState<TabType>('dashboard');
  const [latestReading, setLatestReading] = useState<SensorReading | null>(null);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loginEmail, setLoginEmail] = useState('beekeeper@honeychain.com');
  const [loginPassword, setLoginPassword] = useState('Bees1234!');
  const [loginError, setLoginError] = useState('');
  const [loading, setLoading] = useState(true);

  // WebSocket hook for live hive push updates
  const { isConnected, isReconnecting, lastMessage } = useHiveWebSocket(selectedHive?.id || null);

  // Handle incoming WS messages
  useEffect(() => {
    if (!lastMessage) return;
    if (lastMessage.type === 'reading' && lastMessage.reading) {
      setLatestReading(lastMessage.reading);
    } else if (lastMessage.type === 'status_change') {
      // Reload notifications if new alert
      if (selectedHive) {
        api.listNotifications(selectedHive.id).then(setNotifications).catch(() => {});
      }
    }
  }, [lastMessage, selectedHive]);

  // Initial Auth check
  useEffect(() => {
    async function initAuth() {
      try {
        if (api.getToken()) {
          const user = await api.getMe();
          setCurrentUser(user);
          await loadHives();
        } else {
          // Attempt automatic login with demo credentials for instant local developer experience
          try {
            await api.login('beekeeper@honeychain.com', 'Bees1234!');
            const user = await api.getMe();
            setCurrentUser(user);
            await loadHives();
          } catch {
            // Leave on login form
          }
        }
      } catch {
        api.setToken(null);
      } finally {
        setLoading(false);
      }
    }
    initAuth();
  }, []);

  const loadHives = async () => {
    const data = await api.listHives();
    setHives(data);
    if (data.length > 0 && !selectedHive) {
      setSelectedHive(data[0]);
    }
  };

  // Load unread notifications
  useEffect(() => {
    if (!selectedHive) return;
    api.listNotifications(selectedHive.id).then(setNotifications).catch(() => {});
  }, [selectedHive]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError('');
    try {
      await api.login(loginEmail, loginPassword);
      const user = await api.getMe();
      setCurrentUser(user);
      await loadHives();
    } catch (err: any) {
      setLoginError(err.message || 'Invalid credentials');
    }
  };

  const handleLogout = () => {
    api.setToken(null);
    setCurrentUser(null);
    setHives([]);
    setSelectedHive(null);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#FAF6EE] flex items-center justify-center">
        <div className="text-center space-y-3">
          <div className="w-12 h-12 border-4 border-amber-500 border-t-transparent rounded-full animate-spin mx-auto"></div>
          <p className="text-sm font-bold text-[#2C1810]">Loading HONEY CHAIN...</p>
        </div>
      </div>
    );
  }

  // Login Screen if not authenticated
  if (!currentUser) {
    return (
      <div className="min-h-screen bg-[#FAF6EE] flex items-center justify-center p-4">
        <div className="max-w-md w-full bg-white rounded-2xl border border-[#E8DEC8] p-8 shadow-xl space-y-6">
          <div className="text-center space-y-2">
            <div className="w-16 h-16 rounded-2xl bg-amber-500/20 border border-amber-500/40 flex items-center justify-center text-3xl mx-auto shadow-inner">
              🍯
            </div>
            <h1 className="text-2xl font-extrabold text-[#2C1810] tracking-wide">HONEY CHAIN</h1>
            <p className="text-xs text-[#7A6B5D]">AI-IoT Beehive Monitoring & Honey Harvest Prediction</p>
          </div>

          {loginError && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-300 text-rose-800 text-xs font-semibold">
              {loginError}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Email Address</label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810] focus:ring-2 focus:ring-amber-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Password</label>
              <input
                type="password"
                required
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810] focus:ring-2 focus:ring-amber-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              className="w-full py-2.5 bg-amber-500 hover:bg-amber-600 text-[#2C1810] font-extrabold text-sm rounded-lg transition shadow-md"
            >
              Sign In to Apiary Console
            </button>
          </form>

          <div className="bg-[#FAF6EE] p-3 rounded-lg border border-[#E8DEC8] text-[11px] text-[#7A6B5D] space-y-1">
            <p className="font-bold text-[#2C1810]">Pre-configured Local Accounts:</p>
            <p>• Beekeeper: <code>beekeeper@honeychain.com</code> / <code>Bees1234!</code></p>
            <p>• Admin: <code>admin@honeychain.com</code> / <code>Admin1234!</code></p>
          </div>
        </div>
      </div>
    );
  }

  const activeAlertsCount = notifications.filter((n) => n.status === 'ACTIVE').length;

  const tabTitles: Record<TabType, string> = {
    dashboard: 'Dashboard Overview',
    live: 'Live Hive Monitoring',
    predictions: 'AI Honey Yield & Harvest Prediction',
    health: 'Hive Health Sentinel',
    historical: 'Historical Data & Analytics',
    harvests: 'Harvest Logbook',
    devices: 'IoT Edge Device Fleet',
    settings: 'Settings & Hive Calibration',
  };

  return (
    <div className="min-h-screen bg-[#FAF6EE] flex">
      {/* Fixed Sidebar */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onLogout={handleLogout}
        unreadAlertsCount={activeAlertsCount}
      />

      {/* Main Content Area */}
      <div className="flex-1 ml-64 flex flex-col min-h-screen">
        <Header
          hives={hives}
          selectedHive={selectedHive}
          onSelectHive={(h) => setSelectedHive(h)}
          currentUser={currentUser}
          isWsConnected={isConnected}
          isWsReconnecting={isReconnecting}
          activeTabTitle={tabTitles[activeTab]}
        />

        <main className="flex-1 p-8 overflow-y-auto">
          {selectedHive ? (
            <>
              {activeTab === 'dashboard' && (
                <Dashboard selectedHive={selectedHive} latestReading={latestReading} />
              )}
              {activeTab === 'live' && (
                <LiveMonitoring selectedHive={selectedHive} latestReading={latestReading} />
              )}
              {activeTab === 'predictions' && (
                <YieldPredictionPage selectedHive={selectedHive} />
              )}
              {activeTab === 'health' && (
                <HiveHealth selectedHive={selectedHive} />
              )}
              {activeTab === 'historical' && (
                <HistoricalAnalytics selectedHive={selectedHive} />
              )}
              {activeTab === 'harvests' && (
                <HarvestRecordsPage selectedHive={selectedHive} />
              )}
              {activeTab === 'devices' && (
                <DeviceManagement hives={hives} />
              )}
              {activeTab === 'settings' && (
                <SettingsPage
                  selectedHive={selectedHive}
                  currentUser={currentUser}
                  onHiveUpdated={(updated) => {
                    setSelectedHive(updated);
                    setHives((prev) => prev.map((h) => (h.id === updated.id ? updated : h)));
                  }}
                  onUserUpdated={(updated) => setCurrentUser(updated)}
                />
              )}
            </>
          ) : (
            <div className="bg-white rounded-xl border border-[#E8DEC8] p-12 text-center shadow-sm">
              <h3 className="text-lg font-bold text-[#2C1810]">No Hives Available</h3>
              <p className="text-xs text-[#7A6B5D] mt-1">Please register a beehive to start monitoring telemetry.</p>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
