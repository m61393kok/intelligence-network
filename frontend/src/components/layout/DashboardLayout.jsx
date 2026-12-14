import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../../App';
import {
  LayoutDashboard,
  Lightbulb,
  FileText,
  Scissors,
  Mic,
  Send,
  Crown,
  BarChart3,
  LineChart,
  CreditCard,
  LogOut,
  Menu,
  X,
  Handshake,
  Globe2,
  MapPin,
  ArrowLeftRight
, Bitcoin } from 'lucide-react';
import { Button } from '../ui/button';

const navItems = [
  { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { admin: true, path: '/topics', label: 'Topics', icon: Lightbulb },
  { admin: true, path: '/scripts', label: 'Script Studio', icon: FileText },
  { admin: true, path: '/clips', label: 'Clip Lab', icon: Scissors },
  { admin: true, path: '/voice', label: 'Voice Studio', icon: Mic },
  { path: '/publishing', label: 'Publishing', icon: Send },
  { path: '/premium', label: 'Premium Vault', icon: Crown },
  { path: '/analytics', label: 'Analytics', icon: BarChart3 },
  { path: '/markets', label: 'Markets & News', icon: LineChart },
  { path: '/global-markets', label: 'Global Markets', icon: Globe2 },
  { path: '/global-markets/au', label: 'Australia', icon: MapPin },
  { path: '/crypto', label: 'Crypto', icon: Bitcoin },
  { path: '/trade-settlement', label: 'Trade Settlement', icon: ArrowLeftRight },
  { path: '/match', label: 'Matchmaking', icon: Handshake },
  { path: '/membership', label: 'Membership', icon: CreditCard },
];

const DashboardLayout = ({ children }) => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = React.useState(false);

  return (
    <div className="min-h-screen bg-black">
      {/* Mobile top bar */}
      <div className="lg:hidden fixed top-0 inset-x-0 h-14 z-40 bg-black/90 backdrop-blur-md border-b border-white/10 flex items-center justify-center" data-testid="mobile-top-bar">
        <span className="font-mono text-[10px] uppercase tracking-[0.35em] text-white">Wall Street Terminal</span>
      </div>
      <button
        onClick={() => setSidebarOpen(!sidebarOpen)}
        className="lg:hidden fixed top-2 left-3 z-50 p-2 bg-card rounded-sm border border-white/10"
        data-testid="mobile-menu-toggle"
      >
        {sidebarOpen ? <X size={20} /> : <Menu size={20} />}
      </button>

      {/* Sidebar */}
      <aside 
        className={`fixed top-0 left-0 h-full w-64 bg-card border-r border-white/10 z-40 transform transition-transform duration-300 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Logo */}
        <div className="p-6 border-b border-white/10">
          <Link to="/dashboard" className="block" data-testid="sidebar-logo">
            <h1 className="font-display text-white text-lg tracking-wide">WALL STREET</h1>
            <p className="font-headline text-xs text-zinc-400 uppercase tracking-widest mt-1">TERMINAL</p>
          </Link>
        </div>

        {/* Navigation */}
        <nav className="p-4 space-y-1">
          {navItems.filter((item) => !item.admin || user?.is_admin).map((item) => {
            const isActive = location.pathname === item.path;
            const Icon = item.icon;
            return (
              <Link
                key={item.path}
                to={item.path}
                onClick={() => setSidebarOpen(false)}
                data-testid={`nav-${item.label.toLowerCase().replace(' ', '-')}`}
                className={`flex items-center gap-3 px-4 py-3 rounded-sm transition-all ${
                  isActive 
                    ? 'bg-white/10 text-white border-l-2 border-white' 
                    : 'text-zinc-400 hover:text-white hover:bg-white/5'
                }`}
              >
                <Icon size={18} />
                <span className="font-body text-sm">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* User Section */}
        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-white/10">
          {user && (
            <div className="flex items-center gap-3 mb-4">
              {user.picture ? (
                <img src={user.picture} alt={user.name} className="w-10 h-10 rounded-full grayscale" />
              ) : (
                <div className="w-10 h-10 rounded-full bg-white/20 flex items-center justify-center">
                  <span className="text-white font-bold">{user.name?.charAt(0)}</span>
                </div>
              )}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{user.name}</p>
                <p className="text-xs text-zinc-500 truncate">{user.email}</p>
              </div>
            </div>
          )}
          <Button
            variant="ghost"
            onClick={logout}
            className="w-full justify-start text-zinc-400 hover:text-rose-500"
            data-testid="logout-btn"
          >
            <LogOut size={18} className="mr-2" />
            Sign Out
          </Button>
        </div>
      </aside>

      {/* Overlay for mobile */}
      {sidebarOpen && (
        <div 
          className="lg:hidden fixed inset-0 bg-black/50 z-30"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main Content */}
      <main className="lg:ml-64 min-h-screen pt-14 lg:pt-0 overflow-x-hidden">
        {children}
      </main>
    </div>
  );
};

export default DashboardLayout;
