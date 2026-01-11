"""
Service for extracting text from various file formats (PDF, TXT).
"""

import os
from typing import Optional
from fastapi import UploadFile
import PyPDF2
from loguru import logger


class TextExtractionService:
    """Service for extracting text from uploaded files."""
    
    def __init__(self):
        self.supported_extensions = {'.pdf', '.txt'}
    
    async def extract_text(self, file: UploadFile) -> Optional[str]:
        """
        Extract text from an uploaded file.
        
        Args:
            file: UploadFile object
            
        Returns:
            Extracted text content or None if extraction fails
        """
        try:
            if not file.filename:
                return None
            
            file_extension = os.path.splitext(file.filename)[1].lower()
            
            if file_extension == '.txt':
                return await self._extract_text_from_txt(file)
            elif file_extension == '.pdf':
                return await self._extract_text_from_pdf(file)
            else:
                logger.warning(f"Unsupported file extension: {file_extension}")
                return None
                
        except Exception as e:
            logger.error(f"Error extracting text from {file.filename}: {str(e)}")
            return None
    
    async def _extract_text_from_txt(self, file: UploadFile) -> Optional[str]:
        """Extract text from a TXT file."""
        try:
            content = await file.read()
            # Try different encodings
            for encoding in ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']:
                try:
                    return content.decode(encoding)
                except UnicodeDecodeError:
                    continue
            
            logger.warning("Could not decode text file with any supported encoding")
            return None
            
        except Exception as e:
            logger.error(f"Error reading TXT file: {str(e)}")
            return None
    
    async def _extract_text_from_pdf(self, file: UploadFile) -> Optional[str]:
        """Extract text from a PDF file."""
        try:
            content = await file.read()
            
            # Use PyPDF2 to extract text
            from io import BytesIO
            pdf_reader = PyPDF2.PdfReader(BytesIO(content))
            
            text_content = []
            for page in pdf_reader.pages:
                text_content.append(page.extract_text())
            
            extracted_text = '\n'.join(text_content).strip()
            
            if not extracted_text:
                logger.warning("No text found in PDF file")
                return None
            
            return extracted_text
            
        except ImportError:
            logger.error("PyPDF2 not available for PDF text extraction")
            return None
        except Exception as e:
            logger.error(f"Error reading PDF file: {str(e)}")
            return None


