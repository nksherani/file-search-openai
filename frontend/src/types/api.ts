export interface FileMetadata {
  id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  file_type: string;
  upload_date: string;
  chunk_count: number;
}

export interface FileUploadResponse {
  success: boolean;
  message: string;
  file?: FileMetadata;
}

export interface FileDeleteResponse {
  success: boolean;
  message: string;
  deleted_file_id?: string;
}

export interface FileListResponse {
  success: boolean;
  files: FileMetadata[];
  total_count: number;
}

export interface Citation {
  file_id: string;
  filename: string;
  page_number?: number;
  chunk_index: number;
  relevance_score: number;
}

export interface SourceReference {
  citation: Citation;
  source_text: string;
  context_before?: string;
  context_after?: string;
}

export interface SearchRequest {
  query: string;
  top_k?: number;
  file_ids?: string[];
}

export interface SearchResponse {
  success: boolean;
  query: string;
  natural_language_response: string;
  sources: SourceReference[];
  total_sources_found: number;
}

export interface HealthResponse {
  status: string;
  version: string;
  pinecone_connected: boolean;
  openai_connected: boolean;
}

