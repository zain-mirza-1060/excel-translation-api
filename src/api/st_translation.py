from fastapi import APIRouter, File, UploadFile, HTTPException, Form
import pandas as pd
import json
import logging
import io
from src.utils.database import db
from src.utils.helpers import process_language_translations, is_cancellation_requested

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/static-translation", tags=["Static Translation"])

@router.post("/upload-excel/", operation_id="static_translation")
async def upload_excel(
    file: UploadFile = File(...),
    languages: str = Form(..., description="Comma-separated list of target languages (e.g., 'fr,de,es,it')"),
    replace_indicator: bool = Form(False, description="If true, replace existing document with same identifier")
):
    """
    Upload Excel file containing static content for translation.
    
    This endpoint processes an Excel file (potentially with multiple sheets) and creates 
    separate database documents for each target language. Each document is stored with 
    the key format: "{filename_sheet_index}_{language_code}".
    
    Expected Excel format (per sheet):
    - Namespace: Category/namespace for the content (e.g., 'web.header', 'auth.login')
    - Key: Unique identifier within namespace (e.g., 'home', 'submit')
    - English Text (EN): The English text to be translated
    - Notes (Optional): Additional context for translators
    
    Identifier logic:
    - First priority: Use sheet name as identifier (cleaned for valid naming)
    - Fallback: Use filename with sheet index if sheet name is empty
    
    Database structure (separate document per language):
    {
        "sheet_name_language": {
            "namespace": {
                "key": "translated_text"
            }
        }
    }
    
    Example for sheet name="Homepage" and language="fr":
    {
        "Homepage_fr": {
            "web.header": {
                "home": "Page d'accueil",
                "preferences": "préférences"
            },
            "srp.header": {
                "Omni_search": "Où allez-vous ?"
            }
        }
    }
    
    Args:
        file: Excel file with static content (can have multiple sheets)
        languages: Comma-separated list of target language codes (e.g., 'fr,de,es,it')
        replace_indicator: If true, replace existing documents with same identifier
    
    Returns:
        JSON response with upload status, created documents, and any translation errors
    """
    try:
        target_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not target_languages:
            raise HTTPException(status_code=400, detail="At least one target language must be provided")
        
        file_content = await file.read()
        excel_file = pd.ExcelFile(io.BytesIO(file_content))
        sheet_names = excel_file.sheet_names
        
        if not sheet_names:
            raise HTTPException(status_code=400, detail="Excel file contains no sheets")
        
        logger.info(f"Found sheets: {sheet_names}")
        
        filename_base = file.filename.rsplit('.', 1)[0] if file.filename else "upload"
        sheet_identifiers = []
        
        for i, sheet_name in enumerate(sheet_names):
            if sheet_name and sheet_name.strip():
                # Use sheet name as identifier (cleaned)
                clean_name = sheet_name.strip().replace(' ', '_').replace('-', '_').replace('.', '_')
                sheet_identifiers.append(clean_name)
            else:
                # Fall back to filename with index
                sheet_identifiers.append(f"{filename_base}_{i+1}")
        
        logger.info(f"Generated identifiers: {sheet_identifiers}")
        
        existing_docs = []
        for sheet_id in sheet_identifiers:
            for lang in target_languages:
                doc_id = f"{sheet_id}_{lang}"
                existing_doc = db.static_translation_collection.find_one({"_id": doc_id})
                if existing_doc:
                    existing_docs.append(doc_id)
        
        if existing_docs and not replace_indicator:
            raise HTTPException(
                status_code=409, 
                detail=f"Documents already exist for identifiers: {', '.join(set([doc.split('_')[0] for doc in existing_docs]))} and languages: {', '.join(set([doc.split('_')[-1] for doc in existing_docs]))}. Please use different identifiers or set replace_indicator=true to replace the existing ones."
            )
        
        all_translation_errors = []
        all_created_docs = []
        all_namespaces = set()
        total_keys = 0
        
        for sheet_idx, sheet_name in enumerate(sheet_names):
            sheet_id = sheet_identifiers[sheet_idx]
            
            df = pd.read_excel(io.BytesIO(file_content), sheet_name=sheet_name)
            
            if df.empty:
                continue
            
            required_columns = ["Namespace", "Key", "English Text (EN)"]
            if not all(col in df.columns for col in required_columns):
                continue
            
            translation_errors = []
            created_docs = []
            
            namespace_data = {}
            for _, row in df.iterrows():
                namespace = row["Namespace"]
                key = row["Key"]
                english_text = row["English Text (EN)"]
                
                if pd.isna(namespace) or pd.isna(key) or pd.isna(english_text):
                    continue
                
                namespace = str(namespace).strip()
                key = str(key).strip()
                english_text = str(english_text).strip()
                
                if not namespace or not key or not english_text:
                    continue
                
                try:
                    float(english_text)
                    continue
                except ValueError:
                    pass
                
                if namespace not in namespace_data:
                    namespace_data[namespace] = {}
                namespace_data[namespace][key] = english_text
            
            if not namespace_data:
                continue

            languages_to_translate = [lang for lang in target_languages if lang != "en"]
            has_english = "en" in target_languages

            batch_results = {}

            if has_english:
                batch_results["en"] = {}
                for namespace, keys in namespace_data.items():
                    for key, english_text in keys.items():
                        key_name = f"{namespace}.{key}"
                        batch_results["en"][key_name] = {
                            "translation": english_text
                        }

            if languages_to_translate:
                text_batches = {}
                for target_lang in languages_to_translate:
                    text_batches[target_lang] = []
                    for namespace, keys in namespace_data.items():
                        for key, english_text in keys.items():
                            text_batches[target_lang].append((english_text, namespace, key))

                try:
                    translation_batch_results = process_language_translations(text_batches, languages_to_translate)
                    if not translation_batch_results:
                        logger.error(f"No translation results for sheet '{sheet_name}'")
                        continue
                    batch_results.update(translation_batch_results)
                except Exception as e:
                    logger.error(f"Failed to process sheet '{sheet_name}': {str(e)}")
                    for target_lang in languages_to_translate:
                        translation_errors.append({
                            "sheet": sheet_name,
                            "namespace": "all",
                            "key": "all",
                            "language": target_lang,
                            "error": f"Sheet processing failed: {str(e)}"
                        })
                    if not has_english:
                        continue

            for target_lang in target_languages:
                doc_id = f"{sheet_id}_{target_lang}"
                lang_namespace_data = {}
                
                lang_results = batch_results.get(target_lang, {})
                
                for key_name, translation_result in lang_results.items():
                    try:
                        namespace, key = key_name.split('.', 1)
                        
                        if namespace not in lang_namespace_data:
                            lang_namespace_data[namespace] = {}
                        
                        if "Error" in translation_result.get("translation", ""):
                            translation_errors.append({
                                "sheet": sheet_name,
                                "namespace": namespace,
                                "key": key,
                                "language": target_lang,
                                "error": translation_result["translation"]
                            })
                            original_text = namespace_data[namespace][key]
                            lang_namespace_data[namespace][key] = f"{original_text} [{target_lang}]"
                        else:
                            lang_namespace_data[namespace][key] = translation_result["translation"]
                            
                    except Exception as e:
                        translation_errors.append({
                            "sheet": sheet_name,
                            "namespace": "unknown",
                            "key": key_name,
                            "language": target_lang,
                            "error": f"Key parsing error: {str(e)}"
                        })
                        lang_namespace_data.setdefault("unknown", {})[key_name] = f"[{target_lang}]"
                
                doc = {
                    "_id": doc_id,
                    **lang_namespace_data
                }
                
                if replace_indicator:
                    result = db.static_translation_collection.replace_one({"_id": doc_id}, doc, upsert=True)
                    logger.info(f"Replaced document {doc_id}: {result.modified_count} modified")
                else:
                    existing_doc = db.static_translation_collection.find_one({"_id": doc_id})
                    if existing_doc:
                        continue
                    result = db.static_translation_collection.insert_one(doc)
                    logger.info(f"Inserted document {doc_id}: {result.inserted_id}")
                
                created_docs.append(doc_id)
            
            all_translation_errors.extend(translation_errors)
            all_created_docs.extend(created_docs)
            all_namespaces.update(namespace_data.keys())
            total_keys += sum(len(keys) for keys in namespace_data.values())
        
        operation_type = "replaced" if (replace_indicator and existing_docs) else "created"
        
        response = {
            "message": f"Upload successful - {len(all_created_docs)} document(s) {operation_type} from {len(sheet_names)} sheet(s)", 
            "sheets_processed": sheet_names,
            "sheet_identifiers": sheet_identifiers,
            "created_documents": all_created_docs,
            "namespaces": list(all_namespaces),
            "total_keys": total_keys,
            "languages_translated": target_languages,
            "operation": operation_type
        }
        
        if all_translation_errors:
            response["translation_errors"] = all_translation_errors
            response["message"] = f"Upload completed with {len(all_translation_errors)} translation errors"

        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload-amenities/", operation_id="upload_amenities")
