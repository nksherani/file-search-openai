import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { motion, AnimatePresence } from 'framer-motion';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Upload, FileText, X, CheckCircle2, Loader2, AlertCircle } from 'lucide-react';
import toast from 'react-hot-toast';
import { uploadFile } from '../services/api';

interface UploadingFile {
  id: string;
  file: File;
  status: 'uploading' | 'success' | 'error';
  error?: string;
}

export default function FileUpload() {
  const [uploadingFiles, setUploadingFiles] = useState<UploadingFile[]>([]);
  const queryClient = useQueryClient();

  const uploadMutation = useMutation({
    mutationFn: uploadFile,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['files'] });
    },
  });

  const handleUpload = useCallback(async (file: File, tempId: string) => {
    try {
      await uploadMutation.mutateAsync(file);
      setUploadingFiles(prev =>
        prev.map(f =>
          f.id === tempId ? { ...f, status: 'success' as const } : f
        )
      );
      toast.success(`${file.name} uploaded successfully`);
      
      // Remove from list after a delay
      setTimeout(() => {
        setUploadingFiles(prev => prev.filter(f => f.id !== tempId));
      }, 2000);
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Upload failed';
      setUploadingFiles(prev =>
        prev.map(f =>
          f.id === tempId ? { ...f, status: 'error' as const, error: message } : f
        )
      );
      toast.error(`Failed to upload ${file.name}: ${message}`);
    }
  }, [uploadMutation]);

  const onDrop = useCallback((acceptedFiles: File[]) => {
    acceptedFiles.forEach(file => {
      const tempId = `${Date.now()}-${file.name}`;
      setUploadingFiles(prev => [
        ...prev,
        { id: tempId, file, status: 'uploading' }
      ]);
      handleUpload(file, tempId);
    });
  }, [handleUpload]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'text/plain': ['.txt'],
      'text/markdown': ['.md'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'application/msword': ['.doc'],
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
      'application/vnd.ms-excel': ['.xls'],
      'text/csv': ['.csv'],
    },
    maxSize: 50 * 1024 * 1024, // 50MB
  });

  const removeFile = (id: string) => {
    setUploadingFiles(prev => prev.filter(f => f.id !== id));
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.1 }}
      className="card p-6"
    >
      <div className="flex items-center gap-3 mb-6">
        <div className="w-10 h-10 rounded-xl bg-primary-50 flex items-center justify-center">
          <Upload className="w-5 h-5 text-primary-600" />
        </div>
        <div>
          <h2 className="font-display font-semibold text-lg text-surface-900">Upload Files</h2>
          <p className="text-sm text-surface-500">Drag and drop or click to upload documents</p>
        </div>
      </div>

      {/* Dropzone */}
      <div
        {...getRootProps()}
        className={`
          relative border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer
          transition-all duration-300 group
          ${isDragActive
            ? 'border-primary-400 bg-primary-50/50'
            : 'border-surface-200 hover:border-primary-300 hover:bg-surface-50/50'
          }
        `}
      >
        <input {...getInputProps()} />
        
        <motion.div
          animate={isDragActive ? { scale: 1.05 } : { scale: 1 }}
          transition={{ duration: 0.2 }}
          className="flex flex-col items-center"
        >
          <div className={`
            w-16 h-16 rounded-2xl flex items-center justify-center mb-4 transition-all duration-300
            ${isDragActive
              ? 'bg-primary-100 text-primary-600'
              : 'bg-surface-100 text-surface-400 group-hover:bg-primary-50 group-hover:text-primary-500'
            }
          `}>
            <Upload className="w-8 h-8" />
          </div>
          
          <p className="text-surface-700 font-medium mb-1">
            {isDragActive ? 'Drop files here' : 'Drop files here or click to browse'}
          </p>
          <p className="text-sm text-surface-500">
            PDF, TXT, DOCX, XLSX, CSV, MD • Max 50MB per file
          </p>
        </motion.div>

        {/* Drag overlay */}
        <AnimatePresence>
          {isDragActive && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-primary-500/5 rounded-2xl flex items-center justify-center"
            >
              <div className="w-20 h-20 rounded-full bg-primary-100 flex items-center justify-center">
                <Upload className="w-10 h-10 text-primary-600" />
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Uploading Files */}
      <AnimatePresence>
        {uploadingFiles.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="mt-6 space-y-3"
          >
            {uploadingFiles.map(({ id, file, status, error }) => (
              <motion.div
                key={id}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                className={`
                  flex items-center gap-3 p-4 rounded-xl border
                  ${status === 'success' ? 'bg-emerald-50 border-emerald-200' :
                    status === 'error' ? 'bg-red-50 border-red-200' :
                    'bg-surface-50 border-surface-200'}
                `}
              >
                <div className={`
                  w-10 h-10 rounded-lg flex items-center justify-center
                  ${status === 'success' ? 'bg-emerald-100' :
                    status === 'error' ? 'bg-red-100' :
                    'bg-white'}
                `}>
                  <FileText className={`
                    w-5 h-5
                    ${status === 'success' ? 'text-emerald-600' :
                      status === 'error' ? 'text-red-600' :
                      'text-surface-500'}
                  `} />
                </div>
                
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-surface-900 truncate">{file.name}</p>
                  <p className="text-sm text-surface-500">
                    {status === 'uploading' ? 'Uploading & indexing...' :
                      status === 'success' ? 'Uploaded successfully' :
                      error || 'Upload failed'}
                  </p>
                </div>
                
                {status === 'uploading' ? (
                  <Loader2 className="w-5 h-5 text-primary-500 animate-spin" />
                ) : status === 'success' ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                ) : (
                  <button onClick={() => removeFile(id)} className="btn-icon">
                    <X className="w-5 h-5 text-red-500" />
                  </button>
                )}
              </motion.div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

