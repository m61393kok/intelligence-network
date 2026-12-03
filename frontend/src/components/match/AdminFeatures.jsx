import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';
import { call, STATUS_LABEL } from './api';

export const AdminFeatures = () => {
  const [items, setItems] = useState(null);
  const load = useCallback(() => call('/match/admin/features').then((d) => setItems(d.matches)).catch(() => setItems([])), []);
  useEffect(() => { load(); }, [load]);
  const act = async (id, action) => {
    try { await call(`/match/admin/features/${id}/${action}`, 'POST'); toast.success(action === 'approve' ? 'Approved — both parties notified' : 'Declined'); load(); } catch (e) { toast.error(e.message); }
  };
  if (!items) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <div className="space-y-3" data-testid="admin-features">
      {!items.length && <p className="text-zinc-500" data-testid="admin-features-empty">No feature requests yet.</p>}
      {items.map((m) => (
        <div key={m.match_id} className="border border-white/15 p-5 flex flex-wrap items-center gap-4" data-testid={`admin-feature-${m.match_id}`}>
          <div className="flex-1 min-w-0">
            <p className="font-semibold">{m.company.name} × {m.partner.name} <span className="font-mono text-zinc-500 text-sm ml-2">{m.score}%</span></p>
            <p className="text-xs text-zinc-500 mt-1">{m.format === 'ai' ? 'AI hosts episode' : 'Live guest slot'}{m.note ? ` · “${m.note}”` : ''}</p>
          </div>
          <span className="text-[10px] uppercase tracking-[0.2em] border border-white/30 px-2 py-1">{STATUS_LABEL[m.status]}</span>
          {(m.status === 'feature_requested' || (m.status === 'approved' && m.format === 'ai')) && (
            <>
              <button onClick={() => act(m.match_id, 'approve')} data-testid={`admin-approve-${m.match_id}`} className="bg-white text-black px-4 h-9 text-[11px] uppercase tracking-[0.2em] font-semibold hover:bg-zinc-200">{m.status === 'approved' ? 'Retry episode' : 'Approve'}</button>
              <button onClick={() => act(m.match_id, 'decline')} data-testid={`admin-decline-${m.match_id}`} className="border border-white/30 px-4 h-9 text-[11px] uppercase tracking-[0.2em] hover:border-white">Decline</button>
            </>
          )}
        </div>
      ))}
    </div>
  );
};
