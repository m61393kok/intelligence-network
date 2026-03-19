import React from 'react';
import { useAuth } from '../App';
import { Button } from '../components/ui/button';
import { motion } from 'framer-motion';
import { 
  Play, 
  Mic, 
  TrendingUp, 
  Zap, 
  ChevronRight,
  Sparkles,
  Radio,
  Crown
} from 'lucide-react';

const Landing = () => {
  const { user, login } = useAuth();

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
    <div className="min-h-screen bg-obsidian">
      {/* Navigation */}
      <nav className="glass-nav fixed top-0 left-0 right-0 z-50 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Radio className="w-6 h-6 text-gold" />
            <span className="font-display text-lg text-gold tracking-wide">WSI</span>
          </div>
          {user ? (
            <Button 
              onClick={() => window.location.href = '/dashboard'}
              className="btn-gold px-6 py-2 rounded-sm text-sm"
              data-testid="go-to-dashboard"
            >
              Dashboard
            </Button>
          ) : (
            <Button 
              onClick={login}
              className="btn-gold px-6 py-2 rounded-sm text-sm"
              data-testid="login-btn"
            >
              Get Started
            </Button>
          )}
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative min-h-screen flex items-center pt-20">
        {/* Background Image */}
        <div 
          className="absolute inset-0 z-0"
          style={{
            backgroundImage: 'url(https://images.unsplash.com/photo-1764735904830-28f8826828ca?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2NzB8MHwxfHNlYXJjaHwxfHx3YWxsJTIwc3RyZWV0JTIwYnVsbCUyMHN0YXR1ZSUyMG5pZ2h0fGVufDB8fHx8MTc3MzkwOTMxMnww&ixlib=rb-4.1.0&q=85)',
            backgroundSize: 'cover',
            backgroundPosition: 'center'
          }}
        >
          <div className="absolute inset-0 bg-gradient-to-r from-obsidian via-obsidian/95 to-obsidian/70"></div>
        </div>

        <div className="relative z-10 max-w-7xl mx-auto px-6 lg:px-12 py-20">
          <div className="max-w-3xl">
            {/* Badge */}
            <motion.div 
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6 }}
              className="inline-flex items-center gap-2 px-4 py-2 bg-gold/10 border border-gold/30 rounded-sm mb-8"
            >
              <Sparkles className="w-4 h-4 text-gold" />
              <span className="font-mono text-xs text-gold uppercase tracking-wider">AI-Powered Podcast Network</span>
            </motion.div>

            {/* Main Heading */}
            <motion.h1 
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.1 }}
              className="font-display text-4xl sm:text-5xl lg:text-6xl text-white leading-tight mb-6"
            >
              THE WALL STREET
              <span className="block text-gold">INTELLIGENCE</span>
            </motion.h1>

            {/* Subheading */}
            <motion.p 
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.2 }}
              className="font-body text-base lg:text-lg text-zinc-400 mb-10 max-w-xl leading-relaxed"
            >
              The autonomous AI podcast engine for elite listeners. 
              Generate scripts, viral clips, and premium content—24/7.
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
                className="btn-gold px-8 py-4 rounded-sm text-sm flex items-center gap-2"
                data-testid="hero-cta"
              >
                <Play size={18} />
                Start Creating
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
                  <p className="font-mono text-3xl text-gold">{stat.value}</p>
                  <p className="font-headline text-sm text-zinc-500 uppercase tracking-wider mt-1">{stat.label}</p>
                </div>
              ))}
            </motion.div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="py-24 px-6 lg:px-12 bg-card">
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
                className="p-6 bg-obsidian border border-white/10 rounded-sm card-hover"
              >
                <feature.icon className="w-10 h-10 text-gold mb-4" />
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

      {/* Hosts Section */}
      <section className="py-24 px-6 lg:px-12">
        <div className="max-w-7xl mx-auto">
          <div className="grid lg:grid-cols-2 gap-12 items-center">
            <div>
              <h2 className="font-headline text-2xl lg:text-3xl text-white uppercase tracking-wider mb-6">
                Meet Your AI Hosts
              </h2>
              <p className="font-body text-zinc-400 mb-8 leading-relaxed">
                Alex Mercer and Sophie Kade—your dual-host AI analysts delivering 
                authoritative insights with cinematic storytelling.
              </p>
              
              <div className="space-y-6">
                <div className="flex items-center gap-4 p-4 bg-card border border-white/10 rounded-sm">
                  <img 
                    src="https://images.unsplash.com/photo-1769636929231-3cd7f853d038?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA1NTZ8MHwxfHNlYXJjaHw0fHxidXNpbmVzcyUyMG1hbiUyMHBvcnRyYWl0JTIwZGFyayUyMHByb2Zlc3Npb25hbHxlbnwwfHx8fDE3NzM5MDkzMTZ8MA&ixlib=rb-4.1.0&q=85"
                    alt="Alex Mercer"
                    className="w-16 h-16 rounded-full object-cover border-2 border-gold/30"
                  />
                  <div>
                    <h4 className="font-headline text-white uppercase">Alex Mercer</h4>
                    <p className="font-mono text-xs text-zinc-500">Calm Strategic Analyst</p>
                  </div>
                </div>
                
                <div className="flex items-center gap-4 p-4 bg-card border border-white/10 rounded-sm">
                  <img 
                    src="https://images.unsplash.com/photo-1758599543125-0a927f1d7a3b?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjAzNDR8MHwxfHNlYXJjaHwxfHxidXNpbmVzcyUyMHdvbWFuJTIwcG9ydHJhaXQlMjBwcm9mZXNzaW9uYWwlMjBkYXJrfGVufDB8fHx8MTc3MzkwOTMxNnww&ixlib=rb-4.1.0&q=85"
                    alt="Sophie Kade"
                    className="w-16 h-16 rounded-full object-cover border-2 border-gold/30"
                  />
                  <div>
                    <h4 className="font-headline text-white uppercase">Sophie Kade</h4>
                    <p className="font-mono text-xs text-zinc-500">Sharp Provocative Analyst</p>
                  </div>
                </div>
              </div>
            </div>
            
            <div 
              className="relative h-96 rounded-sm overflow-hidden border border-white/10"
              style={{
                backgroundImage: 'url(https://images.unsplash.com/photo-1554941426-a965fb2b9258?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2OTV8MHwxfHNlYXJjaHw0fHxtb2Rlcm4lMjBwb2RjYXN0JTIwc3R1ZGlvJTIwZGFyayUyMG1pY3JvcGhvbmV8ZW58MHx8fHwxNzczOTA5MzEyfDA&ixlib=rb-4.1.0&q=85)',
                backgroundSize: 'cover',
                backgroundPosition: 'center'
              }}
            >
              <div className="absolute inset-0 bg-gradient-to-t from-obsidian via-transparent to-transparent"></div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-24 px-6 lg:px-12 bg-card border-t border-white/10">
        <div className="max-w-3xl mx-auto text-center">
          <h2 className="font-display text-3xl lg:text-4xl text-white mb-6">
            Ready to Automate Your <span className="text-gold">Podcast Empire?</span>
          </h2>
          <p className="font-body text-zinc-400 mb-10">
            Join the future of content creation. Generate episodes, clips, and premium content—all with AI.
          </p>
          <Button 
            onClick={login}
            className="btn-gold px-12 py-4 rounded-sm text-lg"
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
            <Radio className="w-5 h-5 text-gold" />
            <span className="font-display text-sm text-zinc-400">THE WALL STREET INTELLIGENCE</span>
          </div>
          <p className="font-mono text-xs text-zinc-600">© 2026 All rights reserved</p>
        </div>
      </footer>
    </div>
  );
};

export default Landing;
