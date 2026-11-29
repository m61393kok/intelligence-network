import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { ScrollArea } from '../components/ui/scroll-area';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { 
  Crown, 
  Sparkles, 
  RefreshCw,
  Lock,
  BookOpen,
  Lightbulb,
  CheckCircle
} from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const VaultUpsell = () => (
  <Card className="bg-white text-black border-white rounded-none" data-testid="vault-upsell">
    <CardContent className="p-6 space-y-4">
      <div className="flex items-center gap-2"><Lock className="w-4 h-4" /><span className="text-xs uppercase tracking-[0.3em]">Members only</span></div>
      <p className="text-lg font-bold leading-snug">Deep dives, frameworks and hidden insights are reserved for Insider and Inner Circle members.</p>
      <Link to="/membership" data-testid="vault-upsell-btn"
        className="inline-flex items-center gap-2 bg-black text-white px-5 py-3 text-xs uppercase tracking-[0.2em] hover:bg-zinc-800 transition-colors">
        <Crown className="w-4 h-4" /> Unlock the Vault
      </Link>
    </CardContent>
  </Card>
);

const LockedViewer = ({ content }) => (
  <div className="p-6 h-[600px] flex flex-col" data-testid="premium-content-locked">
    <p className="font-body text-zinc-300 leading-relaxed">{content.deep_dive}…</p>
    <div className="relative flex-1 mt-4 overflow-hidden">
      <div className="space-y-3 blur-sm select-none opacity-40" aria-hidden>
        {Array.from({ length: 8 }).map((_, i) => <div key={i} className="h-4 bg-zinc-700" style={{ width: `${95 - (i % 3) * 15}%` }} />)}
      </div>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center gap-4 bg-gradient-to-b from-transparent to-black">
        <Lock className="w-10 h-10 text-white" />
        <p className="text-white font-headline uppercase tracking-wider">
          {content.frameworks_count} frameworks · {content.insights_count} hidden insights locked
        </p>
        <Link to="/membership" data-testid="locked-unlock-btn"
          className="bg-white text-black px-6 py-3 text-xs uppercase tracking-[0.2em] hover:bg-zinc-200 transition-colors">
          Become a member
        </Link>
      </div>
    </div>
  </div>
);

