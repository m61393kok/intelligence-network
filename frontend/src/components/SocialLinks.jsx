import React from 'react';
import { Youtube, Instagram } from 'lucide-react';

const XLogo = (p) => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" {...p}><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231 5.45-6.231Zm-1.161 17.52h1.833L7.084 4.126H5.117L17.083 19.77Z" /></svg>
);

export const SOCIALS = [
  { id: 'youtube', label: 'YouTube', href: 'https://www.youtube.com/@WallStreetTerminaltv', Icon: Youtube },
  { id: 'x', label: 'X', href: 'https://x.com/WallSteetTermin', Icon: XLogo },
  { id: 'instagram', label: 'Instagram', href: 'https://www.instagram.com/wallstreetterminal/', Icon: Instagram },
];

export const SocialLinks = ({ className = '' }) => (
  <div className={`flex items-center gap-2 ${className}`} data-testid="social-links">
    {SOCIALS.map(({ id, label, href, Icon }) => (
      <a key={id} href={href} target="_blank" rel="noopener noreferrer" aria-label={`Wall Street Terminal on ${label}`} title={label}
        className="w-9 h-9 border border-white/20 flex items-center justify-center text-zinc-400 hover:text-black hover:bg-white transition-colors" data-testid={`social-link-${id}`}>
        <Icon className="w-4 h-4" />
      </a>
    ))}
  </div>
);
