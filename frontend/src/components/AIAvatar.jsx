import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

// Animated AI Host Avatar with realistic movements
const AIAvatar = ({ 
  name, 
  role, 
  imageUrl, 
  isActive = false,
  isSpeaking = false,
  size = 'md' 
}) => {
  const [isBlinking, setIsBlinking] = useState(false);
  const [headTilt, setHeadTilt] = useState(0);
  const [eyePosition, setEyePosition] = useState({ x: 0, y: 0 });

  // Random blinking
  useEffect(() => {
    const blinkInterval = setInterval(() => {
      if (Math.random() > 0.7) {
        setIsBlinking(true);
        setTimeout(() => setIsBlinking(false), 150);
      }
    }, 2000);
    return () => clearInterval(blinkInterval);
  }, []);

  // Random head movements
  useEffect(() => {
    const moveInterval = setInterval(() => {
      setHeadTilt((Math.random() - 0.5) * 4);
      setEyePosition({
        x: (Math.random() - 0.5) * 3,
        y: (Math.random() - 0.5) * 2
      });
    }, 3000);
    return () => clearInterval(moveInterval);
  }, []);

  const sizeClasses = {
    sm: 'w-16 h-16',
    md: 'w-24 h-24',
    lg: 'w-32 h-32',
    xl: 'w-48 h-48'
  };

  return (
    <div className="relative inline-block">
      {/* Live indicator */}
      {isActive && (
        <div className="absolute -top-1 -right-1 z-20">
          <div className="relative">
            <div className="w-4 h-4 bg-white rounded-full live-indicator"></div>
            <div className="absolute inset-0 w-4 h-4 bg-white rounded-full"></div>
          </div>
        </div>
      )}

      {/* Avatar container with animations */}
      <motion.div
        className={`relative ${sizeClasses[size]} rounded-full overflow-hidden border-2 ${
          isActive ? 'border-white' : 'border-white/30'
        }`}
        animate={{
          rotate: headTilt,
          scale: isSpeaking ? [1, 1.02, 1] : 1,
        }}
        transition={{
          rotate: { duration: 0.5, ease: "easeInOut" },
          scale: { duration: 0.15, repeat: isSpeaking ? Infinity : 0 }
        }}
        style={{
          filter: 'grayscale(100%) contrast(1.1)'
        }}
      >
        {/* Breathing animation wrapper */}
        <motion.div
          className="w-full h-full"
          animate={{
            scale: [1, 1.015, 1],
          }}
          transition={{
            duration: 4,
            repeat: Infinity,
            ease: "easeInOut"
          }}
        >
          {/* Main image */}
          <img
            src={imageUrl}
            alt={name}
            className="w-full h-full object-cover"
          />

          {/* Eye blink overlay */}
          <AnimatePresence>
            {isBlinking && (
              <motion.div
                initial={{ scaleY: 0 }}
                animate={{ scaleY: 1 }}
                exit={{ scaleY: 0 }}
                transition={{ duration: 0.075 }}
                className="absolute inset-0 flex items-center justify-center"
                style={{ top: '35%', height: '10%' }}
              >
                <div className="w-full h-full bg-black/20"></div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Speaking mouth animation overlay */}
          {isSpeaking && (
            <motion.div
              className="absolute bottom-[20%] left-1/2 -translate-x-1/2 w-8 h-3 bg-black/30 rounded-full"
              animate={{
                scaleY: [1, 0.5, 1, 0.7, 1],
                scaleX: [1, 1.1, 1, 0.9, 1]
              }}
              transition={{
                duration: 0.3,
                repeat: Infinity
              }}
            />
          )}
        </motion.div>

        {/* Ambient glow when active */}
        {isActive && (
          <div className="absolute inset-0 bg-gradient-to-t from-white/10 to-transparent pointer-events-none"></div>
        )}
      </motion.div>

      {/* Name and role */}
      <div className="text-center mt-3">
        <p className="font-headline text-white uppercase tracking-wider text-sm">{name}</p>
        <p className="font-mono text-xs text-zinc-500">{role}</p>
      </div>
    </div>
  );
};

// Host Card with full animation suite
export const HostCard = ({ 
  name, 
  role, 
  imageUrl, 
  description,
  isActive = false,
  isSpeaking = false 
}) => {
  return (
    <motion.div
      className={`p-6 bg-black border ${isActive ? 'border-white/50' : 'border-white/10'} rounded-sm transition-all`}
      whileHover={{ borderColor: 'rgba(255,255,255,0.5)' }}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="flex items-center gap-4">
        <AIAvatar 
          name={name}
          role={role}
          imageUrl={imageUrl}
          isActive={isActive}
          isSpeaking={isSpeaking}
          size="md"
        />
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <h4 className="font-headline text-white uppercase tracking-wide">{name}</h4>
            {isActive && (
              <span className="px-2 py-0.5 bg-white text-black text-xs font-mono uppercase">LIVE</span>
            )}
          </div>
          <p className="font-mono text-xs text-zinc-500 mb-2">{role}</p>
          {description && (
            <p className="font-body text-sm text-zinc-400">{description}</p>
          )}
        </div>
      </div>
    </motion.div>
  );
};

// Speaking Animation Demo Component
export const LiveHostsPanel = ({ hosts, activeSpeaker, isPlaying }) => {
  return (
    <div className="grid md:grid-cols-2 gap-4">
      {hosts.map((host, idx) => (
        <HostCard
          key={idx}
          name={host.name}
          role={host.role}
          imageUrl={host.imageUrl}
          description={host.description}
          isActive={isPlaying && activeSpeaker === host.name}
          isSpeaking={isPlaying && activeSpeaker === host.name}
        />
      ))}
    </div>
  );
};

export default AIAvatar;
