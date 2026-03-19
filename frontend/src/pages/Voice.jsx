import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Textarea } from '../components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Slider } from '../components/ui/slider';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { 
  Mic, 
  Play,
  Pause,
  RefreshCw,
  Download,
  Volume2,
  Settings
} from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Voice = () => {
  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState('');
  const [text, setText] = useState('');
  const [stability, setStability] = useState([0.5]);
  const [similarity, setSimilarity] = useState([0.75]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [audioUrl, setAudioUrl] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const audioRef = React.useRef(null);

  useEffect(() => {
    fetchVoices();
  }, []);

  const fetchVoices = async () => {
    try {
      const response = await fetch(`${API}/voices`, {
        credentials: 'include'
      });
      if (response.ok) {
        const data = await response.json();
        setVoices(data.voices);
        if (data.voices.length > 0) {
          setSelectedVoice(data.voices[0].voice_id);
        }
      }
    } catch (error) {
      console.error('Failed to fetch voices:', error);
    } finally {
      setLoading(false);
    }
  };

  const generateAudio = async () => {
    if (!text.trim()) {
      toast.error('Please enter text to generate');
      return;
    }

    if (!selectedVoice) {
      toast.error('Please select a voice');
      return;
    }

    setGenerating(true);
    try {
      const response = await fetch(`${API}/tts/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          text: text,
          voice_id: selectedVoice,
          stability: stability[0],
          similarity_boost: similarity[0]
        })
      });
      
      if (response.ok) {
        const data = await response.json();
        setAudioUrl(data.audio_url);
        toast.success('Audio generated successfully');
      } else {
        const error = await response.json();
        toast.error(error.detail || 'Failed to generate audio');
      }
    } catch (error) {
      console.error('Generation error:', error);
      toast.error('Failed to generate audio');
    } finally {
      setGenerating(false);
    }
  };

  const togglePlayback = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  const downloadAudio = () => {
    if (audioUrl) {
      const a = document.createElement('a');
      a.href = audioUrl;
      a.download = 'wsi_audio.mp3';
      a.click();
    }
  };

  const sampleTexts = [
    {
      label: 'Alex - Strategic Opening',
      text: "In the next decade, the world's wealthiest will not be those with traditional assets—they will be those who control the AI that controls everything."
    },
    {
      label: 'Sophie - Provocative Insight',
      text: "But the hidden dynamics are far more interesting. Only a few insiders actually control the algorithms powering financial markets, supply chains, and predictive intelligence."
    },
    {
      label: 'Intel Drop',
      text: "Here's the part no one talks about: a handful of AI labs are developing systems that can predict market shifts before they happen, creating near-perfect arbitrage opportunities."
    }
  ];

  return (
    <DashboardLayout>
      {/* Header */}
      <div className="p-6 lg:p-8 border-b border-white/10">
        <div>
          <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="voice-title">
            Voice Studio
          </h1>
          <p className="font-body text-zinc-400 mt-1">
            AI voice generation with ElevenLabs
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8">
        <div className="grid lg:grid-cols-3 gap-6">
          {/* Controls Panel */}
          <div className="lg:col-span-1 space-y-4">
            {/* Voice Selection */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                  <Mic className="w-4 h-4 text-white" />
                  Voice Selection
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <Select value={selectedVoice} onValueChange={setSelectedVoice}>
                  <SelectTrigger className="bg-obsidian border-white/10 text-white">
                    <SelectValue placeholder="Select a voice" />
                  </SelectTrigger>
                  <SelectContent className="bg-card border-white/10">
                    {voices.map((voice) => (
                      <SelectItem key={voice.voice_id} value={voice.voice_id}>
                        <div className="flex flex-col">
                          <span>{voice.name}</span>
                          {voice.description && (
                            <span className="text-xs text-zinc-500">{voice.description}</span>
                          )}
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>

                {/* Voice for hosts hint */}
                <div className="p-3 bg-obsidian rounded-sm border border-white/5">
                  <p className="font-mono text-xs text-zinc-500">
                    Tip: Use a calm, deep voice for Alex Mercer and a sharp, energetic voice for Sophie Kade
                  </p>
                </div>
              </CardContent>
            </Card>

            {/* Voice Settings */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
                  <Settings className="w-4 h-4 text-white" />
                  Voice Settings
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="font-mono text-xs text-zinc-500 uppercase">Stability</label>
                    <span className="font-mono text-xs text-white">{(stability[0] * 100).toFixed(0)}%</span>
                  </div>
                  <Slider
                    value={stability}
                    onValueChange={setStability}
                    max={1}
                    step={0.05}
                    className="w-full"
                  />
                  <p className="font-mono text-xs text-zinc-600 mt-1">
                    Higher = more consistent, lower = more expressive
                  </p>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="font-mono text-xs text-zinc-500 uppercase">Similarity</label>
                    <span className="font-mono text-xs text-white">{(similarity[0] * 100).toFixed(0)}%</span>
                  </div>
                  <Slider
                    value={similarity}
                    onValueChange={setSimilarity}
                    max={1}
                    step={0.05}
                    className="w-full"
                  />
                  <p className="font-mono text-xs text-zinc-600 mt-1">
                    Higher = closer to original voice
                  </p>
                </div>
              </CardContent>
            </Card>

            {/* Sample Texts */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Sample Scripts
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {sampleTexts.map((sample, idx) => (
                  <button
                    key={idx}
                    onClick={() => setText(sample.text)}
                    className="w-full text-left p-3 bg-obsidian rounded-sm border border-white/5 hover:border-white/30 transition-colors"
                  >
                    <p className="font-mono text-xs text-white mb-1">{sample.label}</p>
                    <p className="font-body text-sm text-zinc-400 line-clamp-2">{sample.text}</p>
                  </button>
                ))}
              </CardContent>
            </Card>
          </div>

          {/* Text Input & Audio Output */}
          <div className="lg:col-span-2 space-y-4">
            {/* Text Input */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Text to Speech
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Textarea
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Enter the text you want to convert to speech..."
                  className="bg-obsidian border-white/10 text-white placeholder:text-zinc-600 min-h-[200px] font-body"
                  data-testid="tts-text-input"
                />
                <div className="flex items-center justify-between mt-4">
                  <span className="font-mono text-xs text-zinc-500">
                    {text.length} characters
                  </span>
                  <Button 
                    onClick={generateAudio}
                    disabled={generating || !text.trim() || !selectedVoice}
                    className="btn-primary px-6 py-3 rounded-sm"
                    data-testid="generate-audio-btn"
                  >
                    {generating ? (
                      <>
                        <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                        Generating...
                      </>
                    ) : (
                      <>
                        <Volume2 className="w-4 h-4 mr-2" />
                        Generate Audio
                      </>
                    )}
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* Audio Player */}
            <Card className="bg-card border-white/10">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Audio Output
                </CardTitle>
              </CardHeader>
              <CardContent>
                {audioUrl ? (
                  <div className="space-y-4">
                    <audio 
                      ref={audioRef} 
                      src={audioUrl}
                      onEnded={() => setIsPlaying(false)}
                      className="hidden"
                    />
                    
                    <div className="flex items-center justify-center gap-4 p-8 bg-obsidian rounded-sm border border-white/10">
                      <Button
                        onClick={togglePlayback}
                        className="w-16 h-16 rounded-full bg-white hover:bg-zinc-500 text-black"
                        data-testid="play-audio-btn"
                      >
                        {isPlaying ? (
                          <Pause className="w-8 h-8" />
                        ) : (
                          <Play className="w-8 h-8 ml-1" />
                        )}
                      </Button>
                    </div>

                    <div className="flex justify-center">
                      <Button 
                        onClick={downloadAudio}
                        className="btn-outline px-6 py-2 rounded-sm"
                        data-testid="download-audio-btn"
                      >
                        <Download className="w-4 h-4 mr-2" />
                        Download Audio
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center py-16">
                    <Volume2 className="w-16 h-16 text-zinc-700 mb-4" />
                    <p className="font-body text-zinc-500">
                      Generated audio will appear here
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* API Key Notice */}
            {voices.some(v => v.voice_id === '21m00Tcm4TlvDq8ikWAM') && (
              <Card className="bg-zinc-500/10 border-amber-500/30">
                <CardContent className="p-4">
                  <p className="font-mono text-sm text-zinc-400">
                    <strong>Note:</strong> ElevenLabs API key not configured. 
                    Add ELEVENLABS_API_KEY to backend environment for full voice generation.
                  </p>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Voice;
