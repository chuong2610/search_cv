from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse
from typing import List
from services.cv_service import CvService
from repositories.cv_repository import CvRepository
from models.cv_model import CVExtractResponse
from services.llm_service import LLMService
from services.search_service import SearchService

router = APIRouter()

# Dependency to get service instance
def get_cv_service():
    cv_repository = CvRepository()
    llm_service = LLMService()
    return CvService(cv_repository, llm_service)
def get_search_service():
    return SearchService()

@router.post("/extract-cv-text", response_model=CVExtractResponse)
async def extract_cv_text(
    files: List[UploadFile] = File(...),
    cv_service: CvService = Depends(get_cv_service)
):
    """
    API endpoint to extract text from multiple CV files
    
    Supports file types:
    - PDF (.pdf)
    - DOCX (.docx)
    - TXT (.txt)
    
    Args:
        files: List of uploaded CV files
        
    Returns:
        CVExtractResponse with extracted text data
    """
    try:
        # Validate files
        if not files:
            raise HTTPException(status_code=400, detail="No files provided")
        
        # Check file count limit (optional)
        if len(files) > 10:
            raise HTTPException(status_code=400, detail="Maximum 10 files allowed")
        
        # Process files
        result = await cv_service.process_cv(files)
        

        
        return CVExtractResponse(
            success=True,
            data=result,
            message=f"Successfully processed {len(result)} files"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content=CVExtractResponse(
                success=False,
                data=[],
                message=f"Internal server error: {str(e)}"
            ).dict()
        )

@router.get("/cv/{cv_id}")
async def get_cv(cv_id: str, cv_service: CvService = Depends(get_cv_service)):
    """
    Get CV by ID from database
    """
    try:
        cv = cv_service.get_cv(cv_id)
        if not cv:
            raise HTTPException(status_code=404, detail="CV not found")
        return cv
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/search-cv")
async def search_cv(query: str, k: int = 10, search_service: SearchService = Depends(get_search_service)):
    try:
        if not query or len(query.strip()) == 0:
            raise HTTPException(status_code=400, detail="Query parameter is required")

        results = search_service.search_cv(query, k)
        return results
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "message": "CV API is running"}
