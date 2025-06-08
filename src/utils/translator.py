import requests
import time
import logging
import threading
from typing import Dict, Any, List

from environments.environments import get_environment_config

logger = logging.getLogger(__name__)

_cancellation_requested = threading.Event()

def request_cancellation():
    _cancellation_requested.set()
    logger.info("Translation cancellation requested")

def is_cancellation_requested():
    return _cancellation_requested.is_set()

def reset_cancellation():
    _cancellation_requested.clear()

config = get_environment_config()
translation_api_url = config.get("TRANSLATION_API_URL")
translation_batch_api_url = config.get("TRANSLATION_BATCH_API_URL")

RATE_LIMIT_DELAY = config.get("TRANSLATION_RATE_LIMIT_DELAY", 0.5)
MAX_RETRIES = config.get("TRANSLATION_MAX_RETRIES", 3)
RETRY_DELAY = config.get("TRANSLATION_RETRY_DELAY", 2)
TIMEOUT = config.get("TRANSLATION_TIMEOUT", 30)
LANGUAGE_DELAY = config.get("TRANSLATION_LANGUAGE_DELAY", 2.0)
MAX_PROCESSING_TIME = config.get("TRANSLATION_MAX_PROCESSING_TIME", 600)


def call_translation_service(text: str, source_lang: str, target_lang: str, use_async: bool = True, max_workers: int = 4):
    if is_cancellation_requested():
        logger.info("Translation cancelled before starting")
        return {
            "translation": f"[Cancelled] {text}",
            "cached": False,
            "chunked": False,
            "chunks_processed": 0,
            "response_time_ms": 0
        }
    
    payload = {
        "text": text,
        "source_lang": source_lang,
        "target_lang": target_lang,
        "use_async": use_async,
        "max_workers": max_workers,
    }

    for attempt in range(MAX_RETRIES):
        if is_cancellation_requested():
            logger.info(f"Translation cancelled during attempt {attempt + 1}")
            return {
                "translation": f"[Cancelled] {text}",
                "cached": False,
                "chunked": False,
                "chunks_processed": 0,
                "response_time_ms": 0
            }
            
        start_time = time.time()
        
        if attempt > 0:
            time.sleep(RETRY_DELAY)
        elif attempt == 0:
            time.sleep(RATE_LIMIT_DELAY)
        
        try:
            response = requests.post(
                translation_api_url, 
                json=payload, 
                headers={"accept": "application/json"},
                timeout=TIMEOUT
            )
        except requests.exceptions.RequestException as e:
            elapsed_ms = round((time.time() - start_time) * 1000, 2)
            if attempt == MAX_RETRIES - 1:
                return {
                    "translation": f"[Error: Request failed] {str(e)}",
                    "cached": False,
                    "chunked": False,
                    "chunks_processed": 0,
                    "response_time_ms": elapsed_ms
                }
            continue
        
        elapsed_ms = round((time.time() - start_time) * 1000, 2)

        if response.status_code == 429:
            logger.warning(f"Rate limit hit (429) for {source_lang}->{target_lang}, attempt {attempt + 1}/{MAX_RETRIES}")
            if attempt < MAX_RETRIES - 1:
                retry_delay = RETRY_DELAY * (attempt + 1)
                logger.info(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                continue
            else:
                logger.error(f"Max retries exceeded for {source_lang}->{target_lang}")
                return {
                    "translation": f"[Error: {response.status_code}] {response.text}",
                    "cached": False,
                    "chunked": False,
                    "chunks_processed": 0,
                    "response_time_ms": elapsed_ms
                }
        
        if response.status_code != 200:
            return {
                "translation": f"[Error: {response.status_code}] {response.text}",
                "cached": False,
                "chunked": False,
                "chunks_processed": 0,
                "response_time_ms": elapsed_ms
            }

        data = response.json()
        data["response_time_ms"] = elapsed_ms
        return data
    
    return {
        "translation": "[Error: Max retries exceeded]",
        "cached": False,
        "chunked": False,
        "chunks_processed": 0,
        "response_time_ms": 0
    }


def call_batch_translation_service(texts: List[str], source_lang: str, target_lang: str, use_async: bool = True):
    if is_cancellation_requested():
        logger.info("Batch translation cancelled before starting")
        return {
            "translations": [f"[Cancelled] {text}" for text in texts],
            "cached_count": 0,
            "total_count": len(texts),
            "cache_hit_rate": "0.0%",
            "response_time_ms": 0
        }
    
    payload = {
        "texts": texts,
        "source_lang": source_lang,
        "target_lang": target_lang,
        "use_async": use_async
    }

    for attempt in range(MAX_RETRIES):
        if is_cancellation_requested():
            logger.info(f"Batch translation cancelled during attempt {attempt + 1}")
            return {
                "translations": [f"[Cancelled] {text}" for text in texts],
                "cached_count": 0,
                "total_count": len(texts),
                "cache_hit_rate": "0.0%",
                "response_time_ms": 0
            }
            
        start_time = time.time()
        
        if attempt > 0:
            time.sleep(RETRY_DELAY)
        elif attempt == 0:
            time.sleep(RATE_LIMIT_DELAY)
        
        try:
            response = requests.post(
                translation_batch_api_url, 
                json=payload, 
                headers={"accept": "application/json"},
                timeout=TIMEOUT
            )
        except requests.exceptions.RequestException as e:
            elapsed_ms = round((time.time() - start_time) * 1000, 2)
            if attempt == MAX_RETRIES - 1:
                return {
                    "translations": [f"[Error: Request failed] {str(e)}" for _ in texts],
                    "cached_count": 0,
                    "total_count": len(texts),
                    "cache_hit_rate": "0.0%",
                    "response_time_ms": elapsed_ms
                }
            continue
        
        elapsed_ms = round((time.time() - start_time) * 1000, 2)

        if response.status_code == 429:
            logger.warning(f"Rate limit hit (429) for batch {source_lang}->{target_lang}, attempt {attempt + 1}/{MAX_RETRIES}")
            if attempt < MAX_RETRIES - 1:
                retry_delay = RETRY_DELAY * (attempt + 1)
                logger.info(f"Retrying in {retry_delay} seconds...")
                time.sleep(retry_delay)
                continue
            else:
                logger.error(f"Max retries exceeded for batch {source_lang}->{target_lang}")
                return {
                    "translations": [f"[Error: {response.status_code}] {response.text}" for _ in texts],
                    "cached_count": 0,
                    "total_count": len(texts),
                    "cache_hit_rate": "0.0%",
                    "response_time_ms": elapsed_ms
                }
        
        if response.status_code != 200:
            return {
                "translations": [f"[Error: {response.status_code}] {response.text}" for _ in texts],
                "cached_count": 0,
                "total_count": len(texts),
                "cache_hit_rate": "0.0%",
                "response_time_ms": elapsed_ms
            }

        data = response.json()
        data["response_time_ms"] = elapsed_ms
        return data
    
    return {
        "translations": ["[Error: Max retries exceeded]" for _ in texts],
        "cached_count": 0,
        "total_count": len(texts),
        "cache_hit_rate": "0.0%",
        "response_time_ms": 0
    }
