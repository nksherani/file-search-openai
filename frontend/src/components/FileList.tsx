import { motion, AnimatePresence } from 'framer-motion';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  FileText, FileSpreadsheet, File, Trash2, Download, Loader2,
  Layers, Calendar, HardDrive, FileType, FolderOpen, CheckSquare, Square
} from 'lucide-react';
import { format } from 'date-fns';
import toast from 'react-hot-toast';
import { listFiles, deleteFile, getDownloadUrl } from '../services/api';
import type { FileMetadata } from '../types/api';

interface FileListProps {
  selectedFileIds: string[];
  onSelectionChange: (fileIds: string[]) => void;
}

export default function FileList({ selectedFileIds, onSelectionChange }: FileListProps) {
  const queryClient = useQueryClient();

  const { data, isLoading, error } = useQuery({
    queryKey: ['files'],
    queryFn: listFiles,
  });

  const deleteMutation = useMutation({
    mutationFn: deleteFile,
    onSuccess: (_, fileId) => {
      queryClient.invalidateQueries({ queryKey: ['files'] });
      toast.success('File deleted successfully');
    },
    onError: (error) => {
      toast.error(error instanceof Error ? error.message : 'Failed to delete file');
    },
  });

  const handleDelete = async (fileId: string, fileName: string) => {
    if (window.confirm(`Are you sure you want to delete "${fileName}"?`)) {
      deleteMutation.mutate(fileId);
    }
  };

  const handleDownload = (fileId: string) => {
    window.open(getDownloadUrl(fileId), '_blank');
  };

  const files = data?.files || [];

  const handleToggleFile = (fileId: string) => {
    if (selectedFileIds.includes(fileId)) {
      onSelectionChange(selectedFileIds.filter(id => id !== fileId));
    } else {
      onSelectionChange([...selectedFileIds, fileId]);
    }
  };

  const handleSelectAll = () => {
    if (selectedFileIds.length === files.length) {
      onSelectionChange([]);
    } else {
      onSelectionChange(files.map(f => f.id));
    }
  };

  const allSelected = files.length > 0 && selectedFileIds.length === files.length;
  const someSelected = selectedFileIds.length > 0 && selectedFileIds.length < files.length;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.2 }}
      className="card p-6"
    >
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-accent-50 flex items-center justify-center">
            <FolderOpen className="w-5 h-5 text-accent-600" />
          </div>
          <div>
            <h2 className="font-display font-semibold text-lg text-surface-900">Your Files</h2>
            <p className="text-sm text-surface-500">
              {files.length} file{files.length !== 1 ? 's' : ''} uploaded
              {selectedFileIds.length > 0 && (
                <span className="text-primary-600 font-medium">
                  {' '}· {selectedFileIds.length} selected for search
                </span>
              )}
            </p>
          </div>
        </div>
        
        {files.length > 0 && (
          <button
            onClick={handleSelectAll}
            className="flex items-center gap-2 px-3 py-1.5 text-sm font-medium text-surface-600 hover:text-primary-600 hover:bg-primary-50 rounded-lg transition-colors"
          >
            {allSelected ? (
              <>
                <CheckSquare className="w-4 h-4" />
                Deselect All
              </>
            ) : (
              <>
                <Square className="w-4 h-4" />
                Select All
              </>
            )}
          </button>
        )}
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 text-primary-500 animate-spin" />
        </div>
      ) : error ? (
        <div className="text-center py-16">
          <div className="w-16 h-16 rounded-2xl bg-red-50 flex items-center justify-center mx-auto mb-4">
            <FileText className="w-8 h-8 text-red-400" />
          </div>
          <p className="text-surface-600 font-medium">Failed to load files</p>
          <p className="text-sm text-surface-500 mt-1">
            {error instanceof Error ? error.message : 'Unknown error'}
          </p>
        </div>
      ) : files.length === 0 ? (
        <div className="text-center py-16">
          <div className="w-16 h-16 rounded-2xl bg-surface-100 flex items-center justify-center mx-auto mb-4">
            <FolderOpen className="w-8 h-8 text-surface-400" />
          </div>
          <p className="text-surface-600 font-medium">No files uploaded yet</p>
          <p className="text-sm text-surface-500 mt-1">
            Upload some files to start searching
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <AnimatePresence>
            {files.map((file, index) => (
              <FileCard
                key={file.id}
                file={file}
                index={index}
                selected={selectedFileIds.includes(file.id)}
                onToggleSelect={() => handleToggleFile(file.id)}
                onDelete={() => handleDelete(file.id, file.original_filename)}
                onDownload={() => handleDownload(file.id)}
                isDeleting={deleteMutation.isPending && deleteMutation.variables === file.id}
              />
            ))}
          </AnimatePresence>
        </div>
      )}
    </motion.div>
  );
}

