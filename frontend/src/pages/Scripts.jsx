import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Textarea } from '../components/ui/textarea';
import { Input } from '../components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { ScrollArea } from '../components/ui/scroll-area';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { 
  FileText, 
  Sparkles, 
  RefreshCw,
  Copy,
  Download,
  Clock,
  Users,
  Mic
} from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Scripts = () => {
  const location = useLocation();
  const [episodes, setEpisodes] = useState([]);
  const [selectedEpisode, setSelectedEpisode] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  
  // Form state
  const [topicTitle, setTopicTitle] = useState('');
  const [topicDescription, setTopicDescription] = useState('');
  const [duration, setDuration] = useState('7');
  const [topicId, setTopicId] = useState(null);

  useEffect(() => {
    fetchEpisodes();
    
    // Pre-fill from topic if passed from Topics page
    if (location.state?.topic) {
      const topic = location.state.topic;
      setTopicTitle(topic.title);
      setTopicDescription(topic.description);
      setTopicId(topic.topic_id);
    }
  }, [location.state]);

  const fetchEpisodes = async () => {
    try {
      const response = await fetch(`${API}/episodes?limit=20`, {
        credentials: 'include'
      });
      if (response.ok) {
        const data = await response.json();
        setEpisodes(data.episodes);
        if (data.episodes.length > 0 && !selectedEpisode) {
          setSelectedEpisode(data.episodes[0]);
        }
      }
    } catch (error) {
      console.error('Failed to fetch episodes:', error);
    } finally {
      setLoading(false);
    }
  };

  const generateScript = async () => {
    if (!topicTitle.trim() || !topicDescription.trim()) {
      toast.error('Please provide topic title and description');
      return;
    }

    setGenerating(true);
    try {
      const response = await fetch(`${API}/episodes/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          topic_id: topicId,
          topic_title: topicTitle,
          topic_description: topicDescription,
          duration_minutes: parseInt(duration)
        })
      });
      
      if (response.ok) {
        const episode = await response.json();
        setEpisodes(prev => [episode, ...prev]);
        setSelectedEpisode(episode);
        setTopicTitle('');
        setTopicDescription('');
        setTopicId(null);
        toast.success('Episode script generated successfully');
      } else {
        const error = await response.json();
        toast.error(error.detail || 'Failed to generate script');
      }
    } catch (error) {
      console.error('Generation error:', error);
      toast.error('Failed to generate script');
    } finally {
      setGenerating(false);
    }
  };

  const copyScript = () => {
    if (selectedEpisode?.full_script) {
      navigator.clipboard.writeText(selectedEpisode.full_script);
      toast.success('Script copied to clipboard');
    }
  };

  const downloadScript = () => {
    if (selectedEpisode?.full_script) {
      const blob = new Blob([selectedEpisode.full_script], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${selectedEpisode.title.replace(/\s+/g, '_')}_script.txt`;
      a.click();
      URL.revokeObjectURL(url);
    }
  };

  return (
    <DashboardLayout>
      {/* Header */}
      <div className="p-6 lg:p-8 border-b border-white/10">
        <div>
          <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="scripts-title">
            Script Studio
          </h1>
          <p className="font-body text-zinc-400 mt-1">
            Generate cinematic dual-host podcast scripts
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8">
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Script Generator Panel */}
          <div className="lg:col-span-1 space-y-4">
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-white" />
                  Generate New Script
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <label className="font-mono text-xs text-zinc-500 uppercase block mb-2">
                    Episode Title
                  </label>
                  <Input
                    value={topicTitle}
                    onChange={(e) => setTopicTitle(e.target.value)}
                    placeholder="AI Billionaires – How Power Is Being Rewritten"
                    className="bg-obsidian border-white/10 text-white placeholder:text-zinc-600"
                    data-testid="topic-title-input"
                  />
                </div>
                
                <div>
                  <label className="font-mono text-xs text-zinc-500 uppercase block mb-2">
                    Topic Description
                  </label>
                  <Textarea
                    value={topicDescription}
                    onChange={(e) => setTopicDescription(e.target.value)}
                    placeholder="Describe what this episode should cover..."
                    className="bg-obsidian border-white/10 text-white placeholder:text-zinc-600 min-h-[100px]"
                    data-testid="topic-description-input"
                  />
                </div>

                <div>
                  <label className="font-mono text-xs text-zinc-500 uppercase block mb-2">
                    Duration (minutes)
                  </label>
                  <Select value={duration} onValueChange={setDuration}>
                    <SelectTrigger className="bg-obsidian border-white/10 text-white">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent className="bg-card border-white/10">
                      <SelectItem value="5">5 minutes</SelectItem>
                      <SelectItem value="7">7 minutes</SelectItem>
                      <SelectItem value="10">10 minutes</SelectItem>
                      <SelectItem value="15">15 minutes</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <Button 
                  onClick={generateScript}
                  disabled={generating || !topicTitle.trim()}
                  className="w-full btn-primary py-3 rounded-sm"
                  data-testid="generate-script-btn"
                >
                  {generating ? (
                    <>
                      <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                      Generating Script...
                    </>
                  ) : (
                    <>
                      <FileText className="w-4 h-4 mr-2" />
                      Generate Script
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>

            {/* Episodes List */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Episodes
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ScrollArea className="h-[300px]">
                  {loading ? (
                    <div className="flex justify-center py-8">
                      <div className="w-6 h-6 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                    </div>
                  ) : episodes.length > 0 ? (
                    <div className="space-y-2">
                      {episodes.map((ep) => (
                        <button
                          key={ep.episode_id}
                          onClick={() => setSelectedEpisode(ep)}
                          className={`w-full text-left p-3 rounded-sm transition-colors ${
                            selectedEpisode?.episode_id === ep.episode_id
                              ? 'bg-white/10 border border-white/30'
                              : 'bg-obsidian border border-white/5 hover:border-white/20'
                          }`}
                        >
                          <p className="font-body text-sm text-white truncate">{ep.title}</p>
                          <p className="font-mono text-xs text-zinc-500 mt-1">
                            {new Date(ep.created_at).toLocaleDateString()}
                          </p>
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p className="text-center text-zinc-500 py-8 font-body text-sm">
                      No episodes yet
                    </p>
                  )}
                </ScrollArea>
              </CardContent>
            </Card>
          </div>

          {/* Script Viewer */}
          <div className="lg:col-span-2">
            <Card className="bg-card border-white/10 h-full">
              {selectedEpisode ? (
                <>
                  <CardHeader className="border-b border-white/10">
                    <div className="flex items-start justify-between">
                      <div>
                        <CardTitle className="font-headline text-xl text-white uppercase tracking-wide">
                          {selectedEpisode.title}
                        </CardTitle>
                        <div className="flex items-center gap-4 mt-2">
                          <div className="flex items-center gap-1 text-zinc-500">
                            <Users className="w-4 h-4" />
                            <span className="font-mono text-xs">{selectedEpisode.hosts?.join(', ')}</span>
                          </div>
                          <div className="flex items-center gap-1 text-zinc-500">
                            <Clock className="w-4 h-4" />
                            <span className="font-mono text-xs">
                              {new Date(selectedEpisode.created_at).toLocaleString()}
                            </span>
                          </div>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <Button 
                          variant="ghost" 
                          size="sm"
                          onClick={copyScript}
                          className="text-zinc-400 hover:text-white"
                        >
                          <Copy className="w-4 h-4" />
                        </Button>
                        <Button 
                          variant="ghost" 
                          size="sm"
                          onClick={downloadScript}
                          className="text-zinc-400 hover:text-white"
                        >
                          <Download className="w-4 h-4" />
                        </Button>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="p-0">
                    <ScrollArea className="h-[600px]">
                      <div className="p-6">
                        <pre className="font-body text-sm text-zinc-300 whitespace-pre-wrap leading-relaxed">
                          {selectedEpisode.full_script}
                        </pre>
                      </div>
                    </ScrollArea>
                  </CardContent>
                </>
              ) : (
                <CardContent className="flex flex-col items-center justify-center h-[600px]">
                  <Mic className="w-16 h-16 text-zinc-700 mb-4" />
                  <h3 className="font-headline text-xl text-white uppercase mb-2">No Script Selected</h3>
                  <p className="font-body text-zinc-500 text-center max-w-md">
                    Generate a new script or select an existing episode to view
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

export default Scripts;
