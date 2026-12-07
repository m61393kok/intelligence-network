import React, { useCallback, useEffect, useState } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Input } from '../components/ui/input';
import { Button } from '../components/ui/button';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { Plus, X, Newspaper, FileText, TrendingUp, TrendingDown, RefreshCw } from 'lucide-react';
import { fmtPct, fmtPrice } from '../components/MarketTicker';
import { CompanySheet, NewsRow } from '../components/markets/CompanySheet';
import { AlertsPanel, BriefingCard, EarningsCard, ExplainButton, useExplainer, WeeklyWrapCard } from '../components/markets/Automation';
import { useAuth } from '../App';
import { QuestionsCard } from '../components/markets/Questions';
import { AIDigestCard } from '../components/markets/AIDigest';
import { Star } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const opts = { credentials: 'include' };

const Title = ({ icon: Icon, children }) => (
  <CardTitle className="text-white uppercase tracking-[0.2em] text-xs flex items-center gap-2">{Icon && <Icon className="w-4 h-4" />}{children}</CardTitle>
);

const IndexCard = ({ q, i }) => (
  <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }}
    className="border border-white/10 bg-zinc-950 p-5" data-testid={`index-card-${q.symbol}`}>
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{q.name} · {q.symbol}</p>
    <p className="text-2xl sm:text-3xl font-bold text-white font-mono mt-2 truncate">{fmtPrice(q.price)}</p>
    <p className={`font-mono text-sm mt-1 ${q.pct >= 0 ? 'text-white' : 'text-zinc-500'}`}>{q.change != null && (q.change >= 0 ? '+' : '')}{q.change?.toFixed(2)} ({fmtPct(q.pct)})</p>
  </motion.div>
);

const QuoteRow = ({ q, onOpen, onRemove }) => (
  <div className="flex items-center gap-3 py-3 border-b border-white/5 group" data-testid={`watch-row-${q.symbol}`}>
    <button onClick={() => onOpen(q.symbol)} className="flex-1 min-w-0 flex items-center gap-2 sm:gap-3 text-left" data-testid={`open-company-${q.symbol}`}>
      <span className="font-mono font-semibold text-white w-14 sm:w-16 shrink-0">{q.symbol}</span>
      <span className="text-sm text-zinc-400 flex-1 truncate min-w-0">{q.name}</span>
      {q.exchange && <span className="text-[9px] uppercase tracking-widest text-zinc-500 border border-white/10 px-1.5 hidden md:inline shrink-0">{q.exchange}</span>}
      <span className="font-mono text-white w-20 sm:w-24 text-right shrink-0">{fmtPrice(q.price)}</span>
      <span className={`font-mono text-sm w-16 sm:w-20 text-right shrink-0 ${q.pct >= 0 ? 'text-white' : 'text-zinc-500'}`}>{fmtPct(q.pct)}</span>
    </button>
    {onRemove && <button onClick={() => onRemove(q.symbol)} data-testid={`remove-watch-${q.symbol}`} className="text-zinc-600 hover:text-white transition-colors"><X className="w-4 h-4" /></button>}
  </div>
);

const Movers = ({ title, icon, list, onOpen, testId }) => (
  <Card className="bg-card border-white/10" data-testid={testId}>
    <CardHeader className="pb-2"><Title icon={icon}>{title}</Title></CardHeader>
    <CardContent>{list.length ? list.map((q) => <QuoteRow key={q.symbol} q={q} onOpen={onOpen} />) : <p className="text-xs text-zinc-500">No data yet</p>}</CardContent>
  </Card>
);

const CATEGORIES = ['all', 'favorites', 'Wires & Papers', 'Markets Media', 'Blogs & Analysis', 'TV & Video', 'AI & Tech'];
const tid = (s) => s.replace(/[^a-z0-9]+/gi, '-').toLowerCase();

