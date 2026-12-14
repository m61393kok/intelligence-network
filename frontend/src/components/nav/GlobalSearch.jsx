import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Dialog, DialogContent, DialogTitle } from '../ui/dialog';
import { useAuth } from '../../App';
import { MenuSearch } from './MenuSearch';
import { SERVICE_GROUPS } from '../ServicesNav';

const typing = (el) => el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));

export const GlobalSearch = () => {
  const [open, setOpen] = useState(false);
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const groups = SERVICE_GROUPS.filter((g) => !g.admin || user?.is_admin);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === '/' && !e.metaKey && !e.ctrlKey && !e.altKey && !typing(document.activeElement)) {
        e.preventDefault();
        setOpen(true);
      }
    };
    const onOpen = () => setOpen(true);
    window.addEventListener('keydown', onKey);
    window.addEventListener('wst:open-search', onOpen);
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('wst:open-search', onOpen); };
  }, []);

  const go = (item) => {
    setOpen(false);
    if (item.member && !user) { sessionStorage.setItem('post_login_redirect', item.path); login(); return; }
    navigate(item.path);
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="bg-black border border-white/15 rounded-none p-4 max-w-lg top-[20%] translate-y-0" data-testid="global-search-dialog">
        <DialogTitle className="font-mono text-[10px] uppercase tracking-[0.3em] text-zinc-500 font-normal">Search · press / anywhere</DialogTitle>
        {open && <MenuSearch groups={groups} onGo={go} autoFocus />}
      </DialogContent>
    </Dialog>
  );
};
