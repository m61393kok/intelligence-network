import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Toaster } from './components/ui/sonner';
import { toast } from 'sonner';
import { GlobalSearch } from './components/nav/GlobalSearch';

// API Configuration
const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Auth Context
const AuthContext = createContext(null);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

// Auth Provider Component
const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const checkAuth = useCallback(async () => {
    // CRITICAL: If returning from OAuth callback, skip the /me check.
    // AuthCallback will exchange the session_id and establish the session first.
    if (window.location.hash?.includes('session_id=')) {
      setLoading(false);
      return;
    }

    try {
      const response = await fetch(`${API}/auth/me`, {
        credentials: 'include'
      });
      if (response.ok) {
        const userData = await response.json();
        setUser(userData);
      } else {
        setUser(null);
      }
    } catch (error) {
      console.error('Auth check failed:', error);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const login = (next) => {
    if (typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')) sessionStorage.setItem('post_login_redirect', next);
    else sessionStorage.removeItem('post_login_redirect');
    // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
    const redirectUrl = window.location.origin + '/dashboard';
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  const logout = async () => {
    try {
      await fetch(`${API}/auth/logout`, {
        method: 'POST',
        credentials: 'include'
      });
    } catch (error) {
      console.error('Logout error:', error);
    }
    setUser(null);
    window.location.href = '/';
  };

  return (
    <AuthContext.Provider value={{ user, setUser, loading, login, logout, checkAuth }}>
      {children}
    </AuthContext.Provider>
  );
};

// Auth Callback Component
const AuthCallback = () => {
  const { setUser } = useAuth();
  const navigate = useNavigate();
  const hasProcessed = React.useRef(false);

  useEffect(() => {
    if (hasProcessed.current) return;
    hasProcessed.current = true;

    const processAuth = async () => {
      const hash = window.location.hash;
      const sessionIdMatch = hash.match(/session_id=([^&]+)/);
      
      if (sessionIdMatch) {
        const sessionId = sessionIdMatch[1];
        
        try {
          const response = await fetch(`${API}/auth/session`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: sessionId }),
            credentials: 'include'
          });
          
          if (response.ok) {
            const userData = await response.json();
            setUser(userData);
            toast.success('Welcome to WALL STREET TERMINAL');
            const next = sessionStorage.getItem('post_login_redirect');
            sessionStorage.removeItem('post_login_redirect');
            const target = next && next.startsWith('/') && !next.startsWith('//') ? next : '/dashboard';
            navigate(target, { replace: true, state: { user: userData } });
          } else {
            toast.error('Authentication failed');
            navigate('/', { replace: true });
          }
        } catch (error) {
          console.error('Auth callback error:', error);
          toast.error('Authentication failed');
          navigate('/', { replace: true });
        }
      } else {
        navigate('/', { replace: true });
      }
    };

    processAuth();
  }, [navigate, setUser]);

  return (
    <div className="min-h-screen bg-obsidian flex items-center justify-center">
      <div className="text-center">
        <div className="w-12 h-12 border-2 border-gold border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
        <p className="text-zinc-400 font-mono text-sm">Authenticating...</p>
      </div>
    </div>
  );
};

// Protected Route Component
const ProtectedRoute = ({ children }) => {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center">
        <div className="w-12 h-12 border-2 border-gold border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  if (!user && !location.state?.user) {
    return <Navigate to="/" replace />;
  }

  return children;
};

// Lazy load pages
const Landing = React.lazy(() => import('./pages/Landing'));
const Dashboard = React.lazy(() => import('./pages/Dashboard'));
const Topics = React.lazy(() => import('./pages/Topics'));
const Scripts = React.lazy(() => import('./pages/Scripts'));
const Clips = React.lazy(() => import('./pages/Clips'));
const Voice = React.lazy(() => import('./pages/Voice'));
const Publishing = React.lazy(() => import('./pages/Publishing'));
const Premium = React.lazy(() => import('./pages/Premium'));
const Analytics = React.lazy(() => import('./pages/Analytics'));
const Markets = React.lazy(() => import('./pages/Markets'));
const Crypto = React.lazy(() => import('./pages/Crypto'));
const CoinDetail = React.lazy(() => import('./pages/CoinDetail'));
const AiAgency = React.lazy(() => import('./pages/AiAgency'));
const Directory = React.lazy(() => import('./pages/Directory'));
const BuyerFinder = React.lazy(() => import('./pages/BuyerFinder'));
const Commodities = React.lazy(() => import('./pages/Commodities'));
const EpisodePage = React.lazy(() => import('./pages/EpisodePage'));
const BookMeeting = React.lazy(() => import('./pages/BookMeeting'));
const ServiceCatalog = React.lazy(() => import('./pages/ServiceCatalog'));
const Live = React.lazy(() => import('./pages/Live'));
const Institute = React.lazy(() => import('./pages/Institute'));
const InstituteCourse = React.lazy(() => import('./pages/InstituteCourse'));
const InstituteLesson = React.lazy(() => import('./pages/InstituteLesson'));
const InstituteReview = React.lazy(() => import('./pages/InstituteReview'));
const Certificate = React.lazy(() => import('./pages/Certificate'));
const LiveQuestion = React.lazy(() => import('./pages/LiveQuestion'));
const EpisodesArchive = React.lazy(() => import('./pages/EpisodesArchive'));
const Membership = React.lazy(() => import('./pages/Membership'));
const Matchmaking = React.lazy(() => import('./pages/Matchmaking'));
const Showcase = React.lazy(() => import('./pages/Showcase'));
const GlobalMarkets = React.lazy(() => import('./pages/GlobalMarkets'));
const CountryProfile = React.lazy(() => import('./pages/CountryProfile'));
const TradeSettlement = React.lazy(() => import('./pages/TradeSettlement'));
const PaymentSuccess = React.lazy(() => import('./pages/PaymentResult').then((m) => ({ default: m.PaymentSuccess })));
const PaymentCancel = React.lazy(() => import('./pages/PaymentResult').then((m) => ({ default: m.PaymentCancel })));

