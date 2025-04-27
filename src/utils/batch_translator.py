import logging
import time
from typing import Dict, Any, List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed, CancelledError

from environments.environments import get_environment_config
from src.utils.translator import call_translation_service, call_batch_translation_service, is_cancellation_requested

logger = logging.getLogger(__name__)

config = get_environment_config()
BATCH_SIZE = config.get("TRANSLATION_BATCH_SIZE", 8)
BATCH_DELAY = config.get("TRANSLATION_BATCH_DELAY", 0.5)
ENABLE_BATCHING = config.get("TRANSLATION_ENABLE_BATCHING", True)
BATCH_FALLBACK = config.get("TRANSLATION_BATCH_FALLBACK", True)


def process_smart_batch_translations(
    text_batch: List[Tuple[str, str, str]], 
    source_lang: str, 
    target_lang: str
) -> Dict[str, Dict[str, Any]]:
    """Smart batch translation with fallback to individual translation."""
    if not text_batch or is_cancellation_requested():
        return {}
    
    if not ENABLE_BATCHING or len(text_batch) < 3:
        logger.info(f"Using individual translation for {len(text_batch)} texts")
        return _process_individual_translations(text_batch, source_lang, target_lang)
    
    results = {}
    total_batches = (len(text_batch) + BATCH_SIZE - 1) // BATCH_SIZE
    
    logger.info(f"Processing {len(text_batch)} texts in {total_batches} batches (batch_size={BATCH_SIZE})")
    
    for batch_idx in range(0, len(text_batch), BATCH_SIZE):
        if is_cancellation_requested():
            break
            
        batch = text_batch[batch_idx:batch_idx + BATCH_SIZE]
        batch_id = batch_idx // BATCH_SIZE
        
        logger.info(f"Processing batch {batch_id + 1}/{total_batches} with {len(batch)} texts")
        
        try:
            batch_results = _process_batch_translation(batch, source_lang, target_lang, batch_id)
            
            if not batch_results and BATCH_FALLBACK:
                logger.warning(f"Batch {batch_id} failed, falling back to individual translation")
                batch_results = _process_individual_translations(batch, source_lang, target_lang)
            
            results.update(batch_results)
                        
        except Exception as e:
            logger.error(f"Batch {batch_id} processing failed: {str(e)}")
            if BATCH_FALLBACK:
                logger.info(f"Falling back to individual translation for batch {batch_id}")
                try:
                    fallback_results = _process_individual_translations(batch, source_lang, target_lang)
                    results.update(fallback_results)
                except Exception as fallback_error:
                    logger.error(f"Fallback also failed for batch {batch_id}: {str(fallback_error)}")
            
            if is_cancellation_requested():
                break
        
        if batch_idx + BATCH_SIZE < len(text_batch):
            for _ in range(int(BATCH_DELAY * 10)):
                if is_cancellation_requested():
                    break
                time.sleep(0.1)
    
    logger.info(f"Batch processing completed with {len(results)} results")
    return results


def _process_batch_translation(
    batch: List[Tuple[str, str, str]], 
    source_lang: str, 
    target_lang: str, 
    batch_id: int
) -> Dict[str, Dict[str, Any]]:
    """Process a batch of texts using the proper batch translation API."""
    if not batch:
        return {}
    
    # Extract texts and create keys mapping
    texts = [item[0] for item in batch]
    keys = [(item[1], item[2]) for item in batch]
    
    logger.info(f"Batch {batch_id}: Translating {len(texts)} texts using batch API")
    
    result = call_batch_translation_service(
        texts=texts,
        source_lang=source_lang,
        target_lang=target_lang,
        use_async=True
    )
    
    # Check if translation was successful
    if "Error" in str(result.get("translations", [])):
        logger.warning(f"Batch {batch_id} translation failed: {result}")
        return {}
    
    # Get translations from the result
    translations = result.get("translations", [])
    
    # Ensure we have the right number of results
    if len(translations) != len(texts):
        logger.warning(f"Batch {batch_id}: Expected {len(texts)} translations, got {len(translations)}")
        logger.warning(f"Batch result: {result}")
        return {}
    
    # Create results mapping
    batch_results = {}
    for i, (namespace, key) in enumerate(keys):
        key_name = f"{namespace}.{key}"
        batch_results[key_name] = {
            "translation": translations[i],
            "cached": result.get("cached_count", 0) > 0,
            "chunked": False,
            "chunks_processed": 1,
            "response_time_ms": result.get("response_time_ms", 0)
        }
    
    logger.info(f"Batch {batch_id} completed successfully with {len(batch_results)} results")
    return batch_results


def _process_individual_translations(
    batch: List[Tuple[str, str, str]], 
    source_lang: str, 
    target_lang: str
) -> Dict[str, Dict[str, Any]]:
    """Fallback to individual translation for a batch."""
    results = {}
    
    with ThreadPoolExecutor(max_workers=1) as executor:
        future_to_key = {}
        
        for text, namespace, key in batch:
            if is_cancellation_requested():
                break
                
            future = executor.submit(
                call_translation_service,
                text,
                source_lang,
                target_lang,
                use_async=False,
                max_workers=1
            )
            future_to_key[future] = f"{namespace}.{key}"
        
        for future in as_completed(future_to_key, timeout=30):
            if is_cancellation_requested():
                for f in future_to_key:
                    f.cancel()
                break
                
            key_name = future_to_key[future]
            try:
                result = future.result(timeout=5)
                results[key_name] = result
            except CancelledError:
                results[key_name] = {
                    "translation": "[Error: Translation cancelled]",
                    "cached": False,
                    "chunked": False,
                    "chunks_processed": 0,
                    "response_time_ms": 0
                }
            except Exception as e:
                logger.error(f"Individual translation failed for {key_name}: {str(e)}")
                original_text = next((item[0] for item in batch if f"{item[1]}.{item[2]}" == key_name), "Unknown")
                results[key_name] = {
                    "translation": f"{original_text} [Translation Error: {str(e)}]",
                    "cached": False,
                    "chunked": False,
                    "chunks_processed": 0,
                    "response_time_ms": 0
                }
    
    return results