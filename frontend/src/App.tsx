import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FileSearch, Sparkles, Files, Upload as UploadIcon, Search } from 'lucide-react';
import FileUpload from './components/FileUpload';
import FileList from './components/FileList';
import SearchPanel from './components/SearchPanel';
import Header from './components/Header';

type Tab = 'files' | 'search';

function App() {
  const [activeTab, setActiveTab] = useState<Tab>('files');
  const [selectedFileIds, setSelectedFileIds] = useState<string[]>([]);

  return (
    <div className="min-h-screen flex flex-col">
      <Header />
      
      <main className="flex-1 container mx-auto px-4 py-8 max-w-7xl">
        {/* Hero Section */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="text-center mb-12"
        >
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary-50 text-primary-600 text-sm font-medium mb-6">
            <Sparkles className="w-4 h-4" />
            AI-Powered Document Intelligence
          </div>
          <h1 className="text-4xl md:text-5xl font-display font-bold text-surface-900 mb-4">
            Search Your Documents with <span className="gradient-text">Natural Language</span>
          </h1>
          <p className="text-lg text-surface-600 max-w-2xl mx-auto">
            Upload your files and ask questions in plain English. Get instant answers with 
            citations and references from your documents.
          </p>
        </motion.div>

        {/* Tab Navigation */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.2 }}
          className="flex justify-center mb-8"
        >
          <div className="inline-flex p-1.5 rounded-2xl bg-surface-100/80 backdrop-blur-sm shadow-soft">
            <TabButton
              active={activeTab === 'files'}
              onClick={() => setActiveTab('files')}
              icon={<Files className="w-4 h-4" />}
              label="Manage Files"
            />
            <TabButton
              active={activeTab === 'search'}
              onClick={() => setActiveTab('search')}
              icon={<Search className="w-4 h-4" />}
              label="Search"
            />
          </div>
        </motion.div>

        {/* Content Area */}
        <AnimatePresence mode="wait">
          {activeTab === 'files' ? (
            <motion.div
              key="files"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.3 }}
              className="space-y-8"
            >
              <FileUpload />
              <FileList 
                selectedFileIds={selectedFileIds}
                onSelectionChange={setSelectedFileIds}
              />
            </motion.div>
          ) : (
            <motion.div
              key="search"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              transition={{ duration: 0.3 }}
            >
              <SearchPanel 
                selectedFileIds={selectedFileIds}
                onClearSelection={() => setSelectedFileIds([])}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      {/* Footer */}
      <footer className="py-6 border-t border-surface-100 bg-white/50 backdrop-blur-sm">
        <div className="container mx-auto px-4 text-center text-surface-500 text-sm">
          <p>Built with FastAPI, Pinecone, LangChain & OpenAI</p>
        </div>
      </footer>
    </div>
  );
}

interface TabButtonProps {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  label: string;
}

function TabButton({ active, onClick, icon, label }: TabButtonProps) {
  return (
    <button
      onClick={onClick}
      className={`
        relative flex items-center gap-2 px-6 py-3 rounded-xl font-medium transition-all duration-300
        ${active
          ? 'text-primary-600'
          : 'text-surface-500 hover:text-surface-700'
        }
      `}
    >
      {active && (
        <motion.div
          layoutId="activeTab"
          className="absolute inset-0 bg-white rounded-xl shadow-soft"
          transition={{ type: 'spring', stiffness: 500, damping: 30 }}
        />
      )}
      <span className="relative z-10 flex items-center gap-2">
        {icon}
        {label}
      </span>
    </button>
  );
}

export default App;

