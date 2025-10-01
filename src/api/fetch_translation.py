from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any, Optional
from src.utils.database import db

# Create router for fetch translation endpoints
router = APIRouter(prefix="/fetch-translation", tags=["Fetch Translation"])


@router.get("/static/{identifier}", operation_id="fetch_static_translation")
async def fetch_static_translation(
    identifier: str,
    languages: str = Query(..., description="Comma-separated list of language codes to fetch (e.g., 'fr,ar,de')")
):
    """
    Fetch static translation data by identifier and languages.
    
    This endpoint retrieves translation data for a specific identifier and one or more
    languages. The data is stored in separate documents with the key format:
    "{identifier}_{language_code}".
    
    Database structure:
    {
        "identifier_language": {
            "namespace": {
                "key": "translated_text"
            }
        }
    }
    
    Example for identifier="home" and languages="fr,ar":
    {
        "identifier": "home",
        "languages_requested": ["fr", "ar"],
        "languages_found": ["fr", "ar"],
        "missing_languages": [],
        "data": {
            "fr": {
                "web.header": {
                    "home": "Page d'accueil",
                    "preferences": "préférences"
                }
            },
            "ar": {
                "web.header": {
                    "home": "الصفحة الرئيسية",
                    "preferences": "التفضيلات"
                }
            }
        }
    }
    
    Args:
        identifier: Unique identifier for the translation set
        languages: Comma-separated list of language codes (e.g., 'fr,ar,de')
    
    Returns:
        JSON response with translation data for all requested languages
    """
    try:
        # Parse languages from comma-separated string
        requested_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not requested_languages:
            raise HTTPException(status_code=400, detail="At least one language must be provided")
        
        # Fetch data for all requested languages
        found_data = {}
        missing_languages = []
        
        for language in requested_languages:
            doc_id = f"{identifier}_{language}"
            
            # Check if document exists
            doc = db.static_translation_collection.find_one({"_id": doc_id})
            if doc:
                # Remove _id from response
                doc.pop("_id", None)
                found_data[language] = doc
            else:
                missing_languages.append(language)
        
        # Check if any data was found
        if not found_data:
            raise HTTPException(
                status_code=404, 
                detail=f"Translation data for identifier '{identifier}' not found for any of the requested languages: {', '.join(requested_languages)}"
            )
        
        response = {
            "identifier": identifier,
            "languages_requested": requested_languages,
            "languages_found": list(found_data.keys()),
            "missing_languages": missing_languages,
            "data": found_data
        }
        
        return response
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dynamic/{property_id}", operation_id="fetch_dynamic_translation")
async def fetch_dynamic_translation(
    property_id: str,
    languages: str = Query(..., description="Comma-separated list of language codes to fetch (e.g., 'fr,ar,de')")
):
    """
    Fetch dynamic translation data by property_id and languages.
    
    This endpoint retrieves translation data for a specific property and one or more
    languages from the "translated_property_hub" collection.
    
    Database structure:
    {
        "property_id": {
            "languages": {
                "language_code": {
                    "description": "translated_description",
                    "is_original": false
                }
            }
        }
    }
    
    Example for property_id="12345" and languages="fr,ar":
    {
        "property_id": "12345",
        "languages_requested": ["fr", "ar"],
        "languages_found": ["fr", "ar"],
        "missing_languages": [],
        "data": {
            "translations": {
                "fr": {
                    "value": "Description en français",
                    "is_original": false
                },
                "ar": {
                    "value": "الوصف باللغة العربية",
                    "is_original": false
                }
            }
        }
    }
    
    Args:
        property_id: Unique property identifier
        languages: Comma-separated list of language codes (e.g., 'fr,ar,de')
    
    Returns:
        JSON response with translation data for all requested languages
    """
    try:
        # Parse languages from comma-separated string
        requested_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not requested_languages:
            raise HTTPException(status_code=400, detail="At least one language must be provided")
        
        # Convert property_id to integer and check if it exists
        try:
            property_id_int = int(property_id)
        except ValueError:
            raise HTTPException(
                status_code=400, 
                detail=f"Property ID '{property_id}' must be a valid integer"
            )
        
        doc = db.db["translated_property_hub"].find_one({"_id": property_id_int})
        if not doc:
            raise HTTPException(
                status_code=404, 
                detail=f"Property ID '{property_id}' not found in dynamic translations"
            )
        
        # Remove _id from response
        doc.pop("_id", None)
        
        # Filter and format response
        formatted_data = {}
        missing_languages = []
        
        # Handle the actual data structure from translated_property_hub
        if "languages" in doc:
            # New structure with languages object
            languages_data = doc["languages"]
            filtered_translations = {}
            
            # Check which languages are available
            for lang in requested_languages:
                if lang in languages_data:
                    lang_data = languages_data[lang]
                    if isinstance(lang_data, dict):
                        # Extract the actual translation value
                        translation_value = lang_data.get("description", "")
                        is_original = lang_data.get("is_original", False)
                        filtered_translations[lang] = {
                            "value": translation_value,
                            "is_original": is_original
                        }
                    else:
                        filtered_translations[lang] = {
                            "value": lang_data,
                            "is_original": False
                        }
                else:
                    missing_languages.append(lang)
            
            if filtered_translations:
                formatted_data["translations"] = filtered_translations
        else:
            # Fallback for other structures
            for field, field_data in doc.items():
                if isinstance(field_data, dict) and "translations" in field_data:
                    translations = field_data["translations"]
                    filtered_translations = {}
                    
                    # Check which languages are available
                    for lang in requested_languages:
                        if lang in translations:
                            filtered_translations[lang] = translations[lang]
                        else:
                            missing_languages.append(lang)
                    
                    if filtered_translations:
                        formatted_data[field] = {
                            "translations": filtered_translations,
                            "original_value": field_data.get("original_value", ""),
                            "notes": field_data.get("notes", "")
                        }
        
        if not formatted_data:
            raise HTTPException(
                status_code=404, 
                detail=f"No data found for property ID '{property_id}' with requested languages"
            )
        
        # Extract languages found from the formatted data
        languages_found = []
        if "translations" in formatted_data:
            languages_found = list(formatted_data["translations"].keys())
        else:
            languages_found = list(set(lang for field_data in formatted_data.values() 
                                     if isinstance(field_data, dict) and "translations" in field_data
                                     for lang in field_data["translations"].keys()))
        
        response = {
            "property_id": property_id,
            "languages_requested": requested_languages,
            "languages_found": languages_found,
            "missing_languages": missing_languages,
            "data": formatted_data
        }
        
        return response
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/amenities", operation_id="fetch_amenities")
async def fetch_amenities(
    languages: str = Query(..., description="Comma-separated list of language codes to fetch (e.g., 'fr,ar,de')")
):
    """
    Fetch translated amenities data by languages.
    
    This endpoint retrieves translated amenities data for one or more languages
    from the "translated_amenities" collection. Each document is stored with
    the key format: "{language_code}".
    
    Database structure:
    {
        "language_code": {
            "amenity_id": {
                "id": amenity_id,
                "name": "translated_name",
                "original_name": "translated_original_name",
                "category": "category",
                "priority": priority
            }
        }
    }
    
    Example for languages="fr,ar":
    {
        "languages_requested": ["fr", "ar"],
        "languages_found": ["fr", "ar"],
        "missing_languages": [],
        "data": {
            "fr": {
                "97": {
                    "id": 97,
                    "name": "Accès au ski",
                    "original_name": "Accès au ski",
                    "category": "Facilities",
                    "priority": 1
                }
            },
            "ar": {
                "97": {
                    "id": 97,
                    "name": "الوصول للتزلج",
                    "original_name": "الوصول للتزلج",
                    "category": "Facilities",
                    "priority": 1
                }
            }
        }
    }
    
    Args:
        languages: Comma-separated list of language codes (e.g., 'fr,ar,de')
    
    Returns:
        JSON response with translated amenities data for all requested languages
    """
    try:
        # Parse languages from comma-separated string
        requested_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not requested_languages:
            raise HTTPException(status_code=400, detail="At least one language must be provided")
        
        # Fetch data for all requested languages
        found_data = {}
        missing_languages = []
        
        for language in requested_languages:
            # Check if document exists
            doc = db.translated_amenities_collection.find_one({"_id": language})
            if doc:
                # Remove _id from response
                doc.pop("_id", None)
                found_data[language] = doc
            else:
                missing_languages.append(language)
        
        # Check if any data was found
        if not found_data:
            raise HTTPException(
                status_code=404, 
                detail=f"Amenities not found for any of the requested languages: {', '.join(requested_languages)}"
            )
        
        response = {
            "languages_requested": requested_languages,
            "languages_found": list(found_data.keys()),
            "missing_languages": missing_languages,
            "data": found_data
        }
        
        return response
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/things-to-do", operation_id="fetch_things_to_do")
async def fetch_things_to_do(
    languages: str = Query(..., description="Comma-separated list of language codes to fetch (e.g., 'fr,ar,de')")
):
    """
    Fetch translated things to do data by languages.
    
    This endpoint retrieves translated things to do data for one or more languages
    from the "translated_things_to_do" collection. Each document is stored with
    the key format: "{language_code}".
    
    Database structure:
    {
        "language_code": {
            "thing_id": {
                "id": thing_id,
                "name": "translated_name",
                "original_name": "translated_original_name",
                "category": "category",
                "priority": priority
            }
        }
    }
    
    Example for languages="fr,ar":
    {
        "languages_requested": ["fr", "ar"],
        "languages_found": ["fr", "ar"],
        "missing_languages": [],
        "data": {
            "fr": {
                "97": {
                    "id": 97,
                    "name": "Accès au ski",
                    "original_name": "Accès au ski",
                    "category": "Facilities",
                    "priority": 1
                }
            },
            "ar": {
                "97": {
                    "id": 97,
                    "name": "الوصول للتزلج",
                    "original_name": "الوصول للتزلج",
                    "category": "Facilities",
                    "priority": 1
                }
            }
        }
    }
    
    Args:
        languages: Comma-separated list of language codes (e.g., 'fr,ar,de')
    
    Returns:
        JSON response with translated things to do data for all requested languages
    """
    try:
        # Parse languages from comma-separated string
        requested_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not requested_languages:
            raise HTTPException(status_code=400, detail="At least one language must be provided")
        
        # Fetch data for all requested languages
        found_data = {}
        missing_languages = []
        
        for language in requested_languages:
            # Check if document exists
            doc = db.translated_things_to_do_collection.find_one({"_id": language})
            if doc:
                # Remove _id from response
                doc.pop("_id", None)
                found_data[language] = doc
            else:
                missing_languages.append(language)
        
        # Check if any data was found
        if not found_data:
            raise HTTPException(
                status_code=404, 
                detail=f"Things to do not found for any of the requested languages: {', '.join(requested_languages)}"
            )
        
        response = {
            "languages_requested": requested_languages,
            "languages_found": list(found_data.keys()),
            "missing_languages": missing_languages,
            "data": found_data
        }
        
        return response
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
