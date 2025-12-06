# File Search - AI-Powered Document Intelligence

A full-stack application for uploading documents and searching within them using AI-powered semantic search. Get natural language responses with citations and references from your documents.

![File Search](https://img.shields.io/badge/FastAPI-0.115.5-009688?style=flat-square&logo=fastapi)
![React](https://img.shields.io/badge/React-18.3.1-61DAFB?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?style=flat-square&logo=typescript)
![Pinecone](https://img.shields.io/badge/Pinecone-Vector_DB-000000?style=flat-square)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-412991?style=flat-square&logo=openai)

## Features

- 📄 **Multi-format Support**: Upload PDF, DOCX, TXT, XLSX, CSV, and Markdown files
- 🔍 **Semantic Search**: Search your documents using natural language queries
- 🤖 **AI-Powered Responses**: Get comprehensive answers synthesized from your documents
- 📚 **Citations & References**: Every response includes source citations with actual text excerpts
- 🎨 **Modern UI**: Professional, responsive interface with smooth animations
- ⚡ **Real-time Processing**: Documents are chunked and indexed immediately upon upload

## Tech Stack

### Backend
- **FastAPI** - High-performance Python web framework
- **Pinecone** - Vector database for semantic search
- **LangChain** - LLM orchestration framework
- **OpenAI** - Embeddings (text-embedding-3-small) and LLM (GPT-4o-mini)
- **LlamaIndex** - Document indexing and retrieval

### Frontend
- **React 18** with TypeScript
- **Vite** - Fast build tool
- **Tailwind CSS** - Utility-first CSS framework
- **Framer Motion** - Smooth animations
- **TanStack Query** - Server state management

## Prerequisites

- Python 3.10+
- Node.js 18+
- OpenAI API key
- Pinecone API key

## Setup

### 1. Clone the repository

```bash
git clone <repository-url>
cd file-search
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env file from template
# Copy config_template.txt to .env and fill in your API keys
```

Create a `.env` file in the `backend` directory:

```env
# OpenAI & Pinecone
OPENAI_API_KEY=your_openai_api_key_here
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_INDEX_NAME=file-search-index

# Azure Blob Storage (for file storage)
AZURE_STORAGE_CONNECTION_STRING=your_azure_storage_connection_string
AZURE_STORAGE_CONTAINER_NAME=file-uploads

# MongoDB (for metadata storage)
MONGODB_CONNECTION_STRING=mongodb://localhost:27017/
MONGODB_DATABASE_NAME=file-search-db
MONGODB_COLLECTION_NAME=files

# Application Settings
UPLOAD_DIR=./uploads
MAX_FILE_SIZE_MB=50
ALLOWED_EXTENSIONS=.pdf,.txt,.docx,.doc,.xlsx,.xls,.csv,.md

# File Storage Options
# Set to True to save uploaded files (enables download functionality)
# Set to False to only index files for search (saves storage costs, disables downloads)
SAVE_UPLOADED_FILES=True
```

**Note:** For local development, you can use a local MongoDB instance. For production, configure Azure Blob Storage and a production MongoDB instance (or MongoDB Atlas).

#### File Storage Options

The `SAVE_UPLOADED_FILES` setting controls whether files are permanently stored:

- **`SAVE_UPLOADED_FILES=True` (Default)**: Files are saved to Azure Blob Storage
  - Users can download their uploaded files later
  - Requires more storage space and costs
  - Best for: Document management systems, file archives

- **`SAVE_UPLOADED_FILES=False`**: Files are only processed for search, not stored
  - Files are indexed for search but not kept after processing
  - Saves storage costs (only stores vectors and metadata)
  - Download functionality is disabled
  - Best for: Search-only use cases, cost optimization

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install
```

## Running the Application

### Start the Backend

```bash
cd backend

# Activate virtual environment if not already active
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Run the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### Start the Frontend

```bash
cd frontend

# Start development server
npm run dev
```

The frontend will be available at `http://localhost:5173`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Health check with service status |
| POST | `/api/v1/files/upload` | Upload and index a file |
| GET | `/api/v1/files` | List all uploaded files |
| DELETE | `/api/v1/files/{file_id}` | Delete a file |
| GET | `/api/v1/files/{file_id}/download` | Download a file |
| POST | `/api/v1/search` | Search documents with a query |

### API Documentation

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Usage

1. **Upload Documents**: Drag and drop or click to upload PDF, DOCX, TXT, XLSX, CSV, or MD files
2. **Wait for Indexing**: Files are automatically processed and indexed for search
3. **Search**: Switch to the Search tab and ask questions in natural language
4. **Review Results**: Get AI-generated answers with citations and source text

## Example Queries

- "What are the main topics covered in these documents?"
- "Summarize the key findings"
- "What dates are mentioned in the documents?"
- "Find information about [specific topic]"

## Project Structure

```
file-search/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── document_processor.py
│   │   │   ├── file_manager.py
│   │   │   ├── search_service.py
│   │   │   └── vector_store.py
│   │   ├── __init__.py
│   │   ├── config.py
│   │   └── models.py
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── FileList.tsx
│   │   │   ├── FileUpload.tsx
│   │   │   ├── Header.tsx
│   │   │   └── SearchPanel.tsx
│   │   ├── services/
│   │   │   └── api.ts
│   │   ├── types/
│   │   │   └── api.ts
│   │   ├── App.tsx
│   │   ├── index.css
│   │   ├── main.tsx
│   │   └── vite-env.d.ts
│   ├── index.html
│   ├── package.json
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
└── README.md
```

## Configuration Options

### Backend Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | Your OpenAI API key | Required |
| `PINECONE_API_KEY` | Your Pinecone API key | Required |
| `PINECONE_INDEX_NAME` | Pinecone index name | `file-search-index` |
| `AZURE_STORAGE_CONNECTION_STRING` | Azure Storage connection string | Optional (for file storage) |
| `AZURE_STORAGE_CONTAINER_NAME` | Azure Blob container name | `file-uploads` |
| `MONGODB_CONNECTION_STRING` | MongoDB connection string | Required |
| `MONGODB_DATABASE_NAME` | MongoDB database name | `file-search-db` |
| `MONGODB_COLLECTION_NAME` | MongoDB collection name | `files` |
| `UPLOAD_DIR` | Directory for uploaded files (local dev) | `./uploads` |
| `MAX_FILE_SIZE_MB` | Maximum file size in MB | `50` |
| `ALLOWED_EXTENSIONS` | Comma-separated allowed extensions | `.pdf,.txt,.docx,.doc,.xlsx,.xls,.csv,.md` |
| `EMBEDDING_MODEL` | OpenAI embedding model | `text-embedding-3-small` |
| `LLM_MODEL` | OpenAI LLM model | `gpt-4o-mini` |
| `CHUNK_SIZE` | Document chunk size | `1000` |
| `CHUNK_OVERLAP` | Chunk overlap size | `200` |
| `SAVE_UPLOADED_FILES` | Save files to storage (enables downloads) | `True` |

## Deployment

### Azure Deployment

For production deployment to Azure, see [AZURE_DEPLOYMENT.md](AZURE_DEPLOYMENT.md) for detailed instructions.

Quick deploy:
```bash
az deployment group create \
  --resource-group file-search-rg \
  --template-file azure-deploy.bicep \
  --parameters baseName=file-search environment=prod
```

## License

MIT License

