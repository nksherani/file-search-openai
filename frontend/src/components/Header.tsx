import { motion } from 'framer-motion';
import { FileSearch, Github, ExternalLink } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { checkHealth } from '../services/api';

export default function Header() {
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: checkHealth,
    refetchInterval: 30000, // Refresh every 30 seconds
    retry: false,
  });

  return (
    <motion.header
      initial={{ opacity: 0, y: -20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
      className="sticky top-0 z-50 glass border-b border-surface-100"
    >
      <div className="container mx-auto px-4 py-4 flex items-center justify-between max-w-7xl">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-primary-500 to-primary-600 flex items-center justify-center shadow-glow">
            <FileSearch className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="font-display font-bold text-xl text-surface-900">FileSearch</h1>
            <p className="text-xs text-surface-500">AI Document Intelligence</p>
          </div>
        </div>

        {/* Status & Actions */}
        <div className="flex items-center gap-4">
          {/* Connection Status */}
          <div className="hidden sm:flex items-center gap-3">
            <StatusIndicator
              label="Pinecone"
              connected={health?.pinecone_connected ?? false}
            />
            <StatusIndicator
              label="OpenAI"
              connected={health?.openai_connected ?? false}
            />
          </div>

          {/* API Docs Link */}
          <a
            href="/docs"
            target="_blank"
            rel="noopener noreferrer"
            className="btn-secondary flex items-center gap-2 text-sm"
          >
            <ExternalLink className="w-4 h-4" />
            <span className="hidden sm:inline">API Docs</span>
          </a>
        </div>
      </div>
    </motion.header>
  );
}

interface StatusIndicatorProps {
  label: string;
  connected: boolean;
}

function StatusIndicator({ label, connected }: StatusIndicatorProps) {
  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-50">
      <div
        className={`w-2 h-2 rounded-full ${
          connected
            ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)]'
            : 'bg-surface-300'
        }`}
      />
      <span className="text-xs font-medium text-surface-600">{label}</span>
    </div>
  );
}