const NewsStream = () => {
  const [category, setCategory] = useState('all');
  const [source, setSource] = useState('all');
  const [news, setNews] = useState({ items: [], catalog: {} });
  const [catalog, setCatalog] = useState({});
  const [favs, setFavs] = useState([]);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => { fetch(`${API}/markets/favorites`, opts).then((r) => r.json()).then((d) => setFavs(d.outlets || [])).catch(() => {}); }, []);
  useEffect(() => { if (news.catalog && Object.keys(news.catalog).length) setCatalog(news.catalog); }, [news.catalog]);
  const toggleFav = async (o) => {
    const next = favs.includes(o) ? favs.filter((x) => x !== o) : [...favs, o];
    const r = await fetch(`${API}/markets/favorites`, { ...opts, method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ outlets: next }) });
    if (r.ok) { setFavs((await r.json()).outlets); toast.success(next.includes(o) ? `${o} added to favorites` : `${o} removed from favorites`); }
  };
  useEffect(() => {
    setLoaded(false);
    const q = `source=${encodeURIComponent(source)}&category=${encodeURIComponent(category)}&limit=80`;
    const url = category === 'favorites' ? `${API}/markets/favorites/news` : `${API}/markets/news?${q}`;
    const load = () => fetch(url, opts).then((r) => r.json()).then((d) => { setNews((p) => ({ ...p, ...d })); setLoaded(true); }).catch(() => setLoaded(true));
    load();
    const t = setInterval(load, 120000);
    return () => clearInterval(t);
  }, [source, category, favs.length]);
  const outlets = category === 'all' ? Object.values(catalog).flat() : category === 'favorites' ? favs : catalog[category] || [];
  const pickCategory = (c) => { setCategory(c); setSource('all'); };
  return (
    <Card className="bg-card border-white/10 min-w-0" data-testid="news-stream">
      <CardHeader className="pb-2 space-y-3">
        <div className="flex items-center justify-between gap-3">
          <Title icon={Newspaper}>Live financial news</Title>
          <span className="font-mono text-[10px] text-zinc-500" data-testid="news-outlet-count">{Object.values(news.catalog || {}).flat().length + (news.finnhub_configured ? 1 : 0)} sources</span>
        </div>
        <Tabs value={category} onValueChange={pickCategory}>
          <TabsList className="bg-black border border-white/10 flex-wrap h-auto">
            {CATEGORIES.map((c) => <TabsTrigger key={c} value={c} data-testid={`news-category-${tid(c)}`} className="text-xs">{c === 'all' ? 'All' : c === 'favorites' ? `★ Favorites${favs.length ? ` (${favs.length})` : ''}` : c}</TabsTrigger>)}
          </TabsList>
        </Tabs>
        {category !== 'favorites' && (
          <div className="flex gap-2">
            <select value={source} onChange={(e) => setSource(e.target.value)} data-testid="news-source-select"
              className="flex-1 min-w-0 bg-black border border-white/10 text-white text-xs h-9 px-2 font-mono">
              <option value="all">All {category === 'all' ? 'outlets' : category}</option>
              {category === 'all' && news.finnhub_configured && <option value="Finnhub">Finnhub</option>}
              {outlets.map((o) => <option key={o} value={o}>{favs.includes(o) ? '★ ' : ''}{o}</option>)}
            </select>
            {source !== 'all' && (
              <button onClick={() => toggleFav(source)} data-testid="news-favorite-toggle" title="Favorite this outlet"
                className={`h-9 px-3 border text-xs flex items-center gap-1 transition-colors ${favs.includes(source) ? 'bg-white text-black border-white' : 'border-white/30 text-white hover:border-white'}`}>
                <Star className={`w-3.5 h-3.5 ${favs.includes(source) ? 'fill-black' : ''}`} />{favs.includes(source) ? 'Favorite' : 'Add to favorites'}
              </button>
            )}
          </div>
        )}
        {category === 'favorites' && favs.length > 0 && (
          <div className="flex flex-wrap gap-1.5" data-testid="news-favorites-list">
            {favs.map((o) => (
              <button key={o} onClick={() => toggleFav(o)} title="Remove from favorites" data-testid={`news-fav-chip-${tid(o)}`}
                className="text-[10px] font-mono uppercase tracking-wider border border-white/30 px-2 py-1 hover:bg-white hover:text-black flex items-center gap-1">★ {o} ×</button>
            ))}
          </div>
        )}
      </CardHeader>
      <CardContent className="max-h-[720px] overflow-y-auto">
        {category === 'favorites' && !favs.length
          ? <p className="text-xs text-zinc-500 py-6" data-testid="news-favorites-empty">No favorites yet. Pick any outlet from another tab and tap “Add to favorites”.</p>
          : news.items.length ? news.items.map((n, i) => <NewsRow key={n.id || i} item={n} testId={`news-item-${i}`} />)
          : <p className="text-xs text-zinc-500 py-6">{loaded ? 'No headlines right now.' : 'Loading headlines…'}</p>}
      </CardContent>
    </Card>
  );
};

const Filings = ({ onExplain }) => {
  const [form, setForm] = useState('8-K');
  const [items, setItems] = useState([]);
  useEffect(() => {
    setItems([]);
    fetch(`${API}/markets/filings?form=${form}`, opts).then((r) => r.json()).then((d) => setItems(d.items || [])).catch(() => {});
  }, [form]);
  return (
    <Card className="bg-card border-white/10" data-testid="sec-filings">
      <CardHeader className="pb-2 space-y-3">
        <Title icon={FileText}>SEC filings · live</Title>
        <Tabs value={form} onValueChange={setForm}>
          <TabsList className="bg-black border border-white/10">
            {['8-K', '10-Q'].map((f) => <TabsTrigger key={f} value={f} data-testid={`filing-form-${f}`} className="text-xs">{f}</TabsTrigger>)}
          </TabsList>
        </Tabs>
      </CardHeader>
      <CardContent className="max-h-[420px] overflow-y-auto">
        {items.map((f, i) => (
          <a key={f.url} href={f.url} target="_blank" rel="noreferrer" data-testid={`filing-item-${i}`} className="block py-3 border-b border-white/5 hover:bg-white/[0.03] px-1">
            <div className="flex justify-between text-[10px] font-mono text-zinc-500"><span className="text-white">{f.form}</span><span>{f.filed?.slice(0, 16).replace('T', ' ')}</span></div>
            <div className="flex items-center justify-between gap-3 mt-1">
              <p className="text-sm text-white min-w-0 truncate">{f.company}</p>
              <ExplainButton onClick={() => onExplain(f.url)} testId={`explain-filing-${i}`} />
            </div>
            {f.items?.length > 0 && <p className="text-xs text-zinc-500 mt-1 truncate">{f.items.join(' · ')}</p>}
          </a>
        ))}
        {!items.length && <p className="text-xs text-zinc-500 py-6">Loading filings…</p>}
      </CardContent>
    </Card>
  );
};

