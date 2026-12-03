export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const call = async (path, method = 'GET', body) => {
  const r = await fetch(`${API}${path}`, {
    method,
    credentials: 'include',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = Array.isArray(d.detail) ? d.detail.map((x) => x.msg).join(', ') : d.detail;
    throw new Error(msg || 'Something went wrong');
  }
  return d;
};

export const money = (n) => {
  if (!n) return '—';
  if (n >= 1e9) return `$${+(n / 1e9).toFixed(1)}B`;
  if (n >= 1e6) return `$${+(n / 1e6).toFixed(1)}M`;
  if (n >= 1e3) return `$${+(n / 1e3).toFixed(0)}K`;
  return `$${n}`;
};

export const ROLE_LABEL = { company: 'Company', investor: 'Investor', customer: 'Customer' };

export const amountLine = (p) => {
  if (p.role === 'company') return `Raising ${money(p.amount_max || p.amount_min)}`;
  const label = p.role === 'investor' ? 'Checks' : 'Budget';
  return `${label} ${money(p.amount_min)} – ${money(p.amount_max)}`;
};

export const STATUS_LABEL = {
  matched: 'Matched',
  feature_requested: 'Feature requested',
  approved: 'Approved · pick a slot',
  producing: 'Recording with AI hosts',
  booked: 'Recording booked',
  episode_live: 'Episode live',
  declined: 'Not selected',
};
