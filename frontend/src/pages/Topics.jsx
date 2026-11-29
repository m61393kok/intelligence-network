import React, { useState, useEffect } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { Checkbox } from '../components/ui/checkbox';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { 
  TrendingUp, 
  Sparkles, 
  RefreshCw,
  ArrowRight,
  Zap,
  Target,
  Globe
} from 'lucide-react';
import { Link } from 'react-router-dom';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Topics = () => {
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [selectedCategories, setSelectedCategories] = useState(['AI', 'Finance', 'Technology', 'Geopolitics', 'Wealth']);
  const [topicCount, setTopicCount] = useState(5);

  const categories = ['AI', 'Finance', 'Technology', 'Geopolitics', 'Wealth', 'Crypto', 'Startups'];

  useEffect(() => {
    fetchTopics();
  }, []);

  const fetchTopics = async () => {
    try {
      const response = await fetch(`${API}/topics?limit=20`, {
        credentials: 'include'
      });
      if (response.ok) {
        const data = await response.json();
        setTopics(data.topics);
      }
    } catch (error) {
      console.error('Failed to fetch topics:', error);
    } finally {
      setLoading(false);
    }
  };

  const generateTopics = async () => {
    setGenerating(true);
    try {
      const response = await fetch(`${API}/topics/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          count: topicCount,
          categories: selectedCategories
        })
      });
      
      if (response.ok) {
        const data = await response.json();
        setTopics(prev => [...data.topics, ...prev]);
        toast.success(`Generated ${data.topics.length} trending topics`);
      } else {
        const error = await response.json();
        toast.error(error.detail || 'Failed to generate topics');
      }
    } catch (error) {
      console.error('Generation error:', error);
      toast.error('Failed to generate topics');
    } finally {
      setGenerating(false);
    }
  };

  const toggleCategory = (cat) => {
    setSelectedCategories(prev => 
      prev.includes(cat) 
        ? prev.filter(c => c !== cat)
        : [...prev, cat]
    );
  };

  const getScoreColor = (score) => {
    if (score >= 80) return 'text-zinc-300';
    if (score >= 60) return 'text-zinc-400';
    return 'text-zinc-200';
  };

  return (
    <DashboardLayout>
      {/* Header */}
      <div className="p-6 lg:p-8 border-b border-white/10">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="topics-title">
              Topic Intelligence
            </h1>
            <p className="font-body text-zinc-400 mt-1">
              Topics grounded in today's live headlines from CNBC, MarketWatch, Yahoo Finance and Finnhub
            </p>
          </div>
          <Button 
            onClick={generateTopics}
            disabled={generating || selectedCategories.length === 0}
            className="btn-primary px-6 py-3 rounded-sm flex items-center gap-2"
            data-testid="generate-topics-btn"
          >
            {generating ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                Generating...
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                Generate Topics
              </>
            )}
          </Button>
        </div>
      </div>

      {/* Main Content */}
      <div className="p-6 lg:p-8">
        <div className="grid lg:grid-cols-4 gap-6">
          {/* Settings Panel */}
          <div className="lg:col-span-1">
            <Card className="bg-card border-white/10 sticky top-4">
              <CardHeader>
                <CardTitle className="font-headline text-white uppercase tracking-wider text-sm">
                  Generation Settings
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-6">
                {/* Topic Count */}
                <div>
                  <label className="font-mono text-xs text-zinc-500 uppercase">Topics to Generate</label>
                  <div className="flex gap-2 mt-2">
                    {[3, 5, 7, 10].map(num => (
                      <button
                        key={num}
                        onClick={() => setTopicCount(num)}
                        className={`px-3 py-2 rounded-sm font-mono text-sm transition-colors ${
                          topicCount === num 
                            ? 'bg-white text-black' 
                            : 'bg-white/5 text-zinc-400 hover:bg-white/10'
                        }`}
                      >
                        {num}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Categories */}
                <div>
                  <label className="font-mono text-xs text-zinc-500 uppercase">Categories</label>
                  <div className="space-y-2 mt-2">
                    {categories.map(cat => (
                      <label 
                        key={cat}
                        className="flex items-center gap-3 p-2 rounded-sm hover:bg-white/5 cursor-pointer"
                      >
                        <Checkbox
                          checked={selectedCategories.includes(cat)}
                          onCheckedChange={() => toggleCategory(cat)}
                          className="border-zinc-600"
                        />
                        <span className="font-body text-sm text-zinc-300">{cat}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Topics List */}
          <div className="lg:col-span-3 space-y-4">
            {loading ? (
              <div className="flex items-center justify-center py-20">
                <div className="w-8 h-8 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
              </div>
            ) : topics.length > 0 ? (
              topics.map((topic, idx) => (
                <motion.div
                  key={topic.topic_id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.4, delay: idx * 0.05 }}
                >
                  <Card className="bg-card border-white/10 hover:border-white/30 transition-colors">
                    <CardContent className="p-6">
                      <div className="flex flex-col lg:flex-row lg:items-start gap-4">
                        {/* Content */}
                        <div className="flex-1">
                          <div className="flex items-center gap-3 mb-2">
                            <Badge className="bg-white/10 text-zinc-300 font-mono text-xs uppercase">
                              {topic.category}
                            </Badge>
                            <span className={`font-mono text-xs ${
                              topic.status === 'scripted' ? 'text-zinc-300' : 'text-zinc-500'
                            }`}>
                              {topic.status}
                            </span>
                          </div>
                          <h3 className="font-headline text-xl text-white uppercase tracking-wide mb-2">
                            {topic.title}
                          </h3>
                          <p className="font-body text-sm text-zinc-400 leading-relaxed">
                            {topic.description}
                          </p>
                        </div>

                        {/* Scores */}
                        <div className="flex lg:flex-col gap-6 lg:gap-4 lg:text-right">
                          <div>
                            <div className="flex items-center gap-2 lg:justify-end">
                              <Zap className={`w-4 h-4 ${getScoreColor(topic.virality_score)}`} />
                              <span className={`font-mono text-lg ${getScoreColor(topic.virality_score)}`}>
                                {topic.virality_score}
                              </span>
                            </div>
                            <p className="font-mono text-xs text-zinc-500 uppercase">Virality</p>
                          </div>
                          <div>
                            <div className="flex items-center gap-2 lg:justify-end">
                              <Target className={`w-4 h-4 ${getScoreColor(topic.strategic_value)}`} />
                              <span className={`font-mono text-lg ${getScoreColor(topic.strategic_value)}`}>
                                {topic.strategic_value}
                              </span>
                            </div>
                            <p className="font-mono text-xs text-zinc-500 uppercase">Strategic</p>
                          </div>
                        </div>

                        {/* Action */}
                        <div className="lg:ml-4">
                          <Link 
                            to="/scripts" 
                            state={{ topic }}
                            data-testid={`create-script-${topic.topic_id}`}
                          >
                            <Button className="btn-outline px-4 py-2 rounded-sm text-sm flex items-center gap-2">
                              Create Script
                              <ArrowRight className="w-4 h-4" />
                            </Button>
                          </Link>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
              ))
            ) : (
              <Card className="bg-card border-white/10">
                <CardContent className="py-20 text-center">
                  <Globe className="w-16 h-16 text-zinc-700 mx-auto mb-4" />
                  <h3 className="font-headline text-xl text-white uppercase mb-2">No Topics Yet</h3>
                  <p className="font-body text-zinc-500 mb-6">
                    Generate AI-powered trending topics to start creating episodes
                  </p>
                  <Button 
                    onClick={generateTopics}
                    disabled={generating}
                    className="btn-primary px-6 py-3 rounded-sm"
                    data-testid="generate-first-topics"
                  >
                    <Sparkles className="w-4 h-4 mr-2" />
                    Generate First Topics
                  </Button>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Topics;
