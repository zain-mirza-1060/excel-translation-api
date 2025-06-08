from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.utils.translator import call_translation_service

router = APIRouter(prefix="/translate", tags=["translation"])

# Translation models
class TranslationRequest(BaseModel):
    text: str
    source_lang: str
    target_lang: str
    use_async: bool = True
    max_workers: int = 4

class TranslationResponse(BaseModel):
    translation: str
    cached: bool = False
    chunked: bool = False
    chunks_processed: int = 0
    response_time_ms: float = 0.0


@router.post("/", response_model=TranslationResponse, operation_id="translate_text")
async def translate_text(request: TranslationRequest):
    """
    Translate text from a source language to a target language using the CuddlyNest Translation API.
    
    This endpoint supports both synchronous and asynchronous translation.
    It can handle large chunks of text and split them into multiple parts if necessary.
    
    Example use case:
    - Translate hotel descriptions, product reviews, or travel guides.
    - Translate user-generated content into another language for localization.
    """
    try:
        result = call_translation_service(
            text=request.text,
            source_lang=request.source_lang,
            target_lang=request.target_lang,
            use_async=request.use_async,
            max_workers=request.max_workers
        )
        return TranslationResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))