import os
from typing import Dict, Any
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_environment_config(env: str = None) -> Dict[str, Any]:
    """
    Get environment-specific configuration based on the ENV variable.
    Falls back to 'local' if no environment is specified.
    """
    if env is None:
        env = os.getenv('ENV', 'local')
    
    configs = {
        'local': {
            # Application Configuration
            'APP_NAME': 'CuddlyNest MCPs',
            'ENV': 'local',
            'DEBUG': True,
            'LOG_LEVEL': 'INFO',
            
            # Database Environment
            'DB_ENV': 'local',
            
            # MongoDB Configuration (Load from .env)
            'MONGO_HOST': os.getenv('MONGO_HOST', 'localhost'),
            'MONGO_URI': os.getenv('MONGO_URI', f"mongodb://{os.getenv('MONGO_HOST', 'localhost')}:27017/"),
            'MONGO_PORT': int(os.getenv('MONGO_PORT', '27017')),
            'MONGO_USER': os.getenv('MONGO_USER', 'admin'),
            'MONGO_PASSWORD': os.getenv('MONGO_PASSWORD', 'admin_password'),
            'MONGO_DB_NAME': os.getenv('MONGO_DB_NAME', 'CuddlylocalDB'),
            'MONGO_COLLECTION': os.getenv('MONGO_COLLECTION', 'property_hub'),

            # Translation API Configuration
            'TRANSLATION_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate',
            'TRANSLATION_BATCH_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate_batch',
            'TRANSLATION_RATE_LIMIT_DELAY': 0.5,
            'TRANSLATION_MAX_RETRIES': 3,
            'TRANSLATION_RETRY_DELAY': 2,
            'TRANSLATION_TIMEOUT': 60,
            'TRANSLATION_LANGUAGE_DELAY': 2.0,
            'TRANSLATION_MAX_PROCESSING_TIME': 300,
            
            # Smart Batching Configuration
            'TRANSLATION_BATCH_SIZE': 8,
            'TRANSLATION_BATCH_DELAY': 0.5,
            'TRANSLATION_ENABLE_BATCHING': True,
            'TRANSLATION_BATCH_FALLBACK': True,
            
            # CORS Configuration
            'ALLOWED_CORS_ORIGINS': [
                "http://local.cuddlynest.com",
                "http://localhost:3000",
                "http://localhost:3001",
                "http://localhost:8000",
            ]
        },

        'dev': {
            # Application Configuration
            'APP_NAME': 'MCP Translation Server',
            'ENV': 'dev',
            'DEBUG': False,
            'LOG_LEVEL': 'INFO',
            'VERSION': '0.1.0',
            
            # Database Environment
            'DB_ENV': 'dev',
            
            # MongoDB Configuration (Load from Parameter Store for MONGO_URI, others from env)
            'MONGO_HOST': os.getenv('MONGO_HOST', 'dev-rand-mongodb-unsha.ijzy8.mongodb.net'),
            # 'MONGO_URI': os.getenv('MONGO_URI'),  # Will be loaded from Parameter Store
            'MONGO_URI': 'mongodb+srv://staging_mongodb:<DATABASE_PASSWORD>@staging-stays-team.7vsv3n.mongodb.net/cuddlynest?retryWrites=true&w=majority',
            'MONGO_PORT': int(os.getenv('MONGO_PORT', '27017')),
            'MONGO_USER': os.getenv('MONGO_USER', 'devmongodb'),
            'MONGO_PASSWORD': os.getenv('MONGO_PASSWORD', 'devmongodb'),
            'MONGO_DB_NAME': 'cuddlynest',
            'MONGO_COLLECTION': 'property_hub',
            
            # MongoDB Timeout Configuration for Dev Environment
            'MONGO_SERVER_SELECTION_TIMEOUT': int(os.getenv('MONGO_SERVER_SELECTION_TIMEOUT', '30000')),  # 30 seconds
            'MONGO_CONNECT_TIMEOUT': int(os.getenv('MONGO_CONNECT_TIMEOUT', '20000')),  # 20 seconds
            'MONGO_SOCKET_TIMEOUT': int(os.getenv('MONGO_SOCKET_TIMEOUT', '30000')),  # 30 seconds
            'MONGO_MAX_POOL_SIZE': int(os.getenv('MONGO_MAX_POOL_SIZE', '50')),
            
            # Translation API Configuration
            'TRANSLATION_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate',
            'TRANSLATION_BATCH_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate_batch',
            'TRANSLATION_RATE_LIMIT_DELAY': 0.5,
            'TRANSLATION_MAX_RETRIES': 3,
            'TRANSLATION_RETRY_DELAY': 2,
            'TRANSLATION_TIMEOUT': int(os.getenv('TRANSLATION_TIMEOUT', '60')),  # 60 seconds timeout for dev
            'TRANSLATION_LANGUAGE_DELAY': 2.0,
            'TRANSLATION_MAX_PROCESSING_TIME': 300,
            
            # Smart Batching Configuration
            'TRANSLATION_BATCH_SIZE': 8,
            'TRANSLATION_BATCH_DELAY': 0.5,
            'TRANSLATION_ENABLE_BATCHING': True,
            'TRANSLATION_BATCH_FALLBACK': True,
            
            # Server Configuration
            'HOST': '0.0.0.0',
            'PORT': 3000,
            
            # CORS Configuration
            'ALLOWED_CORS_ORIGINS': [
                "http://local.cuddlynest.com",
                "http://localhost:3000",
                "http://localhost:3001",
                "https://dev.cuddlynest.com",
                "https://staging.cuddlynest.com",
                "https://front.cuddlynest.com",
                "https://feature.cuddlynest.com",
                "https://dev-flights.cuddlynest.com",
                "https://dev-flights.cuddlynest.com",
                "http://localhost:8000",
            ]
        },
        
        'staging': {
            # Application Configuration
            'APP_NAME': 'MCP Translation Server',
            'ENV': 'staging',
            'DEBUG': False,
            'LOG_LEVEL': 'INFO',
            'VERSION': '0.1.0',
            
            # Database Environment
            'DB_ENV': 'staging',
            
            # MongoDB Configuration (Load from Parameter Store for MONGO_URI, others from env)
            'MONGO_HOST': os.getenv('MONGO_HOST', 'stag-rand-mongodb-unsha.ijzy8.mongodb.net'),
            'MONGO_URI': os.getenv('MONGO_URI'),  # Will be loaded from Parameter Store
            'MONGO_PORT': int(os.getenv('MONGO_PORT', '27017')),
            'MONGO_USER': os.getenv('MONGO_USER', 'prodmongodb'),
            'MONGO_PASSWORD': os.getenv('MONGO_PASSWORD', os.environ.get("SECRET", "")),
            'MONGO_DB_NAME': 'cuddlynest',
            'MONGO_COLLECTION': 'property_hub',
            
            # Translation API Configuration
            'TRANSLATION_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate',
            'TRANSLATION_BATCH_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate_batch',
            'TRANSLATION_RATE_LIMIT_DELAY': 0.5,
            'TRANSLATION_MAX_RETRIES': 3,
            'TRANSLATION_RETRY_DELAY': 2,
            'TRANSLATION_TIMEOUT': 30,
            'TRANSLATION_LANGUAGE_DELAY': 2.0,
            'TRANSLATION_MAX_PROCESSING_TIME': 300,
            
            # Smart Batching Configuration
            'TRANSLATION_BATCH_SIZE': 8,
            'TRANSLATION_BATCH_DELAY': 0.5,
            'TRANSLATION_ENABLE_BATCHING': True,
            'TRANSLATION_BATCH_FALLBACK': True,
            
            # Server Configuration
            'HOST': '0.0.0.0',
            'PORT': 3000,
            
            # CORS Configuration
            'ALLOWED_CORS_ORIGINS': [
                "http://local.cuddlynest.com",
                "http://localhost:3000",
                "http://localhost:3001",
                "https://staging.cuddlynest.com",
                "https://front.cuddlynest.com",
                "https://feature.cuddlynest.com",
                "https://dev-flights.cuddlynest.com",
                "https://staging-flights.cuddlynest.com",
            ]
        },
        
        'production': {
            # Application Configuration
            'APP_NAME': 'MCP Translation Server',
            'ENV': 'production',
            'DEBUG': False,
            'LOG_LEVEL': 'WARNING',
            'VERSION': '0.1.0',
            
            # Database Environment
            'DB_ENV': 'production',
            
            # MongoDB Configuration (Load from Parameter Store for MONGO_URI, others from env)
            'MONGO_HOST': os.getenv('MONGO_HOST', 'prod-mongodb-unsha.ijzy8.mongodb.net'),
            'MONGO_URI': os.getenv('MONGO_URI'),  # Will be loaded from Parameter Store
            'MONGO_PORT': int(os.getenv('MONGO_PORT', '27017')),
            'MONGO_USER': os.getenv('MONGO_USER', 'prodmongodb'),
            'MONGO_PASSWORD': os.getenv('MONGO_PASSWORD', ''),
            'MONGO_DB_NAME': 'cuddlynest',
            'MONGO_COLLECTION': 'property_hub',
            # Translation API Configuration
            'TRANSLATION_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate',
            'TRANSLATION_BATCH_API_URL': 'https://dev-cn-models-m2m-translation.cuddlynest.com/translate_batch',
            'TRANSLATION_RATE_LIMIT_DELAY': 0.5,
            'TRANSLATION_MAX_RETRIES': 3,
            'TRANSLATION_RETRY_DELAY': 2,
            'TRANSLATION_TIMEOUT': 30,
            'TRANSLATION_LANGUAGE_DELAY': 2.0,
            'TRANSLATION_MAX_PROCESSING_TIME': 300,
            
            # Smart Batching Configuration
            'TRANSLATION_BATCH_SIZE': 8,
            'TRANSLATION_BATCH_DELAY': 0.5,
            'TRANSLATION_ENABLE_BATCHING': True,
            'TRANSLATION_BATCH_FALLBACK': True,
            
            # Server Configuration
            'HOST': '0.0.0.0',
            'PORT': 3000,
            
            # CORS Configuration
            'ALLOWED_CORS_ORIGINS': [
                "https://cuddlynest.com",
                "https://www.cuddlynest.com",
                "https://front.cuddlynest.com",
                "https://flights.cuddlynest.com",
            ]
        }
    }
    
    return configs.get(env, configs['local'])