interface FileCardProps {
  file: FileMetadata;
  index: number;
  selected: boolean;
  onToggleSelect: () => void;
  onDelete: () => void;
  onDownload: () => void;
  isDeleting: boolean;
}

function FileCard({ file, index, selected, onToggleSelect, onDelete, onDownload, isDeleting }: FileCardProps) {
  const fileIcon = getFileIcon(file.file_type);
  const formattedSize = formatFileSize(file.file_size);
  const formattedDate = format(new Date(file.upload_date), 'MMM d, yyyy');

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95 }}
      transition={{ duration: 0.3, delay: index * 0.05 }}
      className={`
        group flex items-center gap-4 p-4 rounded-xl transition-all duration-200
        ${selected 
          ? 'bg-primary-50 border-2 border-primary-300 hover:border-primary-400' 
          : 'bg-surface-50/50 hover:bg-surface-100/50 border border-surface-100 hover:border-surface-200'
        }
      `}
    >
      {/* Checkbox */}
      <button
        onClick={onToggleSelect}
        className={`
          flex-shrink-0 w-5 h-5 rounded flex items-center justify-center border-2 transition-all
          ${selected
            ? 'bg-primary-500 border-primary-500'
            : 'border-surface-300 hover:border-primary-400 hover:bg-primary-50'
          }
        `}
        title={selected ? 'Deselect file' : 'Select file for search'}
      >
        {selected && <CheckSquare className="w-4 h-4 text-white" />}
      </button>

      {/* File Icon */}
      <div className={`
        w-12 h-12 rounded-xl flex items-center justify-center transition-all duration-200
        ${getFileIconBg(file.file_type)}
      `}>
        {fileIcon}
      </div>

      {/* File Info */}
      <div className="flex-1 min-w-0">
        <h3 className="font-medium text-surface-900 truncate group-hover:text-primary-600 transition-colors">
          {file.original_filename}
        </h3>
        <div className="flex items-center gap-4 mt-1 text-sm text-surface-500">
          <span className="flex items-center gap-1">
            <HardDrive className="w-3.5 h-3.5" />
            {formattedSize}
          </span>
          <span className="flex items-center gap-1">
            <Calendar className="w-3.5 h-3.5" />
            {formattedDate}
          </span>
          <span className="flex items-center gap-1">
            <Layers className="w-3.5 h-3.5" />
            {file.chunk_count} chunks
          </span>
        </div>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
        <button
          onClick={onDownload}
          className="btn-icon hover:bg-primary-50 hover:text-primary-600"
          title="Download file"
        >
          <Download className="w-4 h-4" />
        </button>
        <button
          onClick={onDelete}
          disabled={isDeleting}
          className="btn-icon hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
          title="Delete file"
        >
          {isDeleting ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Trash2 className="w-4 h-4" />
          )}
        </button>
      </div>
    </motion.div>
  );
}

function getFileIcon(fileType: string) {
  const iconClass = "w-6 h-6";
  
  switch (fileType) {
    case '.pdf':
      return <FileText className={`${iconClass} text-red-500`} />;
    case '.docx':
    case '.doc':
      return <FileText className={`${iconClass} text-blue-500`} />;
    case '.xlsx':
    case '.xls':
    case '.csv':
      return <FileSpreadsheet className={`${iconClass} text-emerald-500`} />;
    case '.txt':
    case '.md':
      return <FileType className={`${iconClass} text-surface-500`} />;
    default:
      return <File className={`${iconClass} text-surface-400`} />;
  }
}

function getFileIconBg(fileType: string) {
  switch (fileType) {
    case '.pdf':
      return 'bg-red-50';
    case '.docx':
    case '.doc':
      return 'bg-blue-50';
    case '.xlsx':
    case '.xls':
    case '.csv':
      return 'bg-emerald-50';
    case '.txt':
    case '.md':
      return 'bg-surface-100';
    default:
      return 'bg-surface-100';
  }
}

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

