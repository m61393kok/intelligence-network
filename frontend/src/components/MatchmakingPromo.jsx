import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';

const STEPS = [
  ['01', 'Build your profile', 'Companies list products, traction and what they are raising. Investors and customers say what they look for.'],
  ['02', 'AI ranks your fits', 'Every pair gets a compatibility score. You both say yes — it’s a match, and you both get an email.'],
  ['03', 'Get on air', 'Book a live guest slot with Alex & Sophie, or let the AI hosts produce your Showcase episode.'],
];

export const MatchmakingPromo = () => (
  <section className="py-24 px-6 lg:px-12 bg-black border-t border-white/10" data-testid="matchmaking-promo">
    <div className="max-w-7xl mx-auto grid lg:grid-cols-[1fr_1.4fr] gap-12">
      <div>
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Matchmaking</p>
        <h2 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3 text-white">Companies meet capital, customers and listeners — on air.</h2>
        <div className="flex flex-wrap gap-3 mt-8">
          <Link to="/match" data-testid="promo-match-link" className="bg-white text-black px-6 py-3 text-[11px] uppercase tracking-[0.25em] font-semibold hover:bg-zinc-200 transition-colors flex items-center gap-2">Find your match <ArrowRight className="w-4 h-4" /></Link>
          <Link to="/showcase" data-testid="promo-showcase-link" className="border border-white/40 text-white px-6 py-3 text-[11px] uppercase tracking-[0.25em] hover:bg-white hover:text-black transition-colors">Browse the Showcase</Link>
        </div>
      </div>
      <div className="divide-y divide-white/10 border-y border-white/10">
        {STEPS.map(([n, t, d]) => (
          <div key={n} className="py-6 flex gap-6">
            <span className="font-mono text-zinc-600 text-sm">{n}</span>
            <div><p className="text-white font-semibold">{t}</p><p className="text-zinc-400 text-sm mt-1">{d}</p></div>
          </div>
        ))}
      </div>
    </div>
  </section>
);
