import React, { useState } from 'react';
import { Hive, User } from '../../types';
import { api } from '../../api/client';
import { Save, Sliders, User as UserIcon, Bell, Check } from 'lucide-react';

interface SettingsProps {
  selectedHive: Hive;
  currentUser: User | null;
  onHiveUpdated: (hive: Hive) => void;
  onUserUpdated: (user: User) => void;
}

export const SettingsPage: React.FC<SettingsProps> = ({
  selectedHive,
  currentUser,
  onHiveUpdated,
  onUserUpdated,
}) => {
  // Hive settings form state
  const [tareWeight, setTareWeight] = useState(selectedHive.tare_weight_kg.toString());
  const [beeBroodBaseline, setBeeBroodBaseline] = useState(selectedHive.bee_brood_baseline_kg.toString());
  const [targetYield, setTargetYield] = useState(selectedHive.target_honey_yield_kg.toString());
  const [tempMin, setTempMin] = useState(selectedHive.temp_min_alert_c?.toString() || '32');
  const [tempMax, setTempMax] = useState(selectedHive.temp_max_alert_c?.toString() || '38');
  const [weightDropPct, setWeightDropPct] = useState(selectedHive.weight_drop_alert_pct?.toString() || '5.0');
  const [soundMultiplier, setSoundMultiplier] = useState(selectedHive.sound_alert_multiplier?.toString() || '2.0');

  // User settings
  const [fullName, setFullName] = useState(currentUser?.full_name || '');
  const [tempUnit, setTempUnit] = useState(currentUser?.temperature_unit || 'C');
  const [weightUnit, setWeightUnit] = useState(currentUser?.weight_unit || 'kg');

  const [savingHive, setSavingHive] = useState(false);
  const [savingUser, setSavingUser] = useState(false);
  const [hiveSuccess, setHiveSuccess] = useState(false);
  const [userSuccess, setUserSuccess] = useState(false);

  const handleSaveHive = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSavingHive(true);
      const updated = await api.updateHive(selectedHive.id, {
        tare_weight_kg: Number(tareWeight),
        bee_brood_baseline_kg: Number(beeBroodBaseline),
        target_honey_yield_kg: Number(targetYield),
        temp_min_alert_c: tempMin ? Number(tempMin) : null,
        temp_max_alert_c: tempMax ? Number(tempMax) : null,
        weight_drop_alert_pct: weightDropPct ? Number(weightDropPct) : null,
        sound_alert_multiplier: soundMultiplier ? Number(soundMultiplier) : null,
      });
      onHiveUpdated(updated);
      setHiveSuccess(true);
      setTimeout(() => setHiveSuccess(false), 2500);
    } catch (err) {
      console.error(err);
    } finally {
      setSavingHive(false);
    }
  };

  const handleSaveUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSavingUser(true);
      const updated = await api.updateMe({
        full_name: fullName,
        temperature_unit: tempUnit,
        weight_unit: weightUnit,
      });
      onUserUpdated(updated);
      setUserSuccess(true);
      setTimeout(() => setUserSuccess(false), 2500);
    } catch (err) {
      console.error(err);
    } finally {
      setSavingUser(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm">
        <h3 className="text-xl font-bold text-[#2C1810]">Apiary & System Settings</h3>
        <p className="text-xs text-[#7A6B5D] mt-1">
          Configure sensor alert thresholds, baseline biological tare weights, and personal notification preferences.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Hive Calibration & Alert Thresholds */}
        <form onSubmit={handleSaveHive} className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-[#E8DEC8] pb-3">
            <h4 className="font-bold text-sm text-[#2C1810] flex items-center gap-2">
              <Sliders size={18} className="text-amber-700" />
              Hive Weight & Alert Configuration ({selectedHive.name})
            </h4>
            {hiveSuccess && (
              <span className="text-xs text-emerald-700 font-semibold flex items-center gap-1">
                <Check size={14} /> Saved!
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Tare Weight (kg)</label>
              <input
                type="number"
                step="0.1"
                required
                value={tareWeight}
                onChange={(e) => setTareWeight(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
              <span className="text-[10px] text-[#7A6B5D]">Body, frames, cover & floor</span>
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Bee & Brood Baseline (kg)</label>
              <input
                type="number"
                step="0.1"
                required
                value={beeBroodBaseline}
                onChange={(e) => setBeeBroodBaseline(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
              <span className="text-[10px] text-[#7A6B5D]">Biological colony mass</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Target Yield (kg)</label>
              <input
                type="number"
                step="0.5"
                required
                value={targetYield}
                onChange={(e) => setTargetYield(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
              <span className="text-[10px] text-[#7A6B5D]">Capacity for 100% readiness</span>
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Weight Drop Alert (%)</label>
              <input
                type="number"
                step="0.5"
                value={weightDropPct}
                onChange={(e) => setWeightDropPct(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
              <span className="text-[10px] text-[#7A6B5D]">Triggers swarming/theft alert</span>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Min Temp (°C)</label>
              <input
                type="number"
                step="0.5"
                value={tempMin}
                onChange={(e) => setTempMin(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Max Temp (°C)</label>
              <input
                type="number"
                step="0.5"
                value={tempMax}
                onChange={(e) => setTempMax(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Sound Multiplier</label>
              <input
                type="number"
                step="0.1"
                value={soundMultiplier}
                onChange={(e) => setSoundMultiplier(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={savingHive}
            className="w-full py-2 bg-amber-500 hover:bg-amber-600 font-bold text-xs text-[#2C1810] rounded-lg transition flex items-center justify-center gap-2"
          >
            <Save size={16} />
            {savingHive ? 'Saving...' : 'Update Hive Calibration'}
          </button>
        </form>

        {/* User Profile & Preferences */}
        <form onSubmit={handleSaveUser} className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-[#E8DEC8] pb-3">
            <h4 className="font-bold text-sm text-[#2C1810] flex items-center gap-2">
              <UserIcon size={18} className="text-amber-700" />
              Beekeeper Profile & Preferences
            </h4>
            {userSuccess && (
              <span className="text-xs text-emerald-700 font-semibold flex items-center gap-1">
                <Check size={14} /> Saved!
              </span>
            )}
          </div>

          <div>
            <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Temperature Unit</label>
              <select
                value={tempUnit}
                onChange={(e) => setTempUnit(e.target.value as 'C' | 'F')}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              >
                <option value="C">Celsius (°C)</option>
                <option value="F">Fahrenheit (°F)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Weight Unit</label>
              <select
                value={weightUnit}
                onChange={(e) => setWeightUnit(e.target.value as 'kg' | 'lb')}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              >
                <option value="kg">Kilograms (kg)</option>
                <option value="lb">Pounds (lb)</option>
              </select>
            </div>
          </div>

          <div className="p-4 bg-[#FAF6EE] rounded-lg border border-[#E8DEC8] space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-[#2C1810] font-semibold">Email Alerts</span>
              <span className="text-emerald-700 font-bold">Enabled</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#2C1810] font-semibold">Role Tier</span>
              <span className="text-amber-800 font-bold">{currentUser?.role}</span>
            </div>
          </div>

          <button
            type="submit"
            disabled={savingUser}
            className="w-full py-2 bg-amber-500 hover:bg-amber-600 font-bold text-xs text-[#2C1810] rounded-lg transition flex items-center justify-center gap-2"
          >
            <Save size={16} />
            {savingUser ? 'Saving...' : 'Save Profile'}
          </button>
        </form>
      </div>
    </div>
  );
};