async def upload_amenities(
    file: UploadFile = File(...),
    languages: str = Form(..., description="Comma-separated list of target languages (e.g., 'fr,de,es,it')"),
    replace: bool = Form(False, description="If true, replace existing data for the provided languages")
):
    """
    Upload JSON file containing amenities for translation.
    
    This endpoint processes a JSON file containing amenities and creates separate
    database documents for each target language in the "translated_amenities" collection.
    Each document is stored with the key format: "{language_code}".
    
    Expected JSON format:
    {
        "97": {
            "id": 97,
            "name": "Ski access",
            "original_name": "Ski access",
            "category": "Facilities",
            "priority": 1
        },
        "431": {
            "id": 431,
            "name": "Pets allowed",
            "original_name": "Pets allowed",
            "category": "Facilities",
            "priority": 2
        }
    }
    
    Database structure (separate document per language):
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
    
    Args:
        file: JSON file with amenities data
        languages: Comma-separated list of target language codes (e.g., 'fr,de,es,it')
        replace: If true, replace existing data for the provided languages
    
    Returns:
        JSON response with upload status, created documents, and any translation errors
    """
    try:
        # Parse languages from comma-separated string
        target_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not target_languages:
            raise HTTPException(status_code=400, detail="At least one target language must be provided")
        
        # Read and parse JSON file
        try:
            content = await file.read()
            amenities_data = json.loads(content.decode('utf-8'))
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid JSON format: {str(e)}")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error reading file: {str(e)}")
        
        # Validate JSON structure
        if not isinstance(amenities_data, dict):
            raise HTTPException(status_code=400, detail="JSON must contain an object with amenity IDs as keys")
        
        # Check if any language documents already exist
        existing_docs = []
        for lang in target_languages:
            existing_doc = db.translated_amenities_collection.find_one({"_id": lang})
            if existing_doc:
                existing_docs.append(lang)
        
        if existing_docs and not replace:
            raise HTTPException(
                status_code=409, 
                detail=f"Amenities already exist for languages: {', '.join(existing_docs)}. Please use a different language or set replace=true to replace the existing data."
            )
        
        translation_errors = []
        created_docs = []

        languages_to_translate = [lang for lang in target_languages if lang != "en"]
        has_english = "en" in target_languages

        batch_results = {}

        if has_english:
            batch_results["en"] = {}
            for amenity_id, amenity_data in amenities_data.items():
                name_key = f"name.{amenity_id}"
                original_name_key = f"original_name.{amenity_id}"
                batch_results["en"][name_key] = {
                    "translation": amenity_data["name"]
                }
                batch_results["en"][original_name_key] = {
                    "translation": amenity_data["original_name"]
                }

        if languages_to_translate:
            text_batches = {}
            for target_lang in languages_to_translate:
                text_batches[target_lang] = []
                for amenity_id, amenity_data in amenities_data.items():
                    text_batches[target_lang].append((amenity_data["name"], "name", amenity_id))
                    text_batches[target_lang].append((amenity_data["original_name"], "original_name", amenity_id))

            total_texts = sum(len(batch) for batch in text_batches.values())
            logger.info(f"Starting smart batch translation for amenities in {len(languages_to_translate)} languages with {total_texts} total texts")

            translation_batch_results = process_language_translations(text_batches, languages_to_translate)
            batch_results.update(translation_batch_results)

        for target_lang in target_languages:
            lang_amenities_data = {}
            
            lang_results = batch_results.get(target_lang, {})
            
            for amenity_id, amenity_data in amenities_data.items():
                try:
                    name_key = f"name.{amenity_id}"
                    original_name_key = f"original_name.{amenity_id}"
                    
                    name_result = lang_results.get(name_key, {})
                    original_name_result = lang_results.get(original_name_key, {})
                    
                    name_error = "Error" in name_result.get("translation", "")
                    original_name_error = "Error" in original_name_result.get("translation", "")
                    
                    if name_error or original_name_error:
                        errors = []
                        if name_error:
                            errors.append(f"name: {name_result.get('translation', 'Unknown error')}")
                        if original_name_error:
                            errors.append(f"original_name: {original_name_result.get('translation', 'Unknown error')}")
                        
                        translation_errors.append({
                            "amenity_id": amenity_id,
                            "language": target_lang,
                            "error": "; ".join(errors)
                        })
                        
                        translated_name = f"{amenity_data['name']} [{target_lang}]"
                        translated_original_name = f"{amenity_data['original_name']} [{target_lang}]"
                    else:
                        translated_name = name_result.get("translation", f"{amenity_data['name']} [{target_lang}]")
                        translated_original_name = original_name_result.get("translation", f"{amenity_data['original_name']} [{target_lang}]")
                    
                    lang_amenities_data[amenity_id] = {
                        "id": amenity_data["id"],
                        "name": translated_name,
                        "original_name": translated_original_name,
                        "category": amenity_data["category"],
                        "priority": amenity_data["priority"]
                    }
                    
                except Exception as e:
                    translation_errors.append({
                        "amenity_id": amenity_id,
                        "language": target_lang,
                        "error": str(e)
                    })
                    lang_amenities_data[amenity_id] = {
                        "id": amenity_data["id"],
                        "name": f"{amenity_data['name']} [{target_lang}]",
                        "original_name": f"{amenity_data['original_name']} [{target_lang}]",
                        "category": amenity_data["category"],
                        "priority": amenity_data["priority"]
                    }

            doc = {
                "_id": target_lang,
                **lang_amenities_data
            }
            
            if replace and target_lang in existing_docs:
                db.translated_amenities_collection.replace_one({"_id": target_lang}, doc)
            else:
                db.translated_amenities_collection.insert_one(doc)
            
            created_docs.append(target_lang)

        operation_type = "replaced" if (replace and existing_docs) else "created"
        
        response = {
            "message": f"Amenities upload successful - {len(created_docs)} language(s) {operation_type}", 
            "languages_processed": created_docs,
            "total_amenities": len(amenities_data),
            "languages_translated": target_languages,
            "operation": operation_type
        }
        
        if translation_errors:
            response["translation_errors"] = translation_errors
            response["message"] = f"Amenities upload completed with {len(translation_errors)} translation errors"

        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload-things-to-do/", operation_id="upload_things_to_do")
