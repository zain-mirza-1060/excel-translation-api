from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import signal
import logging
import asyncio
import atexit
from contextlib import asynccontextmanager
from src.api import api_router
from src.utils.translator import request_cancellation, reset_cancellation
from environments.environments import get_environment_config

logger = logging.getLogger(__name__)

def signal_handler(signum, frame):
    logger.info(f"Received signal {signum}, requesting translation cancellation...")
    request_cancellation()
    import time
    time.sleep(2)

def cleanup_resources():
    logger.info("Cleaning up resources...")

signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)
atexit.register(cleanup_resources)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up CuddlyNest Static Translation MCP...")
    try:
        reset_cancellation()
    except Exception as e:
        logger.error(f"Error during startup: {e}")
        raise
    
    yield
    
    logger.info("Shutting down CuddlyNest Static Translation MCP...")
    try:
        request_cancellation()
        cleanup_resources()
        logger.info("Shutdown completed successfully")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")

app = FastAPI(
    title="CuddlyNest Static Translation MCP",
    description="FastAPI MCP server for property data and translation services",
    version="1.0.0",
    lifespan=lifespan
)

# Get environment configuration
config = get_environment_config()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.get('ALLOWED_CORS_ORIGINS', ["*"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/", operation_id="root")
async def root():
    return {
        "message": "CuddlyNest Static Translation MCP",
        "version": "1.0.0",
        "docs": "/docs",
    }

@app.get("/health", operation_id="health_check")
async def health_check():
    try:
        from src.utils.translator import is_cancellation_requested
        
        cancellation_status = is_cancellation_requested()
        status = "healthy" if not cancellation_status else "degraded"
        
        return {
            "status": status,
            "service": "CuddlyNest Static Translation MCP",
            "shutdown_requested": cancellation_status,
            "timestamp": asyncio.get_event_loop().time()
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "CuddlyNest Static Translation MCP",
            "error": str(e),
            "timestamp": asyncio.get_event_loop().time()
        }
