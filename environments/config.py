import os
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import load_dotenv
import sys
from pathlib import Path
import json
import logging

environments_path = Path(__file__).parent.parent / "environments"
sys.path.insert(0, str(environments_path))

from environments.environments import get_environment_config

logger = logging.getLogger(__name__)

try:
    from cuddly_nest_utils.config.parameter_store_client import ParameterStoreClient
except ImportError:
    ParameterStoreClient = None
    logger.warning("ParameterStoreClient not available - using local environment variables")

load_dotenv()

class Settings(BaseSettings):
    def __init__(self, **kwargs):
        self._load_environment_defaults()
        super().__init__(**kwargs)

    def _load_environment_defaults(self):
        env = os.getenv("ENV", "local")
        env_config = get_environment_config(env)
        for key, value in env_config.items():
            if value is not None and key not in os.environ:
                if isinstance(value, list):
                    os.environ[key] = json.dumps(value)
                else:
                    os.environ[key] = str(value)

    # Application Configuration
    APP_NAME: str
    ENV: str
    DEBUG: bool
    LOG_LEVEL: str
    VERSION: str
    DB_ENV: str
    
    # MongoDB Configuration
    MONGO_HOST: str
    MONGO_URI: str = ""
    MONGO_PORT: int
    MONGO_USER: str
    MONGO_PASSWORD: str
    MONGO_DB_NAME: str
    MONGO_COLLECTION: str
    
    # Translation API Configuration
    TRANSLATION_API_URL: str
    TRANSLATION_RATE_LIMIT_DELAY: float
    TRANSLATION_MAX_RETRIES: int
    TRANSLATION_RETRY_DELAY: int
    
    # Server Configuration
    HOST: str
    PORT: int
    
    # CORS Configuration
    ALLOWED_CORS_ORIGINS: list

    model_config = {
        "env_file": ".env",
        "case_sensitive": True,
        "extra": "ignore",
        "env_prefix": "",
        "env_ignore_empty": True
    }

@lru_cache()
def get_settings() -> Settings:
    ENV = (os.getenv("ENV") or "local").lower()
    settings = Settings()

    if ENV == "local":
        logger.info("Using local environment - skipping Parameter Store")
        return settings

    if ParameterStoreClient is None:
        logger.warning("ParameterStoreClient not available - using defaults")
        return settings

    parameter_path = f"/cuddlynest-mcp/{ENV}/mcp/config"
    parameter_mapping = {
        # Secrets that need to be fetched from Parameter Store
        'MONGO_URI': 'MONGO_URI',
    }

    try:
        logger.info("Loading configuration from Parameter Store path %s", parameter_path)
        config_client = ParameterStoreClient()
        response = config_client.get_parameter(parameter_path, with_decryption=True)

        raw_value = None
        if isinstance(response, dict):
            if 'Value' in response:
                raw_value = response['Value']
            elif 'Parameter' in response and isinstance(response['Parameter'], dict):
                raw_value = response['Parameter'].get('Value')
        elif isinstance(response, str):
            raw_value = response

        if not raw_value:
            logger.warning("Parameter Store returned empty payload for %s", parameter_path)
            return settings

        parsed_config = json.loads(raw_value)
        logger.info("Loaded %d parameters from Parameter Store", len(parsed_config))

        available_keys = sorted(parsed_config.keys())
        if available_keys:
            logger.info("Parameter Store provided keys: %s", ", ".join(available_keys))
        else:
            logger.info("Parameter Store payload contained no top-level keys")

        overrides = {}
        missing_keys = []
        for param_store_key, config_key in parameter_mapping.items():
            if param_store_key in parsed_config:
                overrides[config_key] = parsed_config[param_store_key]
            else:
                missing_keys.append(param_store_key)

        if missing_keys:
            logger.info(
                "Parameter Store payload missing %d expected keys: %s",
                len(missing_keys),
                ", ".join(sorted(missing_keys))
            )

        if overrides:
            logger.info(
                "Applying %d overrides from Parameter Store for keys: %s",
                len(overrides),
                ", ".join(sorted(overrides.keys()))
            )
            return settings.model_copy(update=overrides)

        logger.info("Parameter Store payload contained no recognized keys; using defaults")

    except Exception as e:
        logger.warning("Failed to load from Parameter Store (%s). Using defaults.", e)

    return settings

settings: Settings = get_settings()
