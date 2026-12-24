import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ChevronDown, Menu, X, Radio, ListMusic, Crown, Send, Store, LineChart, Globe2, MapPin, ArrowLeftRight,
  Handshake, CreditCard, LayoutDashboard, BarChart3, Lightbulb, FileText, Scissors, Mic, Lock, Search, Bitcoin, Bot,
  Briefcase, GraduationCap } from 'lucide-react';
import { useAuth } from '../App';
import { MenuSearch } from './nav/MenuSearch';
import { FeaturedEpisode } from './nav/FeaturedEpisode';
import { SocialLinks } from './SocialLinks';

export const SERVICE_GROUPS = [
  { id: 'podcast', label: 'Podcast', items: [
    { path: '/live', label: 'WST Live 24/7', desc: 'Alex & Sophie on air around the clock', icon: Mic },
    { path: '/episodes', label: 'Episode Archive', desc: 'Every briefing and Weekly Wrap', icon: ListMusic },
    { path: '/premium', label: 'Premium Vault', desc: 'Members-only deep dives', icon: Crown, member: true },
    { path: '/publishing', label: 'Publishing', desc: 'Feeds, Spotify and YouTube', icon: Send, member: true },
    { path: '/analytics', label: 'Analytics', desc: 'Listens, clips and growth', icon: BarChart3, member: true },
  ] },
  { id: 'markets', label: 'Markets', items: [
    { path: '/markets', label: 'Markets & News', desc: 'Live quotes, outlets and AI digest', icon: LineChart, member: true },
    { path: '/global-markets', label: 'Global Markets', desc: 'Africa, Asia, Europe and Oceania', icon: Globe2, member: true },
    { path: '/global-markets/au', label: 'Australia', desc: 'Australia market profile', icon: MapPin, member: true },
    { path: '/crypto', label: 'Crypto Markets', desc: 'Live prices, practice trading, KushKanda', icon: Bitcoin, member: true },
    { path: '/trade-settlement', label: 'Trade Settlement', desc: 'FX and supplier payments (sandbox)', icon: ArrowLeftRight, member: true },
  ] },
  { id: 'crypto', label: 'Crypto Market', items: [
    { path: '/crypto#market', label: 'Live Crypto Market', desc: 'Top 30 coins, live prices, Buy / Sell on Coinbase', icon: Bitcoin, member: true },
    { path: '/crypto#practice', label: 'Practice Trading', desc: 'Trade with pretend money', icon: LineChart, member: true },
    { path: '/crypto#leaderboard', label: 'Leaderboard', desc: 'This week\'s best practice returns', icon: BarChart3, member: true },
    { path: '/crypto#alerts', label: 'Price Alerts', desc: 'Email me on big moves', icon: Lock, member: true },
    { path: '/crypto#kushkanda', label: 'KushKanda', desc: 'Coming soon · join the waitlist', icon: Crown, member: true },
    { path: '/crypto#promote', label: 'Promote a Project', desc: 'Sponsored listings', icon: Send, member: true },
    { path: '/crypto#press', label: 'Press Releases', desc: 'AI-written, editor approved', icon: FileText, member: true },
  ] },
  { id: 'business', label: 'Services', items: [
    { path: '/services/all', label: 'All Services & Pricing', desc: 'Pick the one service you need', icon: ListMusic },
    { path: '/institute', label: 'WST Institute', desc: 'Exam prep and finance career courses', icon: GraduationCap },
    { path: '/services/ai-agency', label: 'AI Automation Agency', desc: 'Chatbots, workflows, documents, AI call centres', icon: Bot },
    { path: '/services/commodities', label: 'Commodity Brokerage', desc: 'Energy, metals & agriculture RFQ desk', icon: Globe2 },
    { path: '/services/directory', label: 'Professional Services', desc: 'Directory of advisers · advertise here', icon: Briefcase },
    { path: '/services/buyer-finder', label: 'AI Buyer Finder', desc: 'Find and score real buying requests', icon: Search, admin: true },
  ] },
  { id: 'network', label: 'Network', items: [
    { path: '/showcase', label: 'Showcase', desc: 'Companies featured on air', icon: Store },
    { path: '/match', label: 'Matchmaking', desc: 'Meet investors and customers', icon: Handshake, member: true },
  ] },
  { id: 'studio', label: 'Studio', admin: true, items: [
    { path: '/topics', label: 'Topics', desc: 'Trending topic intelligence', icon: Lightbulb },
    { path: '/scripts', label: 'Script Studio', desc: 'Dual-host scripts', icon: FileText },
    { path: '/clips', label: 'Clip Lab', desc: 'Vertical clips', icon: Scissors },
    { path: '/voice', label: 'Voice Studio', desc: 'Host voices', icon: Mic },
  ] },
  { id: 'account', label: 'Membership', items: [
    { path: '/membership', label: 'Plans', desc: 'WST Insider and WST Inner Circle', icon: CreditCard, member: true },
    { path: '/dashboard', label: 'Dashboard', desc: 'Your member home', icon: LayoutDashboard, member: true },
  ] },
];

const useGo = (close) => {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  return (item) => {
    close();
    if (item.member && !user) {
      sessionStorage.setItem('post_login_redirect', item.path);
      login();
      return;
    }
    navigate(item.path);
  };
};

