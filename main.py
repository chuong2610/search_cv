from fastapi import FastAPI
from routes.cv_route import router as cv_router
import uvicorn

# Create FastAPI app instance
app = FastAPI(
    title="CV Text Extraction API",
    description="API for extracting text from CV files (PDF, DOCX, TXT)",
    version="1.0.0"
)

# Include routers
app.include_router(cv_router, prefix="/api/v1", tags=["CV"])

@app.get("/")
async def root():
    return {
        "message": "CV Text Extraction API", 
        "version": "1.0.0",
        "docs": "/docs"
    }

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )