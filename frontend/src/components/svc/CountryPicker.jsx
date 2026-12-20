import React, { useEffect, useState } from 'react';
import { call } from '../gm/common';
import { X } from 'lucide-react';
import { toast } from 'sonner';
import { inp } from './Shell';

const useRegions = () => {
  const [r, setR] = useState([]);
  useEffect(() => { call('/directory/regions').then((d) => setR(d.regions)).catch(() => {}); }, []);
  return r;
};

export const ServesPicker = ({ names, value, onChange, max, exclude, testid }) => {
  const regions = useRegions();
  const addRegion = (name) => {
    const add = (regions.find((x) => x.name === name)?.countries || []).filter((c) => c !== exclude && !value.includes(c));
    onChange([...value, ...add].slice(0, max));
    if (value.length + add.length > max) toast.message(`Only the first ${max} countries fit — remove some to add more`);
  };
  return (
  <div data-testid={testid}>
    <select value="" onChange={(e) => e.target.value && addRegion(e.target.value)} disabled={value.length >= max} className={`${inp} mb-2`} data-testid={`${testid}-region`}>
      <option value="">Add a whole region in one click…</option>
      {regions.map((r) => <option key={r.name} value={r.name}>{r.name} ({r.countries.length})</option>)}
    </select>
    <select value="" onChange={(e) => e.target.value && value.length < max && onChange([...value, e.target.value])} disabled={value.length >= max} className={inp} data-testid={`${testid}-add`}>
      <option value="">{value.length >= max ? `Up to ${max} countries` : 'Add a country you also serve…'}</option>
      {names.filter((n) => n !== exclude && !value.includes(n)).map((n) => <option key={n}>{n}</option>)}
    </select>
    {!!value.length && <div className="flex flex-wrap gap-1.5 mt-2">{value.map((c) => (
      <button key={c} type="button" onClick={() => onChange(value.filter((x) => x !== c))} className="flex items-center gap-1 border border-white/30 px-2 py-1 text-xs" data-testid={`${testid}-chip-${c.replace(/\W+/g, '-').toLowerCase()}`}>{c}<X size={11} /></button>
    ))}</div>}
  </div>
  );
};
