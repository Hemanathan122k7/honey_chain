import React, { useEffect, useState } from 'react';
import { Hive, HarvestRecord } from '../../types';
import { api } from '../../api/client';
import { Plus, Trash2, CalendarCheck, Scale, Award } from 'lucide-react';

interface HarvestRecordsProps {
  selectedHive: Hive;
}

export const HarvestRecordsPage: React.FC<HarvestRecordsProps> = ({ selectedHive }) => {
  const [harvests, setHarvests] = useState<HarvestRecord[]>([]);
  const [isAdding, setIsAdding] = useState(false);
  const [harvestDate, setHarvestDate] = useState(new Date().toISOString().split('T')[0]);
  const [quantityKg, setQuantityKg] = useState('');
  const [notes, setNotes] = useState('');
  const [weightBefore, setWeightBefore] = useState('');
  const [weightAfter, setWeightAfter] = useState('');
  const [loading, setLoading] = useState(false);

  const loadHarvests = async () => {
    try {
      const data = await api.listHarvests(selectedHive.id);
      setHarvests(data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadHarvests();
  }, [selectedHive.id]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quantityKg || Number(quantityKg) <= 0) return;

    try {
      setLoading(true);
      await api.createHarvest({
        hive_id: selectedHive.id,
        harvest_date: harvestDate,
        quantity_kg: Number(quantityKg),
        notes: notes || undefined,
        weight_before_kg: weightBefore ? Number(weightBefore) : undefined,
        weight_after_kg: weightAfter ? Number(weightAfter) : undefined,
      });

      setIsAdding(false);
      setQuantityKg('');
      setNotes('');
      setWeightBefore('');
      setWeightAfter('');
      await loadHarvests();
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this harvest record?')) return;
    try {
      await api.deleteHarvest(id);
      setHarvests((prev) => prev.filter((h) => h.id !== id));
    } catch (err) {
      console.error(err);
    }
  };

  const totalHarvested = harvests.reduce((acc, h) => acc + h.quantity_kg, 0);

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h3 className="text-xl font-bold text-[#2C1810]">Actual Harvest Records</h3>
            <span className="px-3 py-1 bg-amber-100 text-amber-900 border border-amber-300 rounded-full text-xs font-bold flex items-center gap-1.5">
              <Award size={14} /> Total Harvested: {totalHarvested.toFixed(1)} kg
            </span>
          </div>
          <p className="text-xs text-[#7A6B5D] mt-1">
            Ground-truth data used to calibrate ML prediction models and fine-tune tare weights.
          </p>
        </div>

        <button
          onClick={() => setIsAdding(!isAdding)}
          className="px-4 py-2 bg-amber-500 hover:bg-amber-600 text-[#2C1810] font-bold text-xs rounded-lg transition flex items-center gap-2 shadow-sm"
        >
          <Plus size={16} /> Log New Harvest
        </button>
      </div>

      {/* Add Form Modal/Drawer */}
      {isAdding && (
        <form onSubmit={handleSubmit} className="bg-white rounded-xl border border-amber-300 p-6 shadow-md space-y-4">
          <h4 className="text-base font-bold text-[#2C1810]">Record Harvest Event</h4>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Harvest Date *</label>
              <input
                type="date"
                required
                value={harvestDate}
                onChange={(e) => setHarvestDate(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Extracted Honey (kg) *</label>
              <input
                type="number"
                step="0.1"
                min="0.1"
                required
                placeholder="e.g. 12.5"
                value={quantityKg}
                onChange={(e) => setQuantityKg(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Hive Weight Before (kg)</label>
              <input
                type="number"
                step="0.1"
                placeholder="Optional"
                value={weightBefore}
                onChange={(e) => setWeightBefore(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Hive Weight After (kg)</label>
              <input
                type="number"
                step="0.1"
                placeholder="Optional"
                value={weightAfter}
                onChange={(e) => setWeightAfter(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-[#7A6B5D] mb-1">Notes / Floral Source</label>
              <input
                type="text"
                placeholder="e.g. Wildflower flow, capped 90%"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full bg-[#FAF6EE] border border-[#E8DEC8] rounded-lg px-3 py-2 text-sm text-[#2C1810]"
              />
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => setIsAdding(false)}
              className="px-4 py-2 border border-[#E8DEC8] text-[#7A6B5D] text-xs font-semibold rounded-lg hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-5 py-2 bg-amber-500 hover:bg-amber-600 text-[#2C1810] font-bold text-xs rounded-lg transition"
            >
              {loading ? 'Saving & Calibrating...' : 'Save Harvest Record'}
            </button>
          </div>
        </form>
      )}

      {/* Harvests Table */}
      <div className="bg-white rounded-xl border border-[#E8DEC8] shadow-sm overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#FAF6EE] border-b border-[#E8DEC8] text-[#7A6B5D] font-bold uppercase tracking-wider">
            <tr>
              <th className="py-3 px-4">Harvest Date</th>
              <th className="py-3 px-4">Quantity (kg)</th>
              <th className="py-3 px-4">Before / After Weight</th>
              <th className="py-3 px-4">Notes</th>
              <th className="py-3 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E8DEC8]">
            {harvests.length > 0 ? (
              harvests.map((h) => (
                <tr key={h.id} className="hover:bg-amber-50/40 transition">
                  <td className="py-3.5 px-4 font-bold text-[#2C1810]">{h.harvest_date}</td>
                  <td className="py-3.5 px-4 font-extrabold text-amber-700 text-sm">{h.quantity_kg.toFixed(2)} kg</td>
                  <td className="py-3.5 px-4 text-[#7A6B5D]">
                    {h.weight_before_kg ? `${h.weight_before_kg} kg` : '—'} /{' '}
                    {h.weight_after_kg ? `${h.weight_after_kg} kg` : '—'}
                  </td>
                  <td className="py-3.5 px-4 text-[#7A6B5D] max-w-xs truncate">{h.notes || '—'}</td>
                  <td className="py-3.5 px-4 text-right">
                    <button
                      onClick={() => handleDelete(h.id)}
                      className="p-1.5 text-rose-500 hover:bg-rose-50 rounded transition"
                      title="Delete record"
                    >
                      <Trash2 size={16} />
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={5} className="py-10 text-center text-[#7A6B5D]">
                  No harvest records logged yet. Click "Log New Harvest" above to record your first yield.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