const Premium = () => {
  const [episodes, setEpisodes] = useState([]);
  const [premiumContent, setPremiumContent] = useState([]);
  const [selectedEpisode, setSelectedEpisode] = useState('');
  const [selectedContent, setSelectedContent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [hasAccess, setHasAccess] = useState(true);
  const [isAdmin, setIsAdmin] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [episodesRes, premiumRes] = await Promise.all([
        fetch(`${API}/episodes?limit=20`, { credentials: 'include' }),
        fetch(`${API}/premium?limit=20`, { credentials: 'include' })
      ]);
      
      if (episodesRes.ok) {
        const data = await episodesRes.json();
        setEpisodes(data.episodes);
        if (data.episodes.length > 0) {
          setSelectedEpisode(data.episodes[0].episode_id);
        }
      }
      
      if (premiumRes.ok) {
        const data = await premiumRes.json();
        setPremiumContent(data.content);
        setHasAccess(data.has_access);
        setIsAdmin(data.is_admin);
        if (data.content.length > 0) {
          setSelectedContent(data.content[0]);
        }
      }
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  };

  const generatePremium = async () => {
    if (!selectedEpisode) {
      toast.error('Please select an episode');
      return;
    }

    setGenerating(true);
    try {
      const response = await fetch(`${API}/premium/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          episode_id: selectedEpisode
        })
      });
      
      if (response.ok) {
        const content = await response.json();
        setPremiumContent(prev => [content, ...prev]);
        setSelectedContent(content);
        toast.success('Premium deep dive generated');
      } else {
        const error = await response.json();
        toast.error(error.detail || 'Failed to generate premium content');
      }
    } catch (error) {
      console.error('Generation error:', error);
      toast.error('Failed to generate premium content');
    } finally {
      setGenerating(false);
    }
  };

  const getEpisodeTitle = (episodeId) => {
    const episode = episodes.find(e => e.episode_id === episodeId);
    return episode?.title || 'Unknown Episode';
  };

  return (
    <DashboardLayout>
      {/* Header */}
      <div className="p-6 lg:p-8 border-b border-white/10">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl lg:text-3xl text-white flex items-center gap-3" data-testid="premium-title">
              <Crown className="w-8 h-8 text-white" />
              Premium Vault
            </h1>
            <p className="font-body text-zinc-400 mt-1">
              Exclusive deep-dive content for subscribers
            </p>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8">
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Generation Panel */}
          <div className="lg:col-span-1 space-y-4">
            {!hasAccess && !loading && <VaultUpsell />}
            {isAdmin && (
            <Card className="bg-card border-white/10" data-testid="premium-generate-card">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-white" />
                  Generate Deep Dive
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <label className="font-mono text-xs text-zinc-500 uppercase block mb-2">
                    Select Episode
                  </label>
                  <Select value={selectedEpisode} onValueChange={setSelectedEpisode}>
                    <SelectTrigger className="bg-obsidian border-white/10 text-white">
                      <SelectValue placeholder="Choose an episode" />
                    </SelectTrigger>
                    <SelectContent className="bg-card border-white/10">
                      {episodes.map((ep) => (
                        <SelectItem key={ep.episode_id} value={ep.episode_id}>
                          {ep.title}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <Button 
                  onClick={generatePremium}
                  disabled={generating || !selectedEpisode}
                  className="w-full btn-primary py-3 rounded-sm"
                  data-testid="generate-premium-btn"
                >
                  {generating ? (
                    <>
                      <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                      Generating...
                    </>
                  ) : (
                    <>
                      <Crown className="w-4 h-4 mr-2" />
                      Generate Premium Content
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>
            )}

            {/* Content List */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Premium Content
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ScrollArea className="h-[300px]">
                  {loading ? (
                    <div className="flex justify-center py-8">
                      <div className="w-6 h-6 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                    </div>
                  ) : premiumContent.length > 0 ? (
                    <div className="space-y-2">
                      {premiumContent.map((content) => (
                        <button
                          key={content.content_id}
                          data-testid={`premium-item-${content.content_id}`}
                          onClick={() => setSelectedContent(content)}
                          className={`w-full text-left p-3 rounded-sm transition-colors ${
                            selectedContent?.content_id === content.content_id
                              ? 'bg-white/10 border border-white/30'
                              : 'bg-obsidian border border-white/5 hover:border-white/20'
                          }`}
                        >
                          <div className="flex items-center gap-2 mb-1">
                            <Lock className="w-3 h-3 text-white" />
                            <Badge className="bg-white/10 text-white text-xs font-mono">
                              PREMIUM
                            </Badge>
                          </div>
                          <p className="font-body text-sm text-white truncate">{content.title}</p>
                          <p className="font-mono text-xs text-zinc-500 mt-1">
                            {new Date(content.created_at).toLocaleDateString()}
                          </p>
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p className="text-center text-zinc-500 py-8 font-body text-sm">
                      No premium content yet
                    </p>
                  )}
                </ScrollArea>
              </CardContent>
            </Card>
          </div>

          {/* Content Viewer */}
          <div className="lg:col-span-2">
            <Card className="bg-card border-white/10 h-full">
              {selectedContent ? (
                <>
                  <CardHeader className="border-b border-white/10">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center gap-2 mb-2">
                          <Crown className="w-5 h-5 text-white" />
                          <Badge className="bg-white/10 text-white font-mono text-xs">
                            PREMIUM DEEP DIVE
                          </Badge>
                        </div>
                        <CardTitle className="font-headline text-xl text-white uppercase tracking-wide">
                          {selectedContent.title}
                        </CardTitle>
                        <p className="font-mono text-xs text-zinc-500 mt-2">
                          Based on: {getEpisodeTitle(selectedContent.episode_id)}
                        </p>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="p-0">
                    {selectedContent.locked ? <LockedViewer content={selectedContent} /> : (
                    <ScrollArea className="h-[600px]" data-testid="premium-content-unlocked">
                      <div className="p-6 space-y-8">
                        {/* Deep Dive Content */}
                        <div>
                          <div className="flex items-center gap-2 mb-4">
                            <BookOpen className="w-5 h-5 text-white" />
                            <h3 className="font-headline text-lg text-white uppercase tracking-wide">
                              Deep Dive Analysis
                            </h3>
                          </div>
                          <div className="prose prose-invert max-w-none">
                            <p className="font-body text-zinc-300 leading-relaxed whitespace-pre-wrap">
                              {selectedContent.deep_dive}
                            </p>
                          </div>
                        </div>

                        {/* Frameworks */}
                        {selectedContent.frameworks?.length > 0 && (
                          <div>
                            <div className="flex items-center gap-2 mb-4">
                              <Lightbulb className="w-5 h-5 text-white" />
                              <h3 className="font-headline text-lg text-white uppercase tracking-wide">
                                Actionable Frameworks
                              </h3>
                            </div>
                            <div className="space-y-3">
                              {selectedContent.frameworks.map((framework, idx) => (
                                <div 
                                  key={idx}
                                  className="p-4 bg-obsidian rounded-sm border border-white/10"
                                >
                                  <div className="flex items-start gap-3">
                                    <span className="font-mono text-white text-sm">{idx + 1}.</span>
                                    <p className="font-body text-zinc-300">{framework}</p>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Insights */}
                        {selectedContent.insights?.length > 0 && (
                          <div>
                            <div className="flex items-center gap-2 mb-4">
                              <CheckCircle className="w-5 h-5 text-zinc-300" />
                              <h3 className="font-headline text-lg text-white uppercase tracking-wide">
                                Hidden Insights
                              </h3>
                            </div>
                            <div className="space-y-2">
                              {selectedContent.insights.map((insight, idx) => (
                                <div 
                                  key={idx}
                                  className="flex items-start gap-3 p-3 bg-zinc-600/5 border border-emerald-500/20 rounded-sm"
                                >
                                  <CheckCircle className="w-4 h-4 text-zinc-300 mt-0.5 flex-shrink-0" />
                                  <p className="font-body text-sm text-zinc-300">{insight}</p>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </ScrollArea>
                    )}
                  </CardContent>
                </>
              ) : (
                <CardContent className="flex flex-col items-center justify-center h-[600px]">
                  <Crown className="w-16 h-16 text-zinc-700 mb-4" />
                  <h3 className="font-headline text-xl text-white uppercase mb-2">No Content Selected</h3>
                  <p className="font-body text-zinc-500 text-center max-w-md">
                    Select a deep dive from the list to read it
                  </p>
                </CardContent>
              )}
            </Card>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Premium;
