import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, Lock } from 'lucide-react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { call } from '../components/match/api';
import { ProfileForm } from '../components/match/ProfileForm';
import { Discover } from '../components/match/Discover';
import { Matches } from '../components/match/Matches';
import { AdminFeatures } from '../components/match/AdminFeatures';
import { Spotlight } from '../components/match/Spotlight';
import { SpotlightRevenue } from '../components/match/SpotlightRevenue';

const Locked = () => (
  <div className="border border-white/15 p-10 max-w-2xl" data-testid="match-locked">
    <Lock className="w-6 h-6 mb-4" />
    <h2 className="text-2xl font-bold">Matchmaking is a member benefit</h2>
    <p className="text-zinc-400 mt-3">Insider and Inner Circle members get AI-ranked introductions to investors, customers and partners — and a shot at being featured on the podcast.</p>
    <Link to="/membership" data-testid="match-upgrade-link" className="inline-block mt-6 bg-white text-black px-6 py-3 text-[11px] uppercase tracking-[0.25em] font-semibold hover:bg-zinc-200">See membership plans</Link>
  </div>
);

export default function Matchmaking() {
  const [me, setMe] = useState(null);
  const [options, setOptions] = useState(null);
  const [tab, setTab] = useState('discover');
  const [matches, setMatches] = useState([]);
  const [slots, setSlots] = useState([]);

  const loadMatches = useCallback(() => Promise.all([call('/match/matches'), call('/match/slots')])
    .then(([m, s]) => { setMatches(m.matches); setSlots(s.slots); }).catch(() => {}), []);

  useEffect(() => {
    Promise.all([call('/match/me'), call('/match/options')]).then(([m, o]) => {
      setMe(m); setOptions(o);
      if (!m.profile) setTab('profile');
      if (m.has_access && m.profile) loadMatches();
    }).catch(() => setMe({ has_access: false }));
  }, [loadMatches]);

  const onSpotlight = useCallback((until) => setMe((m) => ({ ...m, profile: { ...m.profile, spotlight_until: until } })), []);
  const unread = matches.reduce((n, m) => n + (m.unread || 0), 0);
  useEffect(() => {
    if (!me?.has_access || !me?.profile) return undefined;
    const t = setInterval(() => { if (!document.hidden) loadMatches(); }, 15000);
    return () => clearInterval(t);
  }, [me?.has_access, me?.profile, loadMatches]);
  const tabs = [['discover', 'Discover'], ['matches', `Matches${matches.length ? ` (${matches.length})` : ''}${unread ? ` · ${unread} new` : ''}`], ['profile', 'My profile']];
  if (me?.is_admin) tabs.push(['admin', 'Admin']);

  return (
    <DashboardLayout>
      <div className="p-6 sm:p-10 max-w-6xl" data-testid="matchmaking-page">
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Matchmaking</p>
        <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3">Meet your match. Then get on air.</h1>
        <p className="text-zinc-400 mt-4 max-w-2xl text-sm sm:text-base">AI scores how well companies fit investors and customers. When both sides say yes, you match — then request a live guest slot or an AI-hosted Showcase episode with Alex & Sophie.</p>
        {!me || !options ? <Loader2 className="w-6 h-6 animate-spin mt-10" /> : !me.has_access ? <div className="mt-10"><Locked /></div> : (
          <>
            <div className="flex flex-wrap gap-2 mt-10 mb-8 border-b border-white/10 pb-4" data-testid="match-tabs">
              {tabs.map(([k, label]) => (
                <button key={k} disabled={!me.profile && k !== 'profile' && k !== 'admin'} onClick={() => setTab(k)} data-testid={`match-tab-${k}`}
                  className={`px-4 py-2 text-[11px] uppercase tracking-[0.2em] border transition-colors disabled:opacity-30 ${tab === k ? 'bg-white text-black border-white' : 'border-white/25 text-zinc-300 hover:text-white'}`}>{label}</button>
              ))}
              {me.profile?.role === 'company' && <span className="ml-auto self-center font-mono text-xs text-zinc-500" data-testid="listener-interest">{me.listener_interest} listeners following</span>}
            </div>
            {me.profile?.role === 'company' && tab !== 'admin' && <Spotlight profile={me.profile} onActivated={onSpotlight} />}
            {tab === 'profile' && <ProfileForm profile={me.profile} options={options} onSaved={(p) => { setMe({ ...me, profile: p }); setTab('discover'); loadMatches(); }} />}
            {tab === 'discover' && me.profile && <Discover onMatched={loadMatches} />}
            {tab === 'matches' && <Matches matches={matches} slots={slots} reload={loadMatches} />}
            {tab === 'admin' && <><SpotlightRevenue /><AdminFeatures /></>}
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
