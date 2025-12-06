import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Search, Send, Loader2, FileText, Quote, ChevronDown, ChevronUp,
  Sparkles, MessageSquare, BookOpen, Hash, Star, Filter, X
} from 'lucide-react';
import toast from 'react-hot-toast';
import { searchFiles, listFiles } from '../services/api';
import type { SearchResponse, SourceReference } from '../types/api';

interface SearchPanelProps {
  selectedFileIds: string[];
  onClearSelection: () => void;
}

export default function SearchPanel({ selectedFileIds, onClearSelection }: SearchPanelProps) {
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResponse | null>(null);

  // Get file list to show selected file names
  const { data: filesData } = useQuery({
    queryKey: ['files'],
    queryFn: listFiles,
  });

  const searchMutation = useMutation({
    mutationFn: searchFiles,
    onSuccess: (data) => {
      setSearchResults(data);
    },
    onError: (error) => {
      toast.error(error instanceof Error ? error.message : 'Search failed');
    },
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    
    // Include file_ids only if files are selected
    const searchRequest = {
      query,
      top_k: 5,
      ...(selectedFileIds.length > 0 && { file_ids: selectedFileIds })
    };
    
    searchMutation.mutate(searchRequest);
  };

  const selectedFiles = filesData?.files?.filter(f => selectedFileIds.includes(f.id)) || [];

  return (
    <div className="space-y-6">
      {/* Search Input */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className="card p-6"
      >
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-primary-500 to-primary-600 flex items-center justify-center">
            <Search className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="font-display font-semibold text-lg text-surface-900">
              Ask Your Documents
            </h2>
            <p className="text-sm text-surface-500">
              Search with natural language and get AI-powered answers
            </p>
          </div>
        </div>

        {/* File Filter Info */}
        {selectedFileIds.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="mb-4 p-3 rounded-lg bg-primary-50 border border-primary-200"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-2 flex-1 min-w-0">
                <Filter className="w-4 h-4 text-primary-600 flex-shrink-0 mt-0.5" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-primary-900 mb-1">
                    Searching in {selectedFileIds.length} selected file{selectedFileIds.length !== 1 ? 's' : ''}
                  </p>
                  <div className="flex flex-wrap gap-1">
                    {selectedFiles.map(file => (
                      <span
                        key={file.id}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs bg-white text-primary-700 border border-primary-200"
                      >
                        <FileText className="w-3 h-3" />
                        {file.original_filename}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
              <button
                onClick={onClearSelection}
                className="flex-shrink-0 p-1 hover:bg-primary-100 rounded transition-colors"
                title="Clear selection and search all files"
              >
                <X className="w-4 h-4 text-primary-600" />
              </button>
            </div>
          </motion.div>
        )}

        <form onSubmit={handleSearch} className="relative">
          <div className="relative">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                selectedFileIds.length > 0
                  ? `Search in ${selectedFileIds.length} selected file${selectedFileIds.length !== 1 ? 's' : ''}...`
                  : 'What would you like to know about your documents?'
              }
              className="input pr-32 text-lg h-14"
              disabled={searchMutation.isPending}
            />
            <button
              type="submit"
              disabled={!query.trim() || searchMutation.isPending}
              className="absolute right-2 top-1/2 -translate-y-1/2 btn-primary flex items-center gap-2 py-2"
            >
              {searchMutation.isPending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
              <span className="hidden sm:inline">Search</span>
            </button>
          </div>
        </form>

        {/* Search Tips */}
        <div className="mt-4 flex flex-wrap gap-2">
          <SearchTip onClick={() => setQuery('What are the main topics covered in these documents?')}>
            Main topics
          </SearchTip>
          <SearchTip onClick={() => setQuery('Summarize the key findings')}>
            Key findings
          </SearchTip>
          <SearchTip onClick={() => setQuery('What are the important dates mentioned?')}>
            Important dates
          </SearchTip>
          <SearchTip onClick={() => setQuery('List all the people mentioned')}>
            People mentioned
          </SearchTip>
        </div>
      </motion.div>

      {/* Search Results */}
      <AnimatePresence mode="wait">
        {searchMutation.isPending && (
          <motion.div
            key="loading"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="card p-8"
          >
            <div className="flex flex-col items-center justify-center">
              <div className="w-16 h-16 rounded-2xl bg-primary-50 flex items-center justify-center mb-4">
                <Loader2 className="w-8 h-8 text-primary-500 animate-spin" />
              </div>
              <p className="text-surface-600 font-medium">Searching your documents...</p>
              <p className="text-sm text-surface-500 mt-1">
                This may take a few seconds
              </p>
            </div>
          </motion.div>
        )}

        {searchResults && !searchMutation.isPending && (
          <motion.div
            key="results"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="space-y-6"
          >
            {/* AI Response */}
            <div className="card p-6">
              <div className="flex items-start gap-4">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent-400 to-accent-500 flex items-center justify-center flex-shrink-0">
                  <Sparkles className="w-5 h-5 text-white" />
                </div>
                <div className="flex-1 min-w-0">
                  <h3 className="font-display font-semibold text-lg text-surface-900 mb-3">
                    AI Response
                  </h3>
                  <div className="prose prose-surface max-w-none">
                    <p className="text-surface-700 leading-relaxed whitespace-pre-wrap">
                      {searchResults.natural_language_response}
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Sources */}
            {searchResults.sources.length > 0 && (
              <div className="card p-6">
                <div className="flex items-center gap-3 mb-6">
                  <div className="w-10 h-10 rounded-xl bg-surface-100 flex items-center justify-center">
                    <BookOpen className="w-5 h-5 text-surface-600" />
                  </div>
                  <div>
                    <h3 className="font-display font-semibold text-lg text-surface-900">
                      Sources & Citations
                    </h3>
                    <p className="text-sm text-surface-500">
                      {searchResults.total_sources_found} relevant passages found
                    </p>
                  </div>
                </div>

                <div className="space-y-4">
                  {searchResults.sources.map((source, index) => (
                    <SourceCard key={index} source={source} index={index + 1} />
                  ))}
                </div>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

interface SearchTipProps {
  children: React.ReactNode;
  onClick: () => void;
}

function SearchTip({ children, onClick }: SearchTipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="px-3 py-1.5 rounded-lg bg-surface-100 text-surface-600 text-sm hover:bg-primary-50 hover:text-primary-600 transition-colors"
    >
      {children}
    </button>
  );
}

interface SourceCardProps {
  source: SourceReference;
  index: number;
}

function SourceCard({ source, index }: SourceCardProps) {
  const [expanded, setExpanded] = useState(false);
  const { citation, source_text } = source;
  
  // Show preview text (first 200 chars) or full text
  const previewLength = 200;
  const shouldTruncate = source_text.length > previewLength;
  const displayText = expanded ? source_text : source_text.slice(0, previewLength);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.1 }}
      className="p-4 rounded-xl bg-surface-50/50 border border-surface-100 hover:border-surface-200 transition-colors"
    >
      {/* Source Header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-primary-100 text-primary-600 flex items-center justify-center font-semibold text-sm">
            {index}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <FileText className="w-4 h-4 text-surface-400" />
              <span className="font-medium text-surface-800">{citation.filename}</span>
            </div>
            <div className="flex items-center gap-3 mt-1 text-xs text-surface-500">
              {citation.page_number && (
                <span className="flex items-center gap-1">
                  <Hash className="w-3 h-3" />
                  Page {citation.page_number}
                </span>
              )}
              <span className="flex items-center gap-1">
                <Star className="w-3 h-3" />
                {(citation.relevance_score * 100).toFixed(0)}% match
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Source Text */}
      <div className="relative">
        <div className="flex items-start gap-2">
          <Quote className="w-4 h-4 text-surface-300 flex-shrink-0 mt-1" />
          <p className="text-surface-600 text-sm leading-relaxed font-mono bg-white/50 rounded-lg p-3 flex-1">
            {displayText}
            {shouldTruncate && !expanded && '...'}
          </p>
        </div>

        {shouldTruncate && (
          <button
            onClick={() => setExpanded(!expanded)}
            className="mt-2 ml-6 flex items-center gap-1 text-sm text-primary-600 hover:text-primary-700 font-medium"
          >
            {expanded ? (
              <>
                <ChevronUp className="w-4 h-4" />
                Show less
              </>
            ) : (
              <>
                <ChevronDown className="w-4 h-4" />
                Show more
              </>
            )}
          </button>
        )}
      </div>
    </motion.div>
  );
}

