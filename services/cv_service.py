import uuid
from repositories.cv_repository import CvRepository 
from services.llm_service import LLMService
from fastapi import UploadFile
import PyPDF2
from docx import Document
import io
import json
from typing import List, Dict, Any

class CvService:
    def __init__(self, cv_repository: CvRepository, llm_service: LLMService):
        self.cv_repository = cv_repository
        self.llm_service = llm_service

    def get_cv(self, cv_id: str):
        return self.cv_repository.get_cv_by_id(cv_id)
    
    async def extract_text_from_files(self, files: List[UploadFile]) -> List[dict]:
        """
        Extract text from multiple CV files (PDF, DOCX, TXT)
        """
        results = []
        
        for file in files:
            file_info = {
                "filename": file.filename,
                "content": "",
                "file_type": file.content_type,
                "size": 0,
                "status": "success",
                "error_message": None
            }
            
            try:
                # Read file content
                content = await file.read()
                file_info["size"] = len(content)
                
                # Extract text based on file type
                if file.content_type == "application/pdf" or file.filename.lower().endswith('.pdf'):
                    file_info["content"] = self._extract_text_from_pdf(content)
                elif file.content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or file.filename.lower().endswith('.docx'):
                    file_info["content"] = self._extract_text_from_docx(content)
                elif file.content_type == "text/plain" or file.filename.lower().endswith('.txt'):
                    file_info["content"] = content.decode('utf-8', errors='ignore')
                else:
                    file_info["status"] = "error"
                    file_info["error_message"] = f"Unsupported file type: {file.content_type}"
                    
            except UnicodeDecodeError as e:
                file_info["status"] = "error"
                file_info["error_message"] = f"Text encoding error: {str(e)}"
            except Exception as e:
                file_info["status"] = "error"
                file_info["error_message"] = str(e)
            
            results.append(file_info)
            
        return results
    
    def _extract_text_from_pdf(self, content: bytes) -> str:
        """Extract text from PDF file"""
        try:
            pdf_file = io.BytesIO(content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text = ""
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
                
            return text.strip()
        except PyPDF2.errors.PdfReadError as e:
            raise ValueError(f"Invalid PDF file: {str(e)}")
        except Exception as e:
            raise ValueError(f"Error extracting text from PDF: {str(e)}")
    
    def _extract_text_from_docx(self, content: bytes) -> str:
        """Extract text from DOCX file"""
        try:
            doc_file = io.BytesIO(content)
            doc = Document(doc_file)
            
            text = ""
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text += paragraph.text + "\n"
                
            return text.strip()
        except Exception as e:
            raise ValueError(f"Error extracting text from DOCX: {str(e)}")
    
    def save_cv(self, cv_data: dict) -> str:
        cv_id = str(uuid.uuid4())
        cv_data['id'] = cv_id
        self.cv_repository.save_cv(cv_data)
        return cv_id

    async def process_cv(self, files: List[UploadFile]) -> List[Dict[str, Any]]:
        results = []
        extracted_data = await self.extract_text_from_files(files)
        
        for data in extracted_data:
            result = {
                "filename": data["filename"],
                "file_type": data["file_type"],
                "size": data["size"],
                "extraction_status": data["status"],
                "extraction_error": data.get("error_message")
            }
            
            if data["status"] == "success" and data["content"]:
                try:
                    # Analyze CV content with AI
                    analysis = await self.llm_service.analyze_cv_with_ai(data["content"])
                    
                    # Save to database
                    cv_id = self.save_cv({
                        "content": data["content"],
                        "analysis": analysis,
                        "filename": data["filename"]
                    })
                    
                    result["cv_id"] = cv_id
                    result["analysis"] = analysis
                    result["processing_status"] = "success"
                    
                except Exception as e:
                    result["processing_status"] = "error"
                    result["processing_error"] = str(e)
            else:
                result["processing_status"] = "skipped"
                result["processing_error"] = "No content to process"
            
            results.append(result)

        return results