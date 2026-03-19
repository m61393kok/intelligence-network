import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { motion } from 'framer-motion';
import { 
  BarChart3, 
  Mic,
  TrendingUp,
  Scissors,
  Crown,
  Users,
  Eye,
  Clock
} from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Analytics = () => {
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

  // Mock chart data
  const contentGrowth = [
    { name: 'Week 1', episodes: 2, clips: 8, premium: 1 },
    { name: 'Week 2', episodes: 3, clips: 15, premium: 2 },
    { name: 'Week 3', episodes: 5, clips: 25, premium: 3 },
    { name: 'Week 4', episodes: 7, clips: 35, premium: 5 },
  ];

  const platformDistribution = [
    { name: 'Spotify', value: 45 },
    { name: 'YouTube', value: 30 },
    { name: 'Apple', value: 15 },
    { name: 'TikTok', value: 10 },
  ];

  const stats = [
    { 
      label: 'Total Episodes', 
      value: analytics?.totals?.episodes || 0, 
      icon: Mic, 
      color: 'text-gold',
      change: '+12%'
    },
    { 
      label: 'Topics Generated', 
      value: analytics?.totals?.topics || 0, 
      icon: TrendingUp, 
      color: 'text-emerald-500',
      change: '+8%'
    },
    { 
      label: 'Viral Clips', 
      value: analytics?.totals?.clips || 0, 
      icon: Scissors, 
      color: 'text-amber-500',
      change: '+24%'
    },
    { 
      label: 'Premium Content', 
      value: analytics?.totals?.premium_content || 0, 
      icon: Crown, 
      color: 'text-rose-500',
      change: '+15%'
    }
  ];

  return (
    <DashboardLayout>
      {/* Header */}
      <div className="p-6 lg:p-8 border-b border-white/10">
        <div>
          <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="analytics-title">
            Analytics Dashboard
          </h1>
          <p className="font-body text-zinc-400 mt-1">
            Track your podcast network performance
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8 space-y-8">
        {/* Stats Grid */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {stats.map((stat, idx) => (
            <motion.div
              key={idx}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: idx * 0.1 }}
            >
              <Card className="bg-card border-white/10">
                <CardContent className="p-6">
                  <div className="flex items-center justify-between mb-4">
                    <stat.icon className={`w-8 h-8 ${stat.color}`} />
                    <span className="font-mono text-xs text-emerald-500">{stat.change}</span>
                  </div>
                  <p className="font-mono text-3xl text-white" data-testid={`analytics-${stat.label.toLowerCase().replace(' ', '-')}`}>
                    {loading ? '—' : stat.value}
                  </p>
                  <p className="font-headline text-sm text-zinc-500 uppercase tracking-wider mt-1">
                    {stat.label}
                  </p>
                </CardContent>
              </Card>
            </motion.div>
          ))}
        </div>

        {/* Charts Row */}
        <div className="grid lg:grid-cols-2 gap-6">
          {/* Content Growth Chart */}
          <Card className="bg-card border-white/10">
            <CardHeader>
              <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-gold" />
                Content Growth
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-[300px]">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={contentGrowth}>
                    <defs>
                      <linearGradient id="goldGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#FFD700" stopOpacity={0.3}/>
                        <stop offset="95%" stopColor="#FFD700" stopOpacity={0}/>
                      </linearGradient>
                      <linearGradient id="amberGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#F59E0B" stopOpacity={0.3}/>
                        <stop offset="95%" stopColor="#F59E0B" stopOpacity={0}/>
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#333" />
                    <XAxis 
                      dataKey="name" 
                      stroke="#666" 
                      tick={{ fill: '#666', fontSize: 12 }}
                    />
                    <YAxis 
                      stroke="#666" 
                      tick={{ fill: '#666', fontSize: 12 }}
                    />
                    <Tooltip 
                      contentStyle={{ 
                        backgroundColor: '#0A0A0A', 
                        border: '1px solid rgba(255,215,0,0.3)',
                        borderRadius: '4px'
                      }}
                      labelStyle={{ color: '#FFD700' }}
                    />
                    <Area 
                      type="monotone" 
                      dataKey="episodes" 
                      stroke="#FFD700" 
                      fillOpacity={1} 
                      fill="url(#goldGradient)" 
                    />
                    <Area 
                      type="monotone" 
                      dataKey="clips" 
                      stroke="#F59E0B" 
                      fillOpacity={1} 
                      fill="url(#amberGradient)" 
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>

          {/* Platform Distribution */}
          <Card className="bg-card border-white/10">
            <CardHeader>
              <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-gold" />
                Platform Distribution
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-[300px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={platformDistribution} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#333" horizontal={false} />
                    <XAxis type="number" stroke="#666" tick={{ fill: '#666', fontSize: 12 }} />
                    <YAxis 
                      dataKey="name" 
                      type="category" 
                      stroke="#666" 
                      tick={{ fill: '#999', fontSize: 12 }}
                      width={80}
                    />
                    <Tooltip 
                      contentStyle={{ 
                        backgroundColor: '#0A0A0A', 
                        border: '1px solid rgba(255,215,0,0.3)',
                        borderRadius: '4px'
                      }}
                      labelStyle={{ color: '#FFD700' }}
                    />
                    <Bar dataKey="value" fill="#FFD700" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Recent Activity & Engagement */}
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Recent Episodes */}
          <Card className="bg-card border-white/10 lg:col-span-2">
            <CardHeader>
              <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                <Mic className="w-4 h-4 text-gold" />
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
                      <div className="flex items-center gap-4">
                        <div className="w-10 h-10 rounded-sm bg-gold/10 flex items-center justify-center">
                          <Mic className="w-4 h-4 text-gold" />
                        </div>
                        <div>
                          <p className="font-body text-white truncate max-w-[300px]">
                            {episode.title}
                          </p>
                          <div className="flex items-center gap-3 mt-1">
                            <span className="font-mono text-xs text-zinc-500 flex items-center gap-1">
                              <Clock className="w-3 h-3" />
                              {new Date(episode.created_at).toLocaleDateString()}
                            </span>
                          </div>
                        </div>
                      </div>
                      <span className={`font-mono text-xs px-2 py-1 rounded-sm ${
                        episode.status === 'published' ? 'badge-success' : 
                        episode.status === 'draft' ? 'badge-warning' : 'bg-white/10'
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
                </div>
              )}
            </CardContent>
          </Card>

          {/* Engagement Metrics */}
          <Card className="bg-card border-white/10">
            <CardHeader>
              <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                <Eye className="w-4 h-4 text-gold" />
                Engagement
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="p-4 bg-obsidian rounded-sm border border-white/5">
                  <p className="font-mono text-xs text-zinc-500 uppercase mb-2">Total Views</p>
                  <p className="font-mono text-2xl text-white">—</p>
                  <p className="font-mono text-xs text-zinc-600 mt-1">Connect platforms</p>
                </div>
                
                <div className="p-4 bg-obsidian rounded-sm border border-white/5">
                  <p className="font-mono text-xs text-zinc-500 uppercase mb-2">Subscribers</p>
                  <p className="font-mono text-2xl text-white">—</p>
                  <p className="font-mono text-xs text-zinc-600 mt-1">Connect Patreon/Substack</p>
                </div>
                
                <div className="p-4 bg-obsidian rounded-sm border border-white/5">
                  <p className="font-mono text-xs text-zinc-500 uppercase mb-2">Avg Listen Time</p>
                  <p className="font-mono text-2xl text-white">—</p>
                  <p className="font-mono text-xs text-zinc-600 mt-1">Connect Spotify API</p>
                </div>
              </div>

              <div className="mt-4 p-3 bg-amber-500/10 border border-amber-500/20 rounded-sm">
                <p className="font-mono text-xs text-amber-500">
                  Connect platform APIs for real engagement data
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Analytics;
