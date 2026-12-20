import React, { useEffect, useState } from 'react';
import { call } from '../gm/common';
import { Banner, track } from './DirectoryParts';

export const CountrySponsors = ({ country }) => {
  const [items, setItems] = useState([]);
  useEffect(() => {
    call(`/directory?country=${encodeURIComponent(country)}`).then((d) => { setItems(d.banners); track('view', d.banners.map((b) => b.listing_id)); }).catch(() => {});
  }, [country]);
  if (!items.length) return null;
  return <div className="grid md:grid-cols-2 gap-4 mb-10" data-testid="gm-sponsor-banners">{items.slice(0, 2).map((b) => <Banner key={b.listing_id} b={b} />)}</div>;
};
