import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { ScrollArea } from '../components/ui/scroll-area';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { 
  Scissors, 
  Sparkles, 
  RefreshCw,
  Copy,
  Hash,
  Zap,
  Video
} from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Clips = () => {
  const [episodes, setEpisodes] = useState([]);
  const [clips, setClips] = useState([]);
  const [selectedEpisode, setSelectedEpisode] = useState('');
  const [clipCount, setClipCount] = useState('5');
  const [loading, setLoading] = useState(true);
  const [extracting, setExtracting] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [episodesRes, clipsRes] = await Promise.all([
        fetch(`${API}/episodes?limit=20`, { credentials: 'include' }),
        fetch(`${API}/clips?limit=50`, { credentials: 'include' })
      ]);
      
      if (episodesRes.ok) {
        const data = await episodesRes.json();
        setEpisodes(data.episodes);
        if (data.episodes.length > 0) {
          setSelectedEpisode(data.episodes[0].episode_id);
        }
      }
      
      if (clipsRes.ok) {
        const data = await clipsRes.json();
        setClips(data.clips);
      }
    } catch (error) {
      console.error('Failed to fetch data:', error);
    } finally {
      setLoading(false);
    }
  };

  const extractClips = async () => {
    if (!selectedEpisode) {
      toast.error('Please select an episode');
      return;
    }

    setExtracting(true);
    try {
      const response = await fetch(`${API}/clips/extract`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          episode_id: selectedEpisode,
          clip_count: parseInt(clipCount)
        })
      });
      
      if (response.ok) {
        const data = await response.json();
        setClips(prev => [...data.clips, ...prev]);
        toast.success(`Extracted ${data.clips.length} viral clips`);
      } else {
        const error = await response.json();
        toast.error(error.detail || 'Failed to extract clips');
      }
    } catch (error) {
      console.error('Extraction error:', error);
      toast.error('Failed to extract clips');
    } finally {
      setExtracting(false);
    }
  };

  const copyClip = (clip) => {
    const text = `${clip.hook}\n\n${clip.script}\n\n${clip.hashtags.map(h => '#' + h).join(' ')}`;
    navigator.clipboard.writeText(text);
    toast.success('Clip copied to clipboard');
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
            <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="clips-title">
              Clip Lab
            </h1>
            <p className="font-body text-zinc-400 mt-1">
              Extract viral short-form clips from your episodes
            </p>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8">
        {/* Extract Panel */}
        <Card className="bg-card border-white/10 mb-8">
          <CardContent className="p-6">
            <div className="flex flex-col lg:flex-row gap-4 items-end">
              <div className="flex-1">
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
              
              <div className="w-32">
                <label className="font-mono text-xs text-zinc-500 uppercase block mb-2">
                  Clips
                </label>
                <Select value={clipCount} onValueChange={setClipCount}>
                  <SelectTrigger className="bg-obsidian border-white/10 text-white">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent className="bg-card border-white/10">
                    <SelectItem value="3">3 clips</SelectItem>
                    <SelectItem value="5">5 clips</SelectItem>
                    <SelectItem value="7">7 clips</SelectItem>
                    <SelectItem value="10">10 clips</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <Button 
                onClick={extractClips}
                disabled={extracting || !selectedEpisode}
                className="btn-primary px-6 py-3 rounded-sm"
                data-testid="extract-clips-btn"
              >
                {extracting ? (
                  <>
                    <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                    Extracting...
                  </>
                ) : (
                  <>
                    <Scissors className="w-4 h-4 mr-2" />
                    Extract Clips
                  </>
                )}
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Clips Grid */}
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <div className="w-8 h-8 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
          </div>
        ) : clips.length > 0 ? (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {clips.map((clip, idx) => (
              <motion.div
                key={clip.clip_id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, delay: idx * 0.05 }}
              >
                <Card className="bg-card border-white/10 hover:border-white/30 transition-colors h-full">
                  <CardHeader className="pb-2">
                    <div className="flex items-start justify-between">
                      <Badge className="bg-zinc-500/10 text-zinc-400 font-mono text-xs">
                        <Video className="w-3 h-3 mr-1" />
                        {clip.duration}s
                      </Badge>
                      <Button 
                        variant="ghost" 
                        size="sm"
                        onClick={() => copyClip(clip)}
                        className="text-zinc-400 hover:text-white"
                      >
                        <Copy className="w-4 h-4" />
                      </Button>
                    </div>
                    <CardTitle className="font-headline text-lg text-white uppercase tracking-wide mt-2">
                      {clip.clip_title}
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    {/* Hook */}
                    <div className="mb-4">
                      <div className="flex items-center gap-2 mb-2">
                        <Zap className="w-4 h-4 text-white" />
                        <span className="font-mono text-xs text-white uppercase">Hook</span>
                      </div>
                      <p className="font-body text-sm text-white italic">
                        "{clip.hook}"
                      </p>
                    </div>

                    {/* Script Preview */}
                    <div className="mb-4">
                      <p className="font-body text-sm text-zinc-400 line-clamp-3">
                        {clip.script}
                      </p>
                    </div>

                    {/* Hashtags */}
                    <div className="flex flex-wrap gap-2">
                      {clip.hashtags.slice(0, 5).map((tag, i) => (
                        <span 
                          key={i}
                          className="inline-flex items-center text-xs font-mono text-zinc-500 bg-white/5 px-2 py-1 rounded-sm"
                        >
                          <Hash className="w-3 h-3 mr-1" />
                          {tag}
                        </span>
                      ))}
                    </div>

                    {/* Episode Reference */}
                    <div className="mt-4 pt-4 border-t border-white/10">
                      <p className="font-mono text-xs text-zinc-600 truncate">
                        From: {getEpisodeTitle(clip.episode_id)}
                      </p>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>
        ) : (
          <Card className="bg-card border-white/10">
            <CardContent className="py-20 text-center">
              <Video className="w-16 h-16 text-zinc-700 mx-auto mb-4" />
              <h3 className="font-headline text-xl text-white uppercase mb-2">No Clips Yet</h3>
              <p className="font-body text-zinc-500 mb-6">
                Select an episode and extract viral clips for social media
              </p>
            </CardContent>
          </Card>
        )}
      </div>
    </DashboardLayout>
  );
};

export default Clips;