export default function Markets() {
  const [data, setData] = useState(null);
  const [symbol, setSymbol] = useState('');
  const [openSymbol, setOpenSymbol] = useState(null);
  const { user } = useAuth();
  const { explain, dialog } = useExplainer();
  const load = useCallback(() => fetch(`${API}/markets/overview`, opts).then((r) => r.json()).then(setData).catch(() => {}), []);
  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, [load]);

  const add = async (e) => {
    e.preventDefault();
    if (!symbol.trim()) return;
    const res = await fetch(`${API}/markets/watchlist`, { ...opts, method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ symbol }) });
    const d = await res.json();
    if (!res.ok) return toast.error(d.detail || 'Could not add');
    setSymbol(''); toast.success('Added to watchlist'); load();
  };
  const remove = async (s) => { await fetch(`${API}/markets/watchlist/${encodeURIComponent(s)}`, { ...opts, method: 'DELETE' }); load(); };
  const st = data?.status;

  return (
    <DashboardLayout>
      <div className="p-4 sm:p-6 lg:p-8 border-b border-white/10 flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="markets-title">Markets & News</h1>
          <p className="text-zinc-400 mt-1">Live NYSE and Nasdaq prices, headlines and SEC filings</p>
        </div>
        <div className="flex items-center gap-3 text-xs font-mono" data-testid="market-status">
          <span className={`w-2 h-2 rounded-full ${st?.is_open ? 'bg-white animate-pulse' : 'bg-zinc-600'}`} />
          <span className="text-white uppercase tracking-widest">{st?.is_open == null ? 'US market' : st.is_open ? `Market open${st.session ? ` · ${st.session}` : ''}` : `Market closed${st.holiday ? ` · ${st.holiday}` : ''}`}</span>
          <Button size="icon" variant="ghost" onClick={load} data-testid="markets-refresh-btn" className="text-zinc-400 hover:text-white"><RefreshCw className="w-4 h-4" /></Button>
        </div>
      </div>
      <div className="p-4 sm:p-6 lg:p-8 space-y-6">
        <BriefingCard isAdmin={!!user?.is_admin} />
        <WeeklyWrapCard isAdmin={!!user?.is_admin} />
        <AIDigestCard isAdmin={!!user?.is_admin} />
        {data && !data.configured && (
          <div className="border border-white/20 p-4 text-sm text-zinc-300" data-testid="finnhub-missing">Live prices switch on once the Finnhub key is added. Headlines and SEC filings are already live.</div>
        )}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{(data?.indexes || []).map((q, i) => <IndexCard key={q.symbol} q={q} i={i} />)}</div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6 min-w-0">
            <Card className="bg-card border-white/10" data-testid="watchlist">
              <CardHeader className="pb-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <Title>Your watchlist</Title>
                <form onSubmit={add} className="flex gap-2 w-full sm:w-auto">
                  <Input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} placeholder="Add ticker (AMD)" data-testid="watchlist-input" className="bg-black border-white/10 h-9 flex-1 sm:w-44 font-mono text-white" />
                  <Button type="submit" size="icon" data-testid="watchlist-add-btn" className="h-9 w-9 rounded-none bg-white text-black hover:bg-zinc-200"><Plus className="w-4 h-4" /></Button>
                </form>
              </CardHeader>
              <CardContent>
                <AlertsPanel />
                {(data?.watchlist || []).map((q) => <QuoteRow key={q.symbol} q={q} onOpen={setOpenSymbol} onRemove={remove} />)}
              </CardContent>
            </Card>
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <Movers title="Top gainers" icon={TrendingUp} list={data?.gainers || []} onOpen={setOpenSymbol} testId="top-gainers" />
              <Movers title="Top losers" icon={TrendingDown} list={data?.losers || []} onOpen={setOpenSymbol} testId="top-losers" />
            </div>
            <EarningsCard refreshKey={(data?.watchlist || []).map((q) => q.symbol).join(',')} />
            <QuestionsCard isAdmin={!!user?.is_admin} />
            <Filings onExplain={explain} />
          </div>
          <NewsStream />
        </div>
      </div>
      <CompanySheet symbol={openSymbol} onClose={() => setOpenSymbol(null)} onExplain={explain} />
      {dialog}
    </DashboardLayout>
  );
}
