import React from 'react';
import { Link } from 'react-router-dom';
import { ServicesNav } from '../ServicesNav';

export const inp = 'w-full bg-black border border-white/20 h-11 px-3 text-sm focus:border-white outline-none';
export const Field = ({ label, children }) => <label className="block"><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1.5">{label}</span>{children}</label>;

export const Shell = ({ testid, children }) => (
  <div className="min-h-screen bg-black text-white" data-testid={testid}>
    <header className="relative z-20 max-w-6xl mx-auto px-6 py-6 flex gap-4 items-center justify-between">
      <Link to="/" className="font-mono text-[11px] uppercase tracking-[0.35em]" data-testid={`${testid}-home-link`}>Wall Street Terminal</Link>
      <ServicesNav />
      <span />
    </header>
    <main className="max-w-6xl mx-auto px-6 pt-10 pb-24">{children}</main>
  </div>
);

export const StatusSelect = ({ value, onChange, testid }) => (
  <select value={value} onChange={(e) => onChange(e.target.value)} className="bg-black border border-white/20 h-8 px-1 text-xs" data-testid={testid}>
    {['new', 'matching', 'quoted', 'closed'].map((s) => <option key={s}>{s}</option>)}
  </select>
);
