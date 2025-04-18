import time
import logging
from typing import Dict, Any, List, Tuple
from src.utils.batch_translator import process_smart_batch_translations
from src.utils.translator import is_cancellation_requested
from environments.environments import get_environment_config

logger = logging.getLogger(__name__)


def process_language_translations(text_batches, target_languages):
    """
    Process translations for multiple languages with timeout and cancellation support.
    
    Args:
        text_batches: Dict with language codes as keys and text batches as values
        target_languages: List of target language codes
    
    Returns:
        Dict with language codes as keys and translation results as values
    """
    config = get_environment_config()
    max_processing_time = config.get("TRANSLATION_MAX_PROCESSING_TIME", 600)
    language_delay = config.get("TRANSLATION_LANGUAGE_DELAY", 2.0)
    
    start_time = time.time()
    batch_results = {}
    
    for i, (target_lang, text_batch) in enumerate(text_batches.items()):
        if text_batch:
            elapsed_time = time.time() - start_time
            if elapsed_time > max_processing_time:
                logger.warning(f"Translation timeout reached ({elapsed_time:.1f}s), stopping processing")
                break
            
            if is_cancellation_requested():
                logger.info(f"Translation cancelled before processing language {target_lang}")
                break
                
            batch_results[target_lang] = process_smart_batch_translations(text_batch, "en", target_lang)
            
            if is_cancellation_requested():
                logger.info(f"Translation cancelled after processing language {target_lang}")
                break
            
            if i < len(text_batches) - 1:
                logger.info(f"Waiting {language_delay}s before processing next language...")
                for _ in range(int(language_delay * 10)):
                    if is_cancellation_requested():
                        logger.info("Translation cancelled during language delay")
                        break
                    time.sleep(0.1)
    
    return batch_results


def request_cancellation():
    """Request cancellation of all running translation tasks."""
    from src.utils.translator import request_cancellation as _request_cancellation
    _request_cancellation()


def is_cancellation_requested():
    """Check if cancellation has been requested."""
    from src.utils.translator import is_cancellation_requested as _is_cancellation_requested
    return _is_cancellation_requested()


def reset_cancellation():
    """Reset the cancellation flag."""
    from src.utils.translator import reset_cancellation as _reset_cancellation
    _reset_cancellation()
