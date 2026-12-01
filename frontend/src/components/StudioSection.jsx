import React from 'react';
import { motion } from 'framer-motion';
import { Mic, Headphones, SlidersHorizontal, Radio } from 'lucide-react';

const IMG = 'https://static.prod-images.emergentagent.com/jobs/124faf84-b842-4f7b-95ca-fb3a3b8d2989/images/';
const DESK = `${IMG}961c663b46d40d16c13b39e27ea8db5cbd2d940bfd162ed5e593e249cca94b0b.jpeg`;
const MIC = `${IMG}861105ab039e07f22625eb1449c551d7c115c5fcefe242d12158585a51fbdd8d.jpeg`;
const DESKGEAR = `${IMG}2fcb1f0c0975f285627ba8c3b52346f65f657eff6a2d23c4f9d0f882cb4dc732.jpeg`;

const GEAR = [
  { icon: Mic, name: 'Broadcast microphones', note: 'Broadcast-grade voice for Alex & Sophie' },
  { icon: Headphones, name: 'Studio monitoring', note: 'Clear, crisp sound on every listen' },
  { icon: SlidersHorizontal, name: 'Mixing console', note: 'Two voices, one balanced conversation' },
  { icon: Radio, name: 'On-air 24/7', note: 'Briefings at 8:30 AM ET every weekday' },
];

const Photo = ({ src, alt, className, testId, delay = 0 }) => (
  <motion.div initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }}
    transition={{ duration: 0.7, delay }} className={`relative overflow-hidden border border-white/10 group ${className}`} data-testid={testId}>
    <img src={src} alt={alt} loading="lazy" className="w-full h-full object-cover grayscale transition-transform duration-[1200ms] group-hover:scale-105" />
    <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
  </motion.div>
);

export const StudioSection = () => (
  <section className="relative py-24 px-6 lg:px-12 bg-black border-t border-white/10" data-testid="studio-section">
    <div className="max-w-7xl mx-auto">
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-12">
        <div>
          <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 mb-3 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-white animate-pulse" /> Inside the studio
          </p>
          <h2 className="text-4xl sm:text-5xl font-bold text-white tracking-tight max-w-2xl leading-[1.05]">Built like a broadcast desk on Wall Street.</h2>
        </div>
        <p className="text-zinc-400 max-w-md text-sm md:text-base">The look and sound of a Wall Street broadcast studio, with two AI hosts on air every weekday before the opening bell.</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 md:h-[560px]">
        <Photo src={DESK} alt="Two-host podcast studio desk with broadcast microphones facing the Manhattan skyline" className="md:col-span-2 md:row-span-2 h-72 md:h-full" testId="studio-photo-desk" />
        <Photo src={MIC} alt="Broadcast podcast microphone on a boom arm with pop filter" className="h-72 md:h-auto" testId="studio-photo-mic" delay={0.1} />
        <Photo src={DESKGEAR} alt="Studio headphones resting on an audio mixing console" className="h-72 md:h-auto" testId="studio-photo-console" delay={0.2} />
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 border-l border-t border-white/10 mt-4">
        {GEAR.map(({ icon: Icon, name, note }, i) => (
          <motion.div key={name} initial={{ opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true }} transition={{ delay: 0.1 * i }}
            className="p-5 border-r border-b border-white/10 hover:bg-white/[0.04] transition-colors" data-testid={`studio-gear-${i}`}>
            <Icon className="w-5 h-5 text-white mb-4" />
            <p className="text-white text-sm font-semibold">{name}</p>
            <p className="text-zinc-500 text-xs mt-1">{note}</p>
          </motion.div>
        ))}
      </div>
    </div>
  </section>
);
