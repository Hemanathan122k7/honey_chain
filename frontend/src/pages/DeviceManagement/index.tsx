import React, { useEffect, useState } from 'react';
import { Hive, IotDevice } from '../../types';
import { api } from '../../api/client';
import { Plus, Key, RefreshCw, Trash2, Cpu, Wifi, Check, Copy, AlertTriangle } from 'lucide-react';

interface DeviceManagementProps {
  hives: Hive[];
}

export const DeviceManagement: React.FC<DeviceManagementProps> = ({ hives }) => {
  const [devices, setDevices] = useState<IotDevice[]>([]);
  const [isRegistering, setIsRegistering] = useState(false);
  const [deviceIdInput, setDeviceIdInput] = useState('');
  const [selectedHiveId, setSelectedHiveId] = useState<number | ''>('');
  const [notesInput, setNotesInput] = useState('');
  const [newKeyModal, setNewKeyModal] = useState<{ deviceId: string; rawKey: string } | null>(null);
  const [copied, setCopied] = useState(false);

  const loadDevices = async () => {
    try {
      const data = await api.listDevices();
      setDevices(data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadDevices();
  }, []);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!deviceIdInput) return;

    try {
      const res = await api.registerDevice({
        device_id: deviceIdInput,
        hive_id: selectedHiveId ? Number(selectedHiveId) : null,
        notes: notesInput || undefined,
      });

      setNewKeyModal({ deviceId: res.device_id, rawKey: res.raw_api_key });
      setIsRegistering(false);
      setDeviceIdInput('');
      setSelectedHiveId('');
      setNotesInput('');
      await loadDevices();
    } catch (err: any) {
      alert(err.message || 'Registration failed');
    }
  };

  const handleRotateKey = async (devicePk: number) => {
    if (!confirm('Rotating the API key will invalidate the old key on the ESP32. Continue?')) return;
    try {
      const res = await api.rotateApiKey(devicePk);
      setNewKeyModal({ deviceId: res.device_id, rawKey: res.raw_api_key });
    } catch (err: any) {
      alert(err.message || 'Key rotation failed');
    }
  };

  const handleDeleteDevice = async (devicePk: number) => {
    if (!confirm('Are you sure you want to delete this device?')) return;
    try {
      await api.deleteDevice(devicePk);
      setDevices((prev) => prev.filter((d) => d.id !== devicePk));
    } catch (err: any) {
      alert(err.message || 'Delete failed');
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-xl font-bold text-[#2C1810]">IoT Edge Device Fleet</h3>
          <p className="text-xs text-[#7A6B5D] mt-1">
            ESP32 telemetry nodes. Each unit communicates over HTTP/HTTPS with per-device cryptographic token.
          </p>
        </div>

        <button
          onClick={() => setIsRegistering(!isRegistering)}
          className="px-4 py-2 bg-amber-500 hover:bg-amber-600 text-[#2C1810] font-bold text-xs rounded-lg transition flex items-center gap-2 shadow-sm"
        >
          <Plus size={16} /> Register New Device
        </button>
      </div>

      {/* New Key Alert Modal */}
      {newKeyModal && (
        <div className="bg-amber-50 border-2 border-amber-400 p-6 rounded-xl shadow-md space-y-3">
          <div className="flex items-center gap-2 text-amber-900 font-bold">
            <Key size={20} className="text-amber-600" />
            <span>Generated API Key for {newKeyModal.deviceId}</span>
          </div>
          <p className="text-xs text-amber-800">
            Copy and store this device key securely in <code className="bg-amber-200 px-1 py-0.5 rounded">config.h</code> or NVS on the ESP32. It will never be shown again!
          </p>
          <div className="flex items-center gap-2">
            <input
              type="text"
              readOnly
              value={newKeyModal.rawKey}
              className="flex-1 bg-white border border-amber-300 rounded-lg px-3 py-2 text-sm font-mono text-[#2C1810]"
            />
            <button
              onClick={() => copyToClipboard(newKeyModal.rawKey)}
              className="px-4 py-2 bg-amber-500 hover:bg-amber-600 text-[#2C1810] font-bold text-xs rounded-lg flex items-center gap-1.5 transition"
            >
              {copied ? <Check size={16} /> : <Copy size={16} />}
              {copied ? 'Copied' : 'Copy Key'}
            </button>
            <button
              onClick={() => setNewKeyModal(null)}
              className="px-3 py-2 border border-amber-300 text-amber-900 text-xs font-semibold rounded-lg hover:bg-amber-100"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {/* Registration Form */}
      {isRegistering && (
        <form onSubmit={handleRegister} className="bg-white rounded-xl border border-amber-300 p-6 shadow-md space-y-4">
          <h4 className="text-base font-bold text-[#2C1810]">Register ESP32 Hardware Unit</h4>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Device ID (Hardware Identifier) *</label>
              <input
                type="text"
                required
                placeholder="e.g. esp32-hive-001"
                value={deviceIdInput}
                onChange={(e) => setDeviceIdInput(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Assigned Beehive</label>
              <select
                value={selectedHiveId}
                onChange={(e) => setSelectedHiveId(e.target.value ? Number(e.target.value) : '')}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              >
                <option value="">-- Select Hive (Optional) --</option>
                {hives.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Notes / Installation Details</label>
              <input
                type="text"
                placeholder="e.g. Solar panel powered, 100kg load cell"
                value={notesInput}
                onChange={(e) => setNotesInput(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => setIsRegistering(false)}
              className="px-4 py-2 border border-[#E8DEC8] text-[#7A6B5D] text-xs font-semibold rounded-lg hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2 bg-amber-500 hover:bg-amber-600 text-[#2C1810] font-bold text-xs rounded-lg transition"
            >
              Register & Generate API Key
            </button>
          </div>
        </form>
      )}

      {/* Devices List */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {devices.map((dev) => {
          const hive = hives.find((h) => h.id === dev.hive_id);
          let isOnline = false;
          let diffS = Infinity;
          if (dev.last_seen_at) {
            diffS = Math.floor((Date.now() - new Date(dev.last_seen_at).getTime()) / 1000);
            isOnline = diffS < 30;
          }

          return (
            <div key={dev.id} className="bg-white rounded-xl border border-[#E8DEC8] p-5 shadow-sm space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <h4 className="text-base font-bold text-[#2C1810] flex items-center gap-2">
                    <Cpu size={18} className="text-amber-700" />
                    {dev.device_id}
                  </h4>
                  <p className="text-xs text-[#7A6B5D] mt-0.5">
                    Assigned: <span className="font-semibold text-[#2C1810]">{hive ? hive.name : 'Unassigned'}</span>
                  </p>
                </div>

                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    isOnline
                      ? 'bg-emerald-100 text-emerald-800'
                      : diffS < 120
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-rose-100 text-rose-800'
                  }`}
                >
                  {isOnline ? 'ONLINE' : diffS < 120 ? 'DELAYED' : 'OFFLINE'}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs bg-[#FAF6EE] p-3 rounded-lg border border-[#E8DEC8]">
                <div>
                  <span className="text-[#7A6B5D] block text-[10px] uppercase">Last Communication</span>
                  <span className="font-semibold text-[#2C1810]">
                    {dev.last_seen_at ? (diffS < 60 ? `${diffS}s ago` : `${Math.floor(diffS / 60)}m ago`) : 'Never'}
                  </span>
                </div>
                <div>
                  <span className="text-[#7A6B5D] block text-[10px] uppercase">Total Ingested</span>
                  <span className="font-semibold text-[#2C1810]">{dev.total_readings.toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-[#7A6B5D] block text-[10px] uppercase">Firmware Version</span>
                  <span className="font-semibold text-[#2C1810]">{dev.fw_version || '1.0.0'}</span>
                </div>
                <div>
                  <span className="text-[#7A6B5D] block text-[10px] uppercase">Sequence #</span>
                  <span className="font-semibold text-[#2C1810]">{dev.last_seq ?? '—'}</span>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-[#E8DEC8]">
                <button
                  onClick={() => handleRotateKey(dev.id)}
                  className="text-xs font-semibold text-amber-700 hover:text-amber-900 flex items-center gap-1.5"
                >
                  <RefreshCw size={14} /> Rotate API Key
                </button>

                <button
                  onClick={() => handleDeleteDevice(dev.id)}
                  className="text-xs text-rose-600 hover:text-rose-800 p-1 rounded"
                  title="Remove Device"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Edge Sensor Calibration Instructions */}
      <div className="bg-[#FAF6EE] rounded-xl border border-[#E8DEC8] p-6 space-y-3">
        <h4 className="font-bold text-sm text-[#2C1810] flex items-center gap-2">
          <AlertTriangle size={16} className="text-amber-700" />
          Hardware & Load Cell Calibration Checklist
        </h4>
        <div className="text-xs text-[#7A6B5D] space-y-1.5 leading-relaxed">
          <p>
            1. <strong>Tare Weight:</strong> Set tare with zero payload on hive stand. Firmware saves tare offset in ESP32 NVS flash.
          </p>
          <p>
            2. <strong>Load Cell Calibration Factor:</strong> Place a known test mass (e.g. 10.0 kg dumbbell), compute <code className="bg-white px-1 py-0.5 rounded border border-[#E8DEC8]">calibration_factor = (raw_reading - tare_offset) / test_mass_grams</code>.
          </p>
          <p>
            3. <strong>Bee Colony Activity Sensor (LM393):</strong> Wire LM393 DO (OUT) pin to <strong>GPIO 27</strong> (digital trigger on sound event: HIGH → LOW). VCC to 3.3V or 5V, GND to GND. Adjust the onboard blue potentiometer so the signal LED stays OFF in silence and blinks ON when sound is detected.
          </p>
          <p>
            4. <strong>Testing without hardware:</strong> Run <code className="bg-white px-1 py-0.5 rounded border border-[#E8DEC8]">python scripts/simulate_device.py --api-key &lt;YOUR_KEY&gt;</code> to simulate realistic readings.
          </p>
        </div>
      </div>
    </div>
  );
};
