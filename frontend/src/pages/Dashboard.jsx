import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { motion } from 'framer-motion';
import { 
  Mic, 
  FileText, 
  Scissors, 
  Crown,
  TrendingUp,
  Play,
  Plus,
  ArrowRight,
  Zap
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { WatchlistStrip } from '../components/gm/WatchlistStrip';
import { CoinStrip } from '../components/crypto/Widgets';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Dashboard = () => {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAnalytics();
  }, []);

  const fetchAnalytics = async () => {
    try {
      const response = await fetch(`${API}/analytics/overview`, {
        credentials: 'include'
      });
      if (response.ok) {
        const data = await response.json();
        setAnalytics(data);
      }
    } catch (error) {
      console.error('Failed to fetch analytics:', error);
    } finally {
      setLoading(false);
    }
  };

  const statCards = [
    { 
      label: 'Episodes', 
      value: analytics?.totals?.episodes || 0, 
      icon: Mic, 
      color: 'text-white',
      bg: 'bg-white/10',
      link: '/scripts'
    },
    { 
      label: 'Topics', 
      value: analytics?.totals?.topics || 0, 
      icon: TrendingUp, 
      color: 'text-zinc-300',
      bg: 'bg-zinc-700/30',
      link: '/topics'
    },
    { 
      label: 'Viral Clips', 
      value: analytics?.totals?.clips || 0, 
      icon: Scissors, 
      color: 'text-zinc-400',
      bg: 'bg-zinc-600/30',
      link: '/clips'
    },
    { 
      label: 'Premium Content', 
      value: analytics?.totals?.premium_content || 0, 
      icon: Crown, 
      color: 'text-zinc-200',
      bg: 'bg-zinc-500/20',
      link: '/premium'
    }
  ];

  const quickActions = [
    { label: 'Generate Topics', icon: TrendingUp, link: '/topics', desc: 'AI-powered trending topics' },
    { label: 'Create Episode', icon: FileText, link: '/scripts', desc: 'Full dual-host script' },
    { label: 'Extract Clips', icon: Scissors, link: '/clips', desc: 'Viral short-form content' },
    { label: 'Voice Studio', icon: Mic, link: '/voice', desc: 'AI voice generation' }
  ];

  return (
    <DashboardLayout>
      {/* Header */}
      <div className="p-6 lg:p-8 border-b border-white/10">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="dashboard-title">
              Command Center
            </h1>
            <p className="font-body text-zinc-400 mt-1">
              Your AI podcast automation dashboard
            </p>
          </div>
          <Link to="/topics">
            <Button className="btn-primary px-6 py-3 rounded-sm flex items-center gap-2" data-testid="new-episode-btn">
              <Plus size={18} />
              New Episode
            </Button>
          </Link>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8 space-y-8">
        <div className="grid xl:grid-cols-2 gap-6"><WatchlistStrip /><CoinStrip /></div>
        {/* Stats Grid */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {statCards.map((stat, idx) => (
            <motion.div
              key={idx}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: idx * 0.1 }}
            >
              <Link to={stat.link}>
                <Card className="bg-card border-white/10 hover:border-white/30 transition-colors cursor-pointer">
                  <CardContent className="p-6">
                    <div className={`w-12 h-12 rounded-sm ${stat.bg} flex items-center justify-center mb-4`}>
                      <stat.icon className={`w-6 h-6 ${stat.color}`} />
                    </div>
                    <p className="font-mono text-3xl text-white" data-testid={`stat-${stat.label.toLowerCase().replace(' ', '-')}`}>
                      {loading ? '—' : stat.value}
                    </p>
                    <p className="font-headline text-sm text-zinc-500 uppercase tracking-wider mt-1">
                      {stat.label}
                    </p>
                  </CardContent>
                </Card>
              </Link>
            </motion.div>
          ))}
        </div>

        {/* Quick Actions */}
        <div>
          <h2 className="font-headline text-lg text-white uppercase tracking-wider mb-4">
            Quick Actions
          </h2>
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4">
            {quickActions.map((action, idx) => (
              <motion.div
                key={idx}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, delay: 0.4 + idx * 0.1 }}
              >
                <Link to={action.link}>
                  <Card className="bg-card border-white/10 hover:border-white/30 transition-all cursor-pointer group">
                    <CardContent className="p-6 flex items-start gap-4">
                      <div className="w-10 h-10 rounded-sm bg-white/5 flex items-center justify-center group-hover:bg-white/10 transition-colors">
                        <action.icon className="w-5 h-5 text-zinc-400 group-hover:text-white transition-colors" />
                      </div>
                      <div className="flex-1">
                        <p className="font-body text-white group-hover:text-white transition-colors">
                          {action.label}
                        </p>
                        <p className="font-mono text-xs text-zinc-500 mt-1">
                          {action.desc}
                        </p>
                      </div>
                      <ArrowRight className="w-5 h-5 text-zinc-600 group-hover:text-white transition-colors" />
                    </CardContent>
                  </Card>
                </Link>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Recent Episodes */}
        <div className="grid lg:grid-cols-2 gap-6">
          <Card className="bg-card border-white/10">
            <CardHeader>
              <CardTitle className="font-headline text-white uppercase tracking-wider flex items-center gap-2">
                <Mic className="w-5 h-5 text-white" />
                Recent Episodes
              </CardTitle>
            </CardHeader>
            <CardContent>
              {analytics?.recent_episodes?.length > 0 ? (
                <div className="space-y-3">
                  {analytics.recent_episodes.map((episode, idx) => (
                    <div 
                      key={idx}
                      className="flex items-center justify-between p-4 bg-obsidian rounded-sm border border-white/5"
                    >
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-sm bg-white/10 flex items-center justify-center">
                          <Play className="w-4 h-4 text-white" />
                        </div>
                        <div>
                          <p className="font-body text-sm text-white truncate max-w-[200px]">
                            {episode.title}
                          </p>
                          <p className="font-mono text-xs text-zinc-500">
                            {new Date(episode.created_at).toLocaleDateString()}
                          </p>
                        </div>
                      </div>
                      <span className={`font-mono text-xs px-2 py-1 rounded-sm ${
                        episode.status === 'published' ? 'badge-success' : 
                        episode.status === 'draft' ? 'badge-warning' : 'badge-danger'
                      }`}>
                        {episode.status}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8">
                  <Mic className="w-12 h-12 text-zinc-700 mx-auto mb-3" />
                  <p className="font-body text-zinc-500">No episodes yet</p>
                  <Link to="/topics">
                    <Button className="mt-4 btn-outline px-4 py-2 rounded-sm text-sm">
                      Create First Episode
                    </Button>
                  </Link>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Workflow Guide */}
          <Card className="bg-card border-white/10">
            <CardHeader>
              <CardTitle className="font-headline text-white uppercase tracking-wider flex items-center gap-2">
                <Zap className="w-5 h-5 text-white" />
                Production Workflow
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {[
                  { step: 1, title: 'Generate Topics', desc: 'AI finds trending topics', link: '/topics' },
                  { step: 2, title: 'Create Script', desc: 'Dual-host dialogue generation', link: '/scripts' },
                  { step: 3, title: 'Extract Clips', desc: 'Viral short-form content', link: '/clips' },
                  { step: 4, title: 'Voice Generation', desc: 'AI narration with ElevenLabs', link: '/voice' },
                  { step: 5, title: 'Publish', desc: 'Multi-platform distribution', link: '/publishing' }
                ].map((item, idx) => (
                  <Link to={item.link} key={idx}>
                    <div className="flex items-center gap-4 p-3 rounded-sm hover:bg-white/5 transition-colors group cursor-pointer">
                      <div className="w-8 h-8 rounded-full bg-white/10 flex items-center justify-center">
                        <span className="font-mono text-sm text-white">{item.step}</span>
                      </div>
                      <div className="flex-1">
                        <p className="font-body text-white group-hover:text-white transition-colors">
                          {item.title}
                        </p>
                        <p className="font-mono text-xs text-zinc-500">{item.desc}</p>
                      </div>
                      <ArrowRight className="w-4 h-4 text-zinc-600 group-hover:text-white transition-colors" />
                    </div>
                  </Link>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Dashboard;
