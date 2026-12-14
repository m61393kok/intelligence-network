import { useEffect, useState } from 'react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
let favs = null;
const listeners = new Set();
const emit = () => listeners.forEach((fn) => fn(favs));

const req = (method, slug = '') => fetch(`${API}/gm/favorites${slug ? `/${slug}` : ''}`, { method, credentials: 'include' })
  .then((r) => (r.ok ? r.json() : Promise.reject(r)));

export const useFavorites = (enabled) => {
  const [list, setList] = useState(favs || []);
  useEffect(() => {
    if (!enabled) return undefined;
    const fn = (v) => setList(v || []);
    listeners.add(fn);
    if (favs === null) req('GET').then((d) => { favs = d.slugs; emit(); }).catch(() => {});
    else fn(favs);
    return () => listeners.delete(fn);
  }, [enabled]);
  const toggle = async (slug) => {
    const on = (favs || []).includes(slug);
    favs = on ? favs.filter((s) => s !== slug) : [...(favs || []), slug];
    emit();
    try { favs = (await req(on ? 'DELETE' : 'POST', slug)).slugs; } catch { favs = on ? [...favs, slug] : favs.filter((s) => s !== slug); }
    emit();
  };
  return { favorites: enabled ? list : [], toggle };
};
