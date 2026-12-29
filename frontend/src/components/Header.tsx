import React from 'react';
import { Hive, User } from '../types';
import { Wifi, WifiOff, RefreshCw, ChevronDown } from 'lucide-react';

interface HeaderProps {
  hives: Hive[];
  selectedHive: Hive | null;
  onSelectHive: (hive: Hive) => void;
  currentUser: User | null;
  isWsConnected: boolean;
  isWsReconnecting: boolean;
  activeTabTitle: string;
}

export const Header: React.FC<HeaderProps> = ({
  hives,
  selectedHive,
  onSelectHive,
  currentUser,
  isWsConnected,
  isWsReconnecting,
  activeTabTitle,
}) => {
  return (
    <header className="h-16 bg-white border-b border-[#E8DEC8] px-8 flex items-center justify-between sticky top-0 z-10 shadow-sm">
      <div className="flex items-center gap-6">
        <h2 className="text-xl font-bold text-[#2C1810]">{activeTabTitle}</h2>

        {/* Hive Selector */}
        {hives.length > 0 && selectedHive && (
          <div className="relative">
            <select
              value={selectedHive.id}
              onChange={(e) => {
                const found = hives.find((h) => h.id === Number(e.target.value));
                if (found) onSelectHive(found);
              }}
              className="appearance-none bg-[#FAF6EE] border border-[#E8DEC8] text-[#2C1810] font-semibold text-sm rounded-lg pl-3 pr-8 py-1.5 focus:outline-none focus:ring-2 focus:ring-amber-500 cursor-pointer"
            >
              {hives.map((h) => (
                <option key={h.id} value={h.id}>
                  🐝 {h.name} {h.location ? `(${h.location})` : ''}
                </option>
              ))}
            </select>
            <ChevronDown
              size={16}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none text-[#7A6B5D]"
            />
          </div>
        )}
      </div>

      <div className="flex items-center gap-5">
        {/* Connection status badge */}
        <div className="flex items-center gap-2 text-xs font-medium px-3 py-1 rounded-full border border-[#E8DEC8]">
          {isWsConnected ? (
            <>
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              <Wifi size={14} className="text-emerald-600" />
              <span className="text-emerald-700 font-semibold">Live WS Connected</span>
            </>
          ) : isWsReconnecting ? (
            <>
              <RefreshCw size={14} className="text-amber-600 animate-spin" />
              <span className="text-amber-700 font-semibold">Reconnecting (Polling)...</span>
            </>
          ) : (
            <>
              <WifiOff size={14} className="text-rose-500" />
              <span className="text-rose-600 font-semibold">Offline</span>
            </>
          )}
        </div>

        {/* User profile */}
        {currentUser && (
          <div className="flex items-center gap-2.5 pl-3 border-l border-[#E8DEC8]">
            <div className="w-8 h-8 rounded-full bg-amber-200 border border-amber-400 text-amber-900 font-bold flex items-center justify-center text-xs">
              {currentUser.full_name.charAt(0).toUpperCase()}
            </div>
            <div className="text-left">
              <p className="text-xs font-bold text-[#2C1810] leading-tight">{currentUser.full_name}</p>
              <span className="text-[10px] text-amber-700 font-medium tracking-wide uppercase">
                {currentUser.role}
              </span>
            </div>
          </div>
        )}
      </div>
    </header>
  );
};
