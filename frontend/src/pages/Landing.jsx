import { KushKandaCountdown } from '../components/crypto/Widgets';
import { SocialLinks } from '../components/SocialLinks';
import { LatestYouTube } from '../components/LatestYouTube';
import { FollowerStrip } from '../components/FollowerStrip';
import { MilestoneBanner } from '../components/MilestoneBanner';
import { ServicesNav } from '../components/ServicesNav';
import { useNavigate } from 'react-router-dom';
import React, { useState, useEffect } from 'react';
import { useAuth } from '../App';
import { Button } from '../components/ui/button';
import { motion, AnimatePresence } from 'framer-motion';
import AIAvatar, { HostCard, LiveHostsPanel } from '../components/AIAvatar';
import { FoundingCountdown } from '../components/FoundingCountdown';
import { MarketTicker } from '../components/MarketTicker';
import { BreakingBanner } from '../components/BreakingBanner';
import { MarketScreen } from '../components/MarketScreen';
import { StudioSection } from '../components/StudioSection';
import { MatchmakingPromo } from '../components/MatchmakingPromo';
import { 
  Play, 
  Mic, 
  TrendingUp, 
  Zap, 
  ChevronRight,
  Radio,
  Crown,
  Volume2,
  Pause
} from 'lucide-react';

const Landing = () => {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [isPlaying, setIsPlaying] = useState(false);
  const [activeSpeaker, setActiveSpeaker] = useState('Alex Mercer');

  // Simulate conversation switching
  useEffect(() => {
    if (isPlaying) {
      const interval = setInterval(() => {
        setActiveSpeaker(prev => prev === 'Alex Mercer' ? 'Sophie Kade' : 'Alex Mercer');
      }, 4000);
      return () => clearInterval(interval);
    }
  }, [isPlaying]);

  const hosts = [
    {
      name: 'Alex Mercer',
      role: 'Strategic Analyst',
      imageUrl: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&h=400&fit=crop&crop=face',
      description: 'Calm, methodical analysis. Sees the bigger picture.'
    },
    {
      name: 'Sophie Kade',
      role: 'Provocative Analyst', 
      imageUrl: 'https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=400&h=400&fit=crop&crop=face',
      description: 'Sharp, direct insights. Challenges assumptions.'
    }
  ];

  const features = [
    {
      icon: TrendingUp,
      title: 'AI Topic Intelligence',
      description: 'Auto-generate trending topics ranked by virality and strategic value'
    },
    {
      icon: Mic,
      title: 'Dual-Host Scripts',
      description: 'Cinematic podcast scripts with Alex & Sophie ready for production'
    },
    {
      icon: Zap,
      title: 'Viral Clip Engine',
      description: 'Extract 30-second clips optimized for TikTok, X, and LinkedIn'
    },
    {
      icon: Crown,
      title: 'Premium Deep Dives',
      description: 'Exclusive subscriber content with actionable frameworks'
    }
  ];

  const stats = [
    { value: '24/7', label: 'Autonomous' },
    { value: '10x', label: 'Faster Production' },
    { value: '100%', label: 'AI-Powered' }
  ];

  return (
    <div className="min-h-screen bg-black">
      {/* Navigation */}
      <nav className="glass-nav fixed top-0 left-0 right-0 z-50 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Radio className="w-6 h-6 text-white" />
            <span className="font-display text-lg text-white tracking-wide">WST</span>
          </div>
          <div className="flex items-center gap-5">
          <ServicesNav />
          {user ? (
            <Button 
              onClick={() => window.location.href = '/dashboard'}
              className="btn-primary px-6 py-2 rounded-sm text-sm"
              data-testid="go-to-dashboard"
            >
              Dashboard
            </Button>
          ) : (
            <Button 
              onClick={login}
              className="btn-primary px-6 py-2 rounded-sm text-sm"
              data-testid="login-btn"
            >
              Get Started
            </Button>
          )}
          </div>
        </div>
        <div className="max-w-7xl mx-auto mt-3 border-t border-white/10">
          <FoundingCountdown compact onClaim={user ? () => (window.location.href = '/membership') : login} />
        </div>
        <MarketTicker />
        <div className="-mx-6 -mb-4 mt-0"><BreakingBanner /><MilestoneBanner />
          <a href="/live" className="flex items-center justify-center gap-3 bg-black border-y border-white/15 py-2 text-[11px] uppercase tracking-[0.3em] hover:bg-white hover:text-black transition-colors" data-testid="landing-watch-live"><span className="w-2 h-2 rounded-full bg-white animate-pulse" />On air now · Watch Alex & Sophie live 24/7</a>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative min-h-screen flex items-center pt-40 pb-16" data-testid="hero-section">
        {/* Background */}
        <div className="absolute inset-0 z-0">
          <div 
            className="absolute inset-0"
            data-testid="hero-nyse-facade"
            role="img"
            aria-label="New York Stock Exchange building facade on Wall Street"
            style={{
              backgroundImage: 'url(https://static.prod-images.emergentagent.com/jobs/124faf84-b842-4f7b-95ca-fb3a3b8d2989/images/1824e191b7a658d37b966f085be5fc8a2b84c4f60b061ca318938cbcc632adc1.jpeg)',
              backgroundSize: 'cover',
              backgroundPosition: 'center 35%',
              filter: 'grayscale(100%) brightness(0.75)'
            }}
          />
          <div className="absolute inset-0 bg-gradient-to-r from-black via-black/70 to-black/40"></div>
          <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-black to-transparent"></div>
        </div>

        <div className="relative z-10 max-w-7xl mx-auto px-6 lg:px-12 py-20">
          <div className="grid lg:grid-cols-2 gap-16 items-center">
            {/* Left Column - Text */}
            <div>
              {/* Main Heading */}
              <motion.h1 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.1 }}
                className="font-display text-4xl sm:text-5xl lg:text-6xl text-white leading-tight mb-6"
                data-testid="hero-heading"
              >
                WALL STREET TERMINAL.
                <span className="block text-white/60">MARKET INTELLIGENCE.</span>
              </motion.h1>

              <motion.p 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.2 }}
                className="text-white font-headline uppercase tracking-[0.2em] text-sm sm:text-base mb-10"
                data-testid="hero-tagline"
              >
                Where High Tech Meets High Touch
              </motion.p>

              {/* CTA Buttons */}
              <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.3 }}
                className="flex flex-wrap gap-4"
              >
                <Button 
                  onClick={login}
                  className="btn-primary px-8 py-4 rounded-sm text-sm flex items-center gap-2"
                  data-testid="hero-cta"
                >
                  <Play size={18} />
                  Start Creating
                </Button>
                <Button
                  onClick={() => (user ? navigate('/membership') : login('/membership'))}
                  variant="ghost"
                  className="lg:hidden btn-outline px-8 py-4 rounded-sm text-sm"
                  data-testid="hero-join-members-btn"
                >
                  Join the members
                </Button>
                <Button 
                  variant="ghost"
                  className="btn-outline px-8 py-4 rounded-sm text-sm flex items-center gap-2"
                  data-testid="learn-more-btn"
                >
                  Learn More
                  <ChevronRight size={18} />
                </Button>
              </motion.div>

              {/* Stats */}
              <motion.div 
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: 0.4 }}
                className="flex gap-12 mt-16"
              >
                {stats.map((stat, idx) => (
                  <div key={idx}>
                    <p className="font-mono text-3xl text-white">{stat.value}</p>
                    <p className="font-headline text-sm text-zinc-500 uppercase tracking-wider mt-1">{stat.label}</p>
                  </div>
                ))}
              </motion.div>
            </div>

            {/* Right Column - Live AI Hosts */}
            <motion.div
              initial={{ opacity: 0, x: 50 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.8, delay: 0.4 }}
              className="hidden lg:block"
            >
              <div className="bg-black/50 backdrop-blur-sm border border-white/10 rounded-sm p-6">
                <div className="flex items-center justify-between mb-6">
                  <div className="flex items-center gap-2">
                    <div className={`w-3 h-3 rounded-full ${isPlaying ? 'bg-white animate-pulse' : 'bg-zinc-600'}`}></div>
                    {isPlaying ? (
                      <span className="font-mono text-xs text-zinc-400 uppercase">Live Preview</span>
                    ) : (
                      <button
                        onClick={() => (user ? navigate('/membership') : login('/membership'))}
                        className="font-mono text-xs uppercase tracking-wider bg-white text-black px-3 py-1.5 hover:bg-zinc-200 transition-colors"
                        data-testid="hosts-join-members-btn"
                      >
                        Join the members
                      </button>
                    )}
                  </div>
                  <Button
                    onClick={() => setIsPlaying(!isPlaying)}
                    variant="ghost"
                    size="sm"
                    className="text-white hover:bg-white/10"
                  >
                    {isPlaying ? <Pause size={18} /> : <Play size={18} />}
                  </Button>
                </div>
                
                <LiveHostsPanel 
                  hosts={hosts}
                  activeSpeaker={activeSpeaker}
                  isPlaying={isPlaying}
                />

                <div className="mt-6 p-4 bg-white/5 rounded-sm">
                  <p className="font-body text-sm text-zinc-300 italic">
                    <AnimatePresence mode="wait">
                      <motion.span
                        key={activeSpeaker}
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -10 }}
                      >
                        {activeSpeaker === 'Alex Mercer' 
                          ? '"The convergence of AI and financial markets is creating unprecedented opportunities..."'
                          : '"But here\'s what most people miss—the real power shift is happening behind the scenes..."'}
                      </motion.span>
                    </AnimatePresence>
                  </p>
                </div>
              </div>
            </motion.div>
          </div>
          <MarketScreen />
        </div>
      </section>

      <KushKandaCountdown />
      <StudioSection />
      <MatchmakingPromo />

      {/* Features Section */}
      <section className="py-24 px-6 lg:px-12 bg-zinc-950">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="font-headline text-2xl lg:text-3xl text-white uppercase tracking-wider mb-4">
              Full Podcast Automation
            </h2>
            <p className="font-body text-zinc-400 max-w-2xl mx-auto">
              From topic selection to multi-platform publishing—all powered by AI.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((feature, idx) => (
              <motion.div
                key={idx}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: idx * 0.1 }}
                viewport={{ once: true }}
                className="p-6 bg-black border border-white/10 rounded-sm card-hover"
              >
                <feature.icon className="w-10 h-10 text-white mb-4" />
                <h3 className="font-headline text-lg text-white uppercase tracking-wide mb-2">
                  {feature.title}
                </h3>
                <p className="font-body text-sm text-zinc-400 leading-relaxed">
                  {feature.description}
                </p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Hosts Section - Full Width */}
      <section className="py-24 px-6 lg:px-12 bg-black">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="font-headline text-2xl lg:text-3xl text-white uppercase tracking-wider mb-4">
              Meet Your AI Hosts
            </h2>
            <p className="font-body text-zinc-400 max-w-2xl mx-auto">
              Alex Mercer and Sophie Kade—your dual-host AI analysts delivering 
              authoritative insights with cinematic storytelling.
            </p>
          </div>

          <div className="grid md:grid-cols-2 gap-8 max-w-4xl mx-auto">
            {hosts.map((host, idx) => (
              <motion.div
                key={idx}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: idx * 0.2 }}
                viewport={{ once: true }}
                className="text-center"
              >
                <div className="relative inline-block mb-6">
                  <AIAvatar
                    name={host.name}
                    role={host.role}
                    imageUrl={host.imageUrl}
                    isActive={true}
                    size="xl"
                  />
                </div>
                <p className="font-body text-zinc-400 max-w-xs mx-auto">
                  {host.description}
                </p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Demo Section */}
      <section className="py-24 px-6 lg:px-12 bg-zinc-950 border-t border-white/10">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-12">
            <h2 className="font-headline text-2xl lg:text-3xl text-white uppercase tracking-wider mb-4">
              Watch The AI In Action
            </h2>
          </div>

          <div className="bg-black border border-white/20 rounded-sm p-8">
            <div className="flex items-center justify-between mb-8">
              <div className="flex items-center gap-4">
                <Button
                  onClick={() => setIsPlaying(!isPlaying)}
                  className={`w-16 h-16 rounded-full flex items-center justify-center transition-all ${
                    isPlaying 
                      ? 'bg-white text-black' 
                      : 'bg-white/10 text-white border border-white/30 hover:bg-white hover:text-black'
                  }`}
                  data-testid="demo-play-btn"
                >
                  {isPlaying ? <Pause size={28} /> : <Play size={28} className="ml-1" />}
                </Button>
                <div>
                  <p className="font-headline text-white uppercase tracking-wide">Episode Preview</p>
                  <p className="font-mono text-xs text-zinc-500">AI Billionaires – How Power Is Being Rewritten</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Volume2 className="w-5 h-5 text-zinc-500" />
                <div className="w-24 h-1 bg-zinc-800 rounded-full">
                  <div className="w-2/3 h-full bg-white rounded-full"></div>
                </div>
              </div>
            </div>

            {/* Live Conversation Preview */}
            <div className="grid md:grid-cols-2 gap-6">
              {hosts.map((host, idx) => (
                <motion.div
                  key={idx}
                  className={`p-4 rounded-sm border transition-all ${
                    isPlaying && activeSpeaker === host.name
                      ? 'border-white/50 bg-white/5'
                      : 'border-white/10 bg-transparent'
                  }`}
                >
                  <div className="flex items-center gap-3 mb-3">
                    <AIAvatar
                      name={host.name}
                      role={host.role}
                      imageUrl={host.imageUrl}
                      isActive={isPlaying && activeSpeaker === host.name}
                      isSpeaking={isPlaying && activeSpeaker === host.name}
                      size="sm"
                    />
                    <div>
                      <p className="font-headline text-sm text-white uppercase">{host.name}</p>
                      {isPlaying && activeSpeaker === host.name && (
                        <motion.div
                          initial={{ opacity: 0 }}
                          animate={{ opacity: 1 }}
                          className="flex items-center gap-1"
                        >
                          <span className="w-2 h-2 bg-white rounded-full animate-pulse"></span>
                          <span className="font-mono text-xs text-white">Speaking</span>
                        </motion.div>
                      )}
                    </div>
                  </div>
                </motion.div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <LatestYouTube />
      <FollowerStrip />

      {/* CTA Section */}
      <section className="py-24 px-6 lg:px-12 bg-black border-t border-white/10">
        <div className="max-w-3xl mx-auto text-center">
          <h2 className="font-display text-3xl lg:text-4xl text-white mb-6">
            Ready to Automate Your <span className="text-white/60">Podcast Empire?</span>
          </h2>
          <p className="font-body text-zinc-400 mb-10">
            Join the future of content creation. Generate episodes, clips, and premium content—all with AI.
          </p>
          <Button 
            onClick={login}
            className="btn-primary px-12 py-4 rounded-sm text-lg"
            data-testid="final-cta"
          >
            Start Free
          </Button>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 px-6 border-t border-white/10">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Radio className="w-5 h-5 text-white" />
            <span className="font-display text-sm text-zinc-400">WALL STREET TERMINAL</span>
          </div>
          <p className="font-headline text-xs uppercase tracking-[0.25em] text-white" data-testid="footer-tagline">Where High Tech Meets High Touch.</p>
          <SocialLinks />
          <p className="font-mono text-xs text-zinc-600">© 2026 All rights reserved</p>
        </div>
      </footer>
    </div>
  );
};

export default Landing;
