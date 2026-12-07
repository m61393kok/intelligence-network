import React, { useEffect, useState } from 'react';
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '../ui/sheet';
import { ExternalLink, FileText, Loader2 } from 'lucide-react';
import { fmtPct, fmtPrice } from '../MarketTicker';
import { ExplainButton } from './Automation';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const timeAgo = (ts) => {
  if (!ts) return '';
  const m = Math.floor((Date.now() / 1000 - ts) / 60);
  return m < 60 ? `${Math.max(m, 0)}m ago` : m < 1440 ? `${Math.floor(m / 60)}h ago` : `${Math.floor(m / 1440)}d ago`;
};

export const NewsRow = ({ item, testId }) => (
  <a href={item.url} target="_blank" rel="noreferrer" data-testid={testId}
    className="block py-3 border-b border-white/5 group hover:bg-white/[0.03] transition-colors px-1">
    <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-wider text-zinc-500 mb-1">
      <span className="text-zinc-300">{item.source}</span><span>·</span><span>{timeAgo(item.datetime)}</span>
      {item.category === 'TV & Video' && <span className="border border-white/30 text-white px-1">Video</span>}
    </div>
    <p className="text-sm text-white leading-snug group-hover:underline underline-offset-4">{item.headline}</p>
  </a>
);

export const CompanySheet = ({ symbol, onClose, onExplain }) => {
  const [data, setData] = useState(null);
  useEffect(() => {
    if (!symbol) return;
    setData(null);
    fetch(`${API}/markets/company/${encodeURIComponent(symbol)}`, { credentials: 'include' }).then((r) => r.json()).then(setData).catch(() => {});
  }, [symbol]);
  const q = data?.quote;
  return (
    <Sheet open={!!symbol} onOpenChange={(o) => !o && onClose()}>
      <SheetContent className="bg-black border-white/10 w-full sm:max-w-xl overflow-y-auto" data-testid="company-sheet">
        <SheetHeader>
          <SheetTitle className="text-white font-display text-2xl">{symbol} <span className="text-zinc-500 text-sm font-body">{q?.name}</span></SheetTitle>
        </SheetHeader>
        {!data ? <Loader2 className="w-6 h-6 animate-spin text-white mt-10 mx-auto" /> : (
          <div className="mt-6 space-y-8">
            <div className="flex items-end gap-4" data-testid="company-quote">
              <span className="text-4xl font-bold text-white font-mono">{fmtPrice(q.price)}</span>
              <span className={`font-mono ${q.pct >= 0 ? 'text-white' : 'text-zinc-500'}`}>{fmtPct(q.pct)}</span>
              {q.exchange && <span className="text-xs uppercase tracking-widest text-zinc-500 border border-white/10 px-2 py-0.5">{q.exchange}</span>}
            </div>
            <section>
              <h3 className="text-xs uppercase tracking-[0.3em] text-zinc-500 mb-2">SEC filings</h3>
              {data.filings.length ? data.filings.map((f) => (
                <a key={f.url} href={f.url} target="_blank" rel="noreferrer" data-testid="company-filing"
                  className="flex items-center justify-between py-2 border-b border-white/5 text-sm text-white hover:underline">
                  <span className="flex items-center gap-2"><FileText className="w-4 h-4" />{f.form}</span>
                  <span className="flex items-center gap-3">
                    <span className="font-mono text-xs text-zinc-500">{f.filed}</span>
                    {onExplain && <ExplainButton onClick={() => onExplain(f.url)} testId={`company-explain-${f.form}-${f.filed}`} />}
                  </span>
                </a>
              )) : <p className="text-sm text-zinc-500">No recent filings found.</p>}
            </section>
            <section>
              <h3 className="text-xs uppercase tracking-[0.3em] text-zinc-500 mb-2">Company news</h3>
              {data.news.length ? data.news.map((n) => <NewsRow key={n.id} item={n} testId="company-news-item" />)
                : <p className="text-sm text-zinc-500">No company news in the last 7 days.</p>}
            </section>
            {data.profile?.weburl && (
              <a href={data.profile.weburl} target="_blank" rel="noreferrer" className="text-xs text-zinc-400 inline-flex items-center gap-1 hover:text-white">
                Company website <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
};
