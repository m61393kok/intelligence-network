import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { call } from '../gm/common';
import { Card, track } from './DirectoryParts';

export const CountryProviders = ({ country }) => {
  const [items, setItems] = useState(null);
  useEffect(() => {
    call(`/directory?country=${encodeURIComponent(country)}`).then((d) => { setItems(d.items); track('view', d.items.map((l) => l.listing_id)); }).catch(() => setItems([]));
  }, [country]);
  if (!items) return null;
  return (
    <section className="mt-12" data-testid="gm-providers">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Service providers in {country}</h2>
        <Link to="/services/directory#advertise" className="text-xs underline text-zinc-400" data-testid="gm-providers-advertise">Advertise your firm here</Link>
      </div>
      {items.length ? <div className="grid md:grid-cols-2 gap-4 mt-4">{items.map((l) => <Card key={l.listing_id} l={l} />)}</div>
        : <p className="text-sm text-zinc-500 mt-4" data-testid="gm-providers-empty">No lawyers, accountants or advisers listed for {country} yet.</p>}
    </section>
  );
};
