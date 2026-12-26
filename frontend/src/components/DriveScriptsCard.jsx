import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { FolderOpen } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const DriveScriptsCard = () => {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  const [sheet, setSheet] = useState(null);
  const load = () => fetch(`${API}/admin/drive/scripts`, { credentials: 'include' }).then((r) => r.json()).then(setS).catch(() => {});
  useEffect(() => { load(); fetch(`${API}/admin/team-sheet`, { credentials: 'include' }).then((r) => r.json()).then(setSheet).catch(() => {}); }, []);
  const backfill = async () => {
    setBusy(true);
    try {
      const r = await fetch(`${API}/admin/drive/scripts/backfill?limit=30`, { method: 'POST', credentials: 'include' });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Could not save to Drive');
      toast.success(`${d.saved} past script${d.saved === 1 ? '' : 's'} saved to Drive`);
      load();
    } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  if (!s) return null;
  return (
    <Card className="bg-black border-white/15" data-testid="drive-scripts-card">
      <CardHeader><CardTitle className="text-white text-base flex items-center gap-2"><FolderOpen className="w-4 h-4" />Episode scripts in Google Drive</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm text-zinc-400">
        <p>Every daily briefing, Friday Weekly Wrap and daily crypto briefing script is saved automatically as a Google Doc in your Drive folder.</p>
        <p className="font-mono text-white" data-testid="drive-scripts-count">{s.saved} script{s.saved === 1 ? '' : 's'} saved</p>
        <div className="flex flex-wrap gap-2">
          {s.folder_link && <a href={s.folder_link} target="_blank" rel="noreferrer" className="h-9 px-4 inline-flex items-center border border-white/30 text-white text-xs uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors" data-testid="drive-scripts-open">Open folder</a>}
          {sheet?.link && <a href={sheet.link} target="_blank" rel="noreferrer" className="h-9 px-4 inline-flex items-center border border-white/30 text-white text-xs uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors" data-testid="team-sheet-open">Open team sheet</a>}
          <Button onClick={backfill} disabled={busy || !s.connected} variant="outline" className="h-9 text-xs uppercase tracking-[0.2em]" data-testid="drive-scripts-backfill">{busy ? 'Saving…' : 'Save past 30 scripts'}</Button>
        </div>
      </CardContent>
    </Card>
  );
};