async def upload_things_to_do(
    file: UploadFile = File(...),
    languages: str = Form(..., description="Comma-separated list of target languages (e.g., 'fr,de,es,it')"),
    replace: bool = Form(False, description="If true, replace existing data for the provided languages")
):
    """
    Upload JSON file containing things to do for translation.
    
    This endpoint processes a JSON file containing things to do and creates separate
    database documents for each target language in the "translated_things_to_do" collection.
    Each document is stored with the key format: "{language_code}".
    
    Expected JSON format:
    {
        "97": {
            "id": 97,
            "name": "Ski access",
            "original_name": "Ski access",
            "category": "Facilities",
            "priority": 1
        },
        "431": {
            "id": 431,
            "name": "Pets allowed",
            "original_name": "Pets allowed",
            "category": "Facilities",
            "priority": 2
        }
    }
    
    Database structure (separate document per language):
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
    
    Args:
        file: JSON file with things to do data
        languages: Comma-separated list of target language codes (e.g., 'fr,de,es,it')
        replace: If true, replace existing data for the provided languages
    
    Returns:
        JSON response with upload status, created documents, and any translation errors
    """
    try:
        target_languages = [lang.strip() for lang in languages.split(',') if lang.strip()]
        
        if not target_languages:
            raise HTTPException(status_code=400, detail="At least one target language must be provided")
        
        try:
            content = await file.read()
            things_to_do_data = json.loads(content.decode('utf-8'))
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid JSON format: {str(e)}")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Error reading file: {str(e)}")
        
        if not isinstance(things_to_do_data, dict):
            raise HTTPException(status_code=400, detail="JSON must contain an object with thing IDs as keys")
        existing_docs = []
        for lang in target_languages:
            existing_doc = db.translated_things_to_do_collection.find_one({"_id": lang})
            if existing_doc:
                existing_docs.append(lang)
        
        if existing_docs and not replace:
            raise HTTPException(
                status_code=409, 
                detail=f"Things to do already exist for languages: {', '.join(existing_docs)}. Please use a different language or set replace=true to replace the existing data."
            )
        
        translation_errors = []
        created_docs = []
        
        languages_to_translate = [lang for lang in target_languages if lang != "en"]
        has_english = "en" in target_languages

        batch_results = {}

        if has_english:
            batch_results["en"] = {}
            for thing_id, thing_data in things_to_do_data.items():
                name_key = f"name.{thing_id}"
                original_name_key = f"original_name.{thing_id}"
                batch_results["en"][name_key] = {
                    "translation": thing_data["name"]
                }
                batch_results["en"][original_name_key] = {
                    "translation": thing_data["original_name"]
                }

        if languages_to_translate:
            text_batches = {}
            for target_lang in languages_to_translate:
                text_batches[target_lang] = []
                for thing_id, thing_data in things_to_do_data.items():
                    text_batches[target_lang].append((thing_data["name"], "name", thing_id))
                    text_batches[target_lang].append((thing_data["original_name"], "original_name", thing_id))

            total_texts = sum(len(batch) for batch in text_batches.values())
            logger.info(f"Starting smart batch translation for things-to-do in {len(languages_to_translate)} languages with {total_texts} total texts")

            translation_batch_results = process_language_translations(text_batches, languages_to_translate)
            batch_results.update(translation_batch_results)

        for target_lang in target_languages:
            lang_things_to_do_data = {}
            
            lang_results = batch_results.get(target_lang, {})
            
            for thing_id, thing_data in things_to_do_data.items():
                try:
                    name_key = f"name.{thing_id}"
                    original_name_key = f"original_name.{thing_id}"
                    
                    name_result = lang_results.get(name_key, {})
                    original_name_result = lang_results.get(original_name_key, {})
                    
                    name_error = "Error" in name_result.get("translation", "")
                    original_name_error = "Error" in original_name_result.get("translation", "")
                    
                    if name_error or original_name_error:
                        errors = []
                        if name_error:
                            errors.append(f"name: {name_result.get('translation', 'Unknown error')}")
                        if original_name_error:
                            errors.append(f"original_name: {original_name_result.get('translation', 'Unknown error')}")
                        
                        translation_errors.append({
                            "thing_id": thing_id,
                            "language": target_lang,
                            "error": "; ".join(errors)
                        })
                        
                        translated_name = f"{thing_data['name']} [{target_lang}]"
                        translated_original_name = f"{thing_data['original_name']} [{target_lang}]"
                    else:
                        translated_name = name_result.get("translation", f"{thing_data['name']} [{target_lang}]")
                        translated_original_name = original_name_result.get("translation", f"{thing_data['original_name']} [{target_lang}]")
                    
                    lang_things_to_do_data[thing_id] = {
                        "id": thing_data["id"],
                        "name": translated_name,
                        "original_name": translated_original_name,
                        "category": thing_data["category"],
                        "priority": thing_data["priority"]
                    }
                    
                except Exception as e:
                    translation_errors.append({
                        "thing_id": thing_id,
                        "language": target_lang,
                        "error": str(e)
                    })
                    lang_things_to_do_data[thing_id] = {
                        "id": thing_data["id"],
                        "name": f"{thing_data['name']} [{target_lang}]",
                        "original_name": f"{thing_data['original_name']} [{target_lang}]",
                        "category": thing_data["category"],
                        "priority": thing_data["priority"]
                    }

            doc = {
                "_id": target_lang,
                **lang_things_to_do_data
            }
            
            if replace and target_lang in existing_docs:
                db.translated_things_to_do_collection.replace_one({"_id": target_lang}, doc)
            else:
                db.translated_things_to_do_collection.insert_one(doc)
            
            created_docs.append(target_lang)

        operation_type = "replaced" if (replace and existing_docs) else "created"
        
        response = {
            "message": f"Things to do upload successful - {len(created_docs)} language(s) {operation_type}", 
            "languages_processed": created_docs,
            "total_things_to_do": len(things_to_do_data),
            "languages_translated": target_languages,
            "operation": operation_type
        }
        
        if translation_errors:
            response["translation_errors"] = translation_errors
            response["message"] = f"Things to do upload completed with {len(translation_errors)} translation errors"

        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))