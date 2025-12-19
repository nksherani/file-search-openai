"""Document processing service for extracting text from various file formats."""

import os
import time
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import csv
import io

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

# Configure logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s.%(msecs)03d - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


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
        process_start = time.time()
        extension = Path(file_path).suffix.lower()
        logger.info(f"Processing file: {filename} (type: {extension})")
        
        # Extract text based on file type
        extract_start = time.time()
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
        
        extract_duration = time.time() - extract_start
        logger.info(f"Text extraction completed in {extract_duration*1000:.2f}ms, extracted {len(text)} characters")
        
        # Create document chunks
        chunk_start = time.time()
        chunks = self._create_chunks(text, file_id, filename, metadata)
        chunk_duration = time.time() - chunk_start
        logger.info(f"Text chunking completed in {chunk_duration*1000:.2f}ms, created {len(chunks)} chunks")
        
        total_duration = time.time() - process_start
        logger.info(f"Total document processing time: {total_duration*1000:.2f}ms")
        return chunks
    
    def _extract_pdf(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text and tables from PDF file."""
        import pdfplumber
        
        pdf_start = time.time()
        text_parts = []
        page_info = []
        total_tables_found = 0
        
        with pdfplumber.open(file_path) as pdf:
            logger.info(f"PDF opened: {len(pdf.pages)} pages")
            
            for page_num, page in enumerate(pdf.pages, 1):
                page_content = []
                
                # Extract tables first
                tables = page.extract_tables()
                if tables:
                    logger.info(f"Found {len(tables)} table(s) on page {page_num}")
                    total_tables_found += len(tables)
                    
                    for table_idx, table in enumerate(tables, 1):
                        if table:
                            # Convert table to text with proper formatting
                            table_text = [f"[Table {table_idx} on Page {page_num}]"]
                            for row in table:
                                # Filter out None values and join cells with |
                                row_text = " | ".join(str(cell).strip() for cell in row if cell is not None and str(cell).strip())
                                if row_text:
                                    table_text.append(row_text)
                            
                            if len(table_text) > 1:  # More than just the header
                                page_content.append("\n".join(table_text))
                
                # Extract regular text (this will include text outside tables)
                page_text = page.extract_text() or ""
                if page_text.strip():
                    page_content.append(page_text)
                
                # Combine tables and text for this page
                if page_content:
                    text_parts.append(f"[Page {page_num}]\n" + "\n\n".join(page_content))
                    page_info.append({"page": page_num, "char_start": len("\n".join(text_parts[:-1]))})
            
            total_pages = len(pdf.pages)
        
        pdf_duration = time.time() - pdf_start
        logger.info(f"PDF extraction completed in {pdf_duration*1000:.2f}ms, found {total_tables_found} tables")
        return "\n\n".join(text_parts), {"total_pages": total_pages, "page_info": page_info, "total_tables": total_tables_found}
    
    def _extract_text(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from plain text file."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        return text, {"total_lines": text.count("\n") + 1}
    
    def _extract_docx(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from Word document."""
        from docx import Document as DocxDocument
        
        docx_start = time.time()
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
        
        docx_duration = time.time() - docx_start
        logger.info(f"DOCX extraction completed in {docx_duration*1000:.2f}ms")
        return "\n\n".join(paragraphs), {"total_paragraphs": len(paragraphs)}
    
    def _extract_excel(self, file_path: str) -> tuple[str, Dict[str, Any]]:
        """Extract text from Excel file."""
        from openpyxl import load_workbook
        
        excel_start = time.time()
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
        
        excel_duration = time.time() - excel_start
        logger.info(f"Excel extraction completed in {excel_duration*1000:.2f}ms")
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