// Loading Fallback
const PageLoader = () => (
  <div className="min-h-screen bg-obsidian flex items-center justify-center">
    <div className="text-center">
      <div className="w-12 h-12 border-2 border-gold border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
      <p className="text-zinc-400 font-mono text-sm">Loading...</p>
    </div>
  </div>
);

// App Router
const AppRouter = () => {
  const location = useLocation();

  // Check URL fragment for session_id during render (not in useEffect)
  if (location.hash?.includes('session_id=')) {
    return <AuthCallback />;
  }

  return (
    <React.Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
        <Route path="/topics" element={<ProtectedRoute><Topics /></ProtectedRoute>} />
        <Route path="/scripts" element={<ProtectedRoute><Scripts /></ProtectedRoute>} />
        <Route path="/clips" element={<ProtectedRoute><Clips /></ProtectedRoute>} />
        <Route path="/voice" element={<ProtectedRoute><Voice /></ProtectedRoute>} />
        <Route path="/publishing" element={<ProtectedRoute><Publishing /></ProtectedRoute>} />
        <Route path="/premium" element={<ProtectedRoute><Premium /></ProtectedRoute>} />
        <Route path="/analytics" element={<ProtectedRoute><Analytics /></ProtectedRoute>} />
        <Route path="/markets" element={<ProtectedRoute><Markets /></ProtectedRoute>} />
        <Route path="/crypto" element={<ProtectedRoute><Crypto /></ProtectedRoute>} />
        <Route path="/services/ai-agency" element={<AiAgency />} />
        <Route path="/services/directory" element={<Directory />} />
        <Route path="/services/buyer-finder" element={<ProtectedRoute><BuyerFinder /></ProtectedRoute>} />
        <Route path="/services/commodities" element={<Commodities />} />
        <Route path="/crypto/coin/:id" element={<ProtectedRoute><CoinDetail /></ProtectedRoute>} />
        <Route path="/membership" element={<ProtectedRoute><Membership /></ProtectedRoute>} />
        <Route path="/payment/success" element={<PaymentSuccess />} />
        <Route path="/payment/cancel" element={<PaymentCancel />} />
        <Route path="/episode/:episodeId" element={<EpisodePage />} />
        <Route path="/book/:token" element={<BookMeeting />} />
        <Route path="/services/all" element={<ServiceCatalog />} />
        <Route path="/live" element={<Live />} />
        <Route path="/institute" element={<Institute />} />
        <Route path="/institute/review" element={<InstituteReview />} />
        <Route path="/certificate/:certId" element={<Certificate />} />
        <Route path="/live/question/:msgId" element={<LiveQuestion />} />
        <Route path="/institute/course/:courseId" element={<InstituteCourse />} />
        <Route path="/institute/lesson/:lessonId" element={<InstituteLesson />} />
        <Route path="/episodes" element={<EpisodesArchive />} />
        <Route path="/match" element={<ProtectedRoute><Matchmaking /></ProtectedRoute>} />
        <Route path="/showcase" element={<Showcase />} />
        <Route path="/global-markets" element={<ProtectedRoute><GlobalMarkets /></ProtectedRoute>} />
        <Route path="/global-markets/org/:orgId" element={<ProtectedRoute><CountryProfile /></ProtectedRoute>} />
        <Route path="/global-markets/:slug" element={<ProtectedRoute><CountryProfile /></ProtectedRoute>} />
        <Route path="/trade-settlement" element={<ProtectedRoute><TradeSettlement /></ProtectedRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </React.Suspense>
  );
};

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRouter />
        <GlobalSearch />
        <Toaster 
          position="top-right"
          toastOptions={{
            style: {
              background: '#0A0A0A',
              border: '1px solid rgba(255, 215, 0, 0.2)',
              color: '#ffffff',
            },
          }}
        />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
