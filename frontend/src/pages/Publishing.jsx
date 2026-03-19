import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Checkbox } from '../components/ui/checkbox';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Badge } from '../components/ui/badge';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { 
  Send, 
  Play,
  Music,
  Youtube,
  Radio,
  RefreshCw,
  ExternalLink,
  Check,
  Clock
} from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Platform icons mapping
const platformIcons = {
  'Spotify': Radio,
  'Apple Podcasts': Music,
  'YouTube': Youtube,
  'TikTok': Play,
  'X': ExternalLink,
  'LinkedIn': ExternalLink,
  'YouTube Shorts': Youtube
};

const Publishing = () => {
  const [episodes, setEpisodes] = useState([]);
  const [publishQueue, setPublishQueue] = useState([]);
  const [selectedEpisode, setSelectedEpisode] = useState('');
  const [selectedPlatforms, setSelectedPlatforms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [publishing, setPublishing] = useState(false);

  const platforms = [
    { id: 'Spotify', label: 'Spotify', type: 'podcast' },
    { id: 'Apple Podcasts', label: 'Apple Podcasts', type: 'podcast' },
    { id: 'YouTube', label: 'YouTube', type: 'video' },
    { id: 'TikTok', label: 'TikTok', type: 'short' },
    { id: 'X', label: 'X (Twitter)', type: 'short' },
    { id: 'LinkedIn', label: 'LinkedIn', type: 'short' },
    { id: 'YouTube Shorts', label: 'YouTube Shorts', type: 'short' }
  ];

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [episodesRes, queueRes] = await Promise.all([
        fetch(`${API}/episodes?limit=20`, { credentials: 'include' }),
        fetch(`${API}/publish/queue?limit=20`, { credentials: 'include' })
      ]);
      
      if (episodesRes.ok) {
        const data = await episodesRes.json();
        setEpisodes(data.episodes);
      }
      
      if (queueRes.ok) {
        const data = await queueRes.json();
        setPublishQueue(data.queue);
      }
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  };

  const togglePlatform = (platformId) => {
    setSelectedPlatforms(prev =>
      prev.includes(platformId)
        ? prev.filter(p => p !== platformId)
        : [...prev, platformId]
    );
  };

  const publishEpisode = async () => {
    if (!selectedEpisode || selectedPlatforms.length === 0) {
      toast.error('Please select an episode and at least one platform');
      return;
    }

    setPublishing(true);
    try {
      const response = await fetch(`${API}/publish`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          episode_id: selectedEpisode,
          platforms: selectedPlatforms
        })
      });
      
      if (response.ok) {
        const data = await response.json();
        toast.success('Episode queued for publishing');
        setSelectedPlatforms([]);
        fetchData(); // Refresh queue
      } else {
        const error = await response.json();
        toast.error(error.detail || 'Failed to queue publishing');
      }
    } catch (error) {
      console.error('Publishing error:', error);
      toast.error('Failed to queue publishing');
    } finally {
      setPublishing(false);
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
        <div>
          <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="publishing-title">
            Publishing Hub
          </h1>
          <p className="font-body text-zinc-400 mt-1">
            Distribute your content across multiple platforms
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8">
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Publishing Panel */}
          <div className="lg:col-span-2 space-y-6">
            {/* Episode Selection */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Select Episode to Publish
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Select value={selectedEpisode} onValueChange={setSelectedEpisode}>
                  <SelectTrigger className="bg-obsidian border-white/10 text-white">
                    <SelectValue placeholder="Choose an episode" />
                  </SelectTrigger>
                  <SelectContent className="bg-card border-white/10">
                    {episodes.map((ep) => (
                      <SelectItem key={ep.episode_id} value={ep.episode_id}>
                        <div className="flex items-center gap-2">
                          <span>{ep.title}</span>
                          <Badge className={`text-xs ${
                            ep.status === 'published' ? 'badge-success' : 
                            ep.status === 'publishing' ? 'badge-warning' : 'bg-white/10'
                          }`}>
                            {ep.status}
                          </Badge>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </CardContent>
            </Card>

            {/* Platforms Selection */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Select Platforms
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid md:grid-cols-2 gap-3">
                  {platforms.map((platform) => {
                    const Icon = platformIcons[platform.id] || Send;
                    const isSelected = selectedPlatforms.includes(platform.id);
                    
                    return (
                      <button
                        key={platform.id}
                        onClick={() => togglePlatform(platform.id)}
                        className={`flex items-center gap-3 p-4 rounded-sm border transition-colors ${
                          isSelected 
                            ? 'bg-white/10 border-white/30 text-white' 
                            : 'bg-obsidian border-white/10 text-zinc-400 hover:border-white/20'
                        }`}
                      >
                        <div className={`w-10 h-10 rounded-sm flex items-center justify-center ${
                          isSelected ? 'bg-white/20' : 'bg-white/5'
                        }`}>
                          <Icon className="w-5 h-5" />
                        </div>
                        <div className="flex-1 text-left">
                          <p className={`font-body ${isSelected ? 'text-white' : 'text-zinc-300'}`}>
                            {platform.label}
                          </p>
                          <p className="font-mono text-xs text-zinc-500 capitalize">
                            {platform.type} content
                          </p>
                        </div>
                        {isSelected && (
                          <Check className="w-5 h-5 text-white" />
                        )}
                      </button>
                    );
                  })}
                </div>

                <div className="mt-6 flex justify-end">
                  <Button 
                    onClick={publishEpisode}
                    disabled={publishing || !selectedEpisode || selectedPlatforms.length === 0}
                    className="btn-primary px-8 py-3 rounded-sm"
                    data-testid="publish-btn"
                  >
                    {publishing ? (
                      <>
                        <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                        Queueing...
                      </>
                    ) : (
                      <>
                        <Send className="w-4 h-4 mr-2" />
                        Queue for Publishing
                      </>
                    )}
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* API Configuration Notice */}
            <Card className="bg-zinc-500/10 border-amber-500/30">
              <CardContent className="p-4">
                <p className="font-mono text-sm text-zinc-400">
                  <strong>Note:</strong> Actual publishing requires platform API credentials. 
                  Currently, episodes are queued for manual publishing or future automation.
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Publishing Queue */}
          <div className="lg:col-span-1">
            <Card className="bg-card border-white/10 sticky top-4">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                  <Clock className="w-4 h-4 text-white" />
                  Publishing Queue
                </CardTitle>
              </CardHeader>
              <CardContent>
                {loading ? (
                  <div className="flex justify-center py-8">
                    <div className="w-6 h-6 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                  </div>
                ) : publishQueue.length > 0 ? (
                  <div className="space-y-3">
                    {publishQueue.map((item, idx) => (
                      <motion.div
                        key={item.publish_id}
                        initial={{ opacity: 0, x: 20 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ duration: 0.3, delay: idx * 0.05 }}
                        className="p-3 bg-obsidian rounded-sm border border-white/5"
                      >
                        <p className="font-body text-sm text-white truncate mb-2">
                          {getEpisodeTitle(item.episode_id)}
                        </p>
                        <div className="flex flex-wrap gap-1 mb-2">
                          {item.platforms.map((p, i) => (
                            <Badge key={i} className="bg-white/10 text-xs font-mono">
                              {p}
                            </Badge>
                          ))}
                        </div>
                        <div className="flex items-center justify-between">
                          <Badge className={`text-xs ${
                            item.status === 'published' ? 'badge-success' : 
                            item.status === 'failed' ? 'badge-danger' : 'badge-warning'
                          }`}>
                            {item.status}
                          </Badge>
                          <span className="font-mono text-xs text-zinc-600">
                            {new Date(item.created_at).toLocaleDateString()}
                          </span>
                        </div>
                      </motion.div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-8">
                    <Send className="w-12 h-12 text-zinc-700 mx-auto mb-3" />
                    <p className="font-body text-sm text-zinc-500">
                      No items in queue
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Publishing;