const Item = ({ item, onGo, active, locked }) => {
  const Icon = item.icon;
  return (
    <button type="button" role="menuitem" onClick={() => onGo(item)} data-testid={`services-item-${item.path.replace(/\//g, '-').slice(1)}`}
      className={`w-full text-left flex items-start gap-3 px-3 py-2.5 transition-colors duration-150 hover:bg-white/10 focus:bg-white/10 focus:outline-none ${active ? 'bg-white/5 border-l border-white' : ''}`}>
      <Icon size={16} className="mt-0.5 text-zinc-300 shrink-0" />
      <span className="min-w-0">
        <span className="flex items-center gap-2 text-sm text-white">{item.label}{locked && <Lock size={11} className="text-zinc-500" />}</span>
        <span className="block text-xs text-zinc-500">{item.desc}</span>
      </span>
    </button>
  );
};

export const ServicesNav = () => {
  const { user } = useAuth();
  const location = useLocation();
  const [open, setOpen] = useState(null);
  const [mobile, setMobile] = useState(false);
  const ref = useRef(null);
  const close = () => { setOpen(null); setMobile(false); };
  const go = useGo(close);
  const navigate = useNavigate();
  const openPath = (path) => { close(); navigate(path); };
  const groups = SERVICE_GROUPS.filter((g) => !g.admin || user?.is_admin).map((g) => ({ ...g, items: g.items.filter((it) => !it.admin || user?.is_admin) }));

  useEffect(() => {
    const onDown = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(null); };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey); };
  }, []);
  useEffect(() => { close(); }, [location.pathname]);

  return (
    <div ref={ref} className="relative" data-testid="services-nav">
      <div className="hidden lg:flex items-center gap-1">
        {groups.map((g) => (
          <div key={g.id} className="relative" onMouseEnter={() => setOpen(g.id)} onMouseLeave={() => setOpen(null)}>
            <button type="button" aria-haspopup="menu" aria-expanded={open === g.id} onClick={() => setOpen(open === g.id ? null : g.id)}
              data-testid={`services-menu-${g.id}`}
              className={`flex items-center gap-1 px-3 py-2 text-[11px] uppercase tracking-[0.25em] transition-colors ${open === g.id ? 'text-white' : 'text-zinc-300 hover:text-white'}`}>
              {g.label}
              <ChevronDown size={12} className={`transition-transform duration-200 ${open === g.id ? 'rotate-180' : ''}`} />
            </button>
            <AnimatePresence>
              {open === g.id && (
                <motion.div role="menu" initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.15 }}
                  className={`absolute left-0 top-full pt-2 z-[60] ${g.id === 'podcast' ? 'w-[34rem]' : 'w-72'}`} data-testid={`services-panel-${g.id}`}>
                  <div className={`bg-black/95 backdrop-blur-xl border border-white/15 shadow-2xl ${g.id === 'podcast' ? 'grid grid-cols-[1fr_14rem]' : ''}`}>
                    <div className="py-2">
                      {g.items.map((it) => <Item key={it.path} item={it} onGo={go} active={location.pathname === it.path} locked={it.member && !user} />)}
                      {g.id === 'network' && <div className="px-3 pt-3 mt-2 border-t border-white/10"><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Follow us</p><SocialLinks /></div>}
                    </div>
                    {g.id === 'podcast' && <FeaturedEpisode onOpen={openPath} />}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        ))}
        <div className="relative">
          <button type="button" aria-label="Search services and countries" onClick={() => setOpen(open === 'search' ? null : 'search')}
            className={`p-2 transition-colors ${open === 'search' ? 'text-white' : 'text-zinc-300 hover:text-white'}`} data-testid="services-search-toggle">
            <Search size={15} />
          </button>
          <AnimatePresence>
            {open === 'search' && (
              <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.15 }}
                className="absolute right-0 top-full pt-2 w-80 z-[60]" data-testid="services-panel-search">
                <div className="bg-black border border-white/15 p-3 shadow-2xl"><MenuSearch groups={groups} onGo={go} autoFocus /></div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      <button type="button" onClick={() => setMobile(!mobile)} className="lg:hidden p-2 border border-white/15 text-white" aria-label="Open services menu" data-testid="services-mobile-toggle">
        {mobile ? <X size={18} /> : <Menu size={18} />}
      </button>
      <AnimatePresence>
        {mobile && (
          <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.18 }}
            className="lg:hidden fixed left-0 right-0 top-16 bottom-0 overflow-y-auto bg-black border-t border-white/10 z-[60] px-4 py-4" data-testid="services-mobile-panel">
            <div className="mb-5"><MenuSearch groups={groups} onGo={go} /></div>
            {groups.map((g) => (
              <div key={g.id} className="mb-4">
                <p className="flex items-center gap-2 px-3 mb-1 font-mono text-[10px] uppercase tracking-[0.3em] text-zinc-500"><Radio size={10} />{g.label}</p>
                {g.items.map((it) => <Item key={it.path} item={it} onGo={go} active={location.pathname === it.path} locked={it.member && !user} />)}
                {g.id === 'podcast' && <div className="border border-white/10 mt-2"><FeaturedEpisode onOpen={openPath} /></div>}
              </div>
            ))}
            <div className="px-3 pt-2 pb-6" data-testid="services-mobile-socials"><p className="font-mono text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Follow us</p><SocialLinks /></div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default ServicesNav;
