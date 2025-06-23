from fastapi import APIRouter

# Create main API router
api_router = APIRouter()

# Import and include routers
from .translation import router as translation_router
from .st_translation import router as st_translation_router
from .fetch_translation import router as fetch_translation_router
# Include all API routers
api_router.include_router(translation_router)
api_router.include_router(st_translation_router)
api_router.include_router(fetch_translation_router)

__all__ = ["api_router"]
