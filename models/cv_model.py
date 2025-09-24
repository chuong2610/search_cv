from pydantic import BaseModel
from typing import List, Optional

class CV(BaseModel):
    id: str 
    content: str


class CVExtractResponse(BaseModel):
    success: bool
    data: List[dict]
    message: Optional[str] = None

class CVFileInfo(BaseModel):
    filename: str
    content: str
    file_type: str
    size: int
    status: str
    error_message: Optional[str] = None