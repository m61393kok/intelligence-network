import React, { useEffect, useState } from 'react';
import { Trophy } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const Leaderboard = () => {
  const [d, setD] = useState(null);
  useEffect(() => { fetch(`${API}/public/institute/leaderboard`).then((r) => r.json()).then(setD).catch(() => {}); }, []);
  if (!d) return null;
  return (
    <section className="mt-20" data-testid="wsti-leaderboard">
      <div className="flex items-end justify-between gap-4 border-b border-white/20 pb-3">
        <h2 className="text-lg font-semibold flex items-center gap-2"><Trophy className="w-4 h-4" />Top quiz scorers this week</h2>
        <span className="text-[10px] uppercase tracking-[0.25em] text-zinc-500">Week of {new Date(`${d.week_start}T00:00:00Z`).toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' })}</span>
      </div>
      {!d.leaders.length && <p className="text-sm text-zinc-500 mt-4" data-testid="wsti-leaderboard-empty">No scores yet this week — pass a lesson quiz to take the top spot.</p>}
      <ol className="mt-2">
        {d.leaders.map((r) => (
          <li key={r.rank} className="flex items-center gap-4 py-3 border-b border-white/5 text-sm" data-testid={`wsti-leader-${r.rank}`}>
            <span className={`w-7 h-7 flex items-center justify-center font-mono text-xs ${r.rank === 1 ? 'bg-white text-black' : 'border border-white/20'}`}>{r.rank}</span>
            <span className="flex-1 font-semibold">{r.name}</span>
            <span className="text-xs text-zinc-500 hidden sm:inline">{r.lessons} lesson{r.lessons === 1 ? '' : 's'} · {r.accuracy}% correct</span>
            <span className="font-mono">{r.points} pts</span>
          </li>
        ))}
      </ol>
      <p className="text-[11px] text-zinc-600 mt-3">Points = best correct answers per lesson this week. Retakes within 10 minutes don't count. First names only.</p>
    </section>
  );
};
