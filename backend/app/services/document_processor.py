"""Document processing service for extracting text from various file formats."""

import os
from typing import List, Dict, Any, Optional
from pathlib import Path
import csv
import io

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document


class DocumentProcessor:
    """Process documents and extract text content."""
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """Initialize document processor with chunking settings."""
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
    
    def process_file(self, file_path: str, file_id: str, filename: str) -> List[Document]:
        """Process a file and return list of document chunks."""
        extension = Path(file_path).suffix.lower()
        
        # Extract text based on file type
        if extension == ".pdf":
            text, metadata = self._extract_pdf(file_path)
        elif extension == ".txt" or extension == ".md":
            text, metadata = self._extract_text(file_path)
        elif extension in [".docx", ".doc"]:
            text, metadata = self._extract_docx(file_path)
        elif extension in [".xlsx", ".xls"]:
            text, metadata = self._extract_excel(file_path)
        elif extension == ".csv":
            text, metadata = self._extract_csv(file_path)
        else:
            raise ValueError(f"Unsupported file type: {extension}")
        
        # Create document chunks
        chunks = self._create_chunks(text, file_id, filename, metadata)
        return chunks
    
    def _extract_pdf(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from PDF file."""
        from pypdf import PdfReader
        
        reader = PdfReader(file_path)
        text_parts = []
        page_info = []
        
        for page_num, page in enumerate(reader.pages, 1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(f"[Page {page_num}]\n{page_text}")
                page_info.append({"page": page_num, "char_start": len("\n".join(text_parts[:-1]))})
        
        return "\n\n".join(text_parts), {"total_pages": len(reader.pages), "page_info": page_info}
    
    def _extract_text(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from plain text file."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        return text, {"total_lines": text.count("\n") + 1}
    
    def _extract_docx(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from Word document."""
        from docx import Document as DocxDocument
        
        doc = DocxDocument(file_path)
        paragraphs = []
        
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)
        
        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        
        return "\n\n".join(paragraphs), {"total_paragraphs": len(paragraphs)}
    
    def _extract_excel(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from Excel file."""
        from openpyxl import load_workbook
        
        wb = load_workbook(file_path, data_only=True)
        text_parts = []
        sheet_info = []
        
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            sheet_text = [f"[Sheet: {sheet_name}]"]
            
            for row in ws.iter_rows(values_only=True):
                row_text = " | ".join(str(cell) if cell is not None else "" for cell in row)
                if row_text.strip() and row_text.replace("|", "").strip():
                    sheet_text.append(row_text)
            
            if len(sheet_text) > 1:  # More than just the header
                text_parts.append("\n".join(sheet_text))
                sheet_info.append(sheet_name)
        
        return "\n\n".join(text_parts), {"sheets": sheet_info}
    
    def _extract_csv(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from CSV file."""
        text_parts = []
        row_count = 0
        
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            for row in reader:
                row_text = " | ".join(str(cell).strip() for cell in row if str(cell).strip())
                if row_text:
                    text_parts.append(row_text)
                    row_count += 1
        
        return "\n".join(text_parts), {"total_rows": row_count}
    
    def _create_chunks(
        self, 
        text: str, 
        file_id: str, 
        filename: str, 
        file_metadata: Dict[str, Any]
    ) -> List[Document]:
        """Split text into chunks with metadata."""
        chunks = self.text_splitter.split_text(text)
        
        documents = []
        for idx, chunk in enumerate(chunks):
            # Build base metadata
            metadata = {
                "file_id": file_id,
                "filename": filename,
                "chunk_index": idx,
                "total_chunks": len(chunks),
                **{k: v for k, v in file_metadata.items() if k != "page_info"}
            }
            
            # Add page number only if available (for PDFs)
            if "page_info" in file_metadata:
                # Estimate page number based on position
                page_number = self._estimate_page_number(
                    idx, len(chunks), file_metadata.get("total_pages", 1)
                )
                metadata["page_number"] = page_number
            
            doc = Document(
                page_content=chunk,
                metadata=metadata
            )
            documents.append(doc)
        
        return documents
    
    def _estimate_page_number(self, chunk_idx: int, total_chunks: int, total_pages: int) -> int:
        """Estimate page number for a chunk."""
        if total_chunks == 0 or total_pages == 0:
            return 1
        chunks_per_page = total_chunks / total_pages
        return min(int(chunk_idx / chunks_per_page) + 1, total_pages)

