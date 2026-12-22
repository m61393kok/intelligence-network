import React from 'react';
import { Youtube, Instagram, Linkedin } from 'lucide-react';

const XLogo = (p) => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" {...p}><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231 5.45-6.231Zm-1.161 17.52h1.833L7.084 4.126H5.117L17.083 19.77Z" /></svg>
);

const RedditLogo = (p) => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" {...p}><path d="M22 12.14a2.19 2.19 0 0 0-3.71-1.57 10.7 10.7 0 0 0-5.79-1.83l1-4.67 3.25.69a1.56 1.56 0 1 0 .16-.76l-3.63-.77a.39.39 0 0 0-.46.3l-1.1 5.2a10.73 10.73 0 0 0-5.87 1.83 2.19 2.19 0 1 0-2.41 3.58 4.3 4.3 0 0 0 0 .66c0 3.36 3.91 6.09 8.74 6.09s8.74-2.73 8.74-6.09a4.3 4.3 0 0 0 0-.66A2.19 2.19 0 0 0 22 12.14ZM7 13.7a1.56 1.56 0 1 1 1.56 1.56A1.56 1.56 0 0 1 7 13.7Zm8.72 4.13a5.76 5.76 0 0 1-3.72 1.16 5.76 5.76 0 0 1-3.72-1.16.41.41 0 0 1 .58-.58 4.93 4.93 0 0 0 3.14.93 4.94 4.94 0 0 0 3.14-.92.41.41 0 1 1 .58.57Zm-.28-2.57A1.56 1.56 0 1 1 17 13.7a1.56 1.56 0 0 1-1.56 1.56Z" /></svg>
);

export const SOCIALS = [
  { id: 'youtube', label: 'YouTube', href: 'https://www.youtube.com/@WallStreetTerminaltv', Icon: Youtube },
  { id: 'x', label: 'X', href: 'https://x.com/WallSteetTermin', Icon: XLogo },
  { id: 'instagram', label: 'Instagram', href: 'https://www.instagram.com/wallstreetterminal/', Icon: Instagram },
  { id: 'linkedin', label: 'LinkedIn', href: 'https://www.linkedin.com/in/wall-street-terminal-13a137458', Icon: Linkedin },
  { id: 'reddit', label: 'Reddit', href: 'https://www.reddit.com/user/WallStreetTerminal/', Icon: RedditLogo },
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
