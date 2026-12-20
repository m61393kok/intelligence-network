import React from 'react';
import { X } from 'lucide-react';
import { inp } from './Shell';

export const ServesPicker = ({ names, value, onChange, max, exclude, testid }) => (
  <div data-testid={testid}>
    <select value="" onChange={(e) => e.target.value && value.length < max && onChange([...value, e.target.value])} disabled={value.length >= max} className={inp} data-testid={`${testid}-add`}>
      <option value="">{value.length >= max ? `Up to ${max} countries` : 'Add a country you also serve…'}</option>
      {names.filter((n) => n !== exclude && !value.includes(n)).map((n) => <option key={n}>{n}</option>)}
    </select>
    {!!value.length && <div className="flex flex-wrap gap-1.5 mt-2">{value.map((c) => (
      <button key={c} type="button" onClick={() => onChange(value.filter((x) => x !== c))} className="flex items-center gap-1 border border-white/30 px-2 py-1 text-xs" data-testid={`${testid}-chip-${c.replace(/\W+/g, '-').toLowerCase()}`}>{c}<X size={11} /></button>
    ))}</div>}
  </div>
);
