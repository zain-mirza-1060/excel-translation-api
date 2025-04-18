from pymongo import MongoClient
from dotenv import load_dotenv
from typing import List, Dict, Any
from collections import OrderedDict

from environments.environments import get_environment_config

load_dotenv()


class Database:
    def __init__(self):
        config = get_environment_config()
        
        mongo_dbname = config.get("MONGO_DB_NAME", "cuddlynest")
        mongo_collection = config.get("MONGO_COLLECTION", "property_hub")
        mongo_uri = config.get("MONGO_URI")
        
        # Enhanced MongoDB connection with timeout configurations (only for dev environment)
        connection_params = {
            'retryWrites': True,
            'retryReads': True,
            'connect': False
        }
        
        # Add timeout configurations if available (dev environment)
        if config.get("MONGO_SERVER_SELECTION_TIMEOUT"):
            connection_params.update({
                'serverSelectionTimeoutMS': config.get("MONGO_SERVER_SELECTION_TIMEOUT", 30000),
                'connectTimeoutMS': config.get("MONGO_CONNECT_TIMEOUT", 20000),
                'socketTimeoutMS': config.get("MONGO_SOCKET_TIMEOUT", 30000),
                'maxPoolSize': config.get("MONGO_MAX_POOL_SIZE", 50),
                'heartbeatFrequencyMS': 10000,
                'maxIdleTimeMS': 30000,
                'waitQueueTimeoutMS': 5000
            })
        
        self.client = MongoClient(mongo_uri, **connection_params)
        
        # Force connection to test it
        try:
            self.client.admin.command('ping')
            print("MongoDB connection successful")
        except Exception as e:
            print(f"MongoDB connection failed: {e}")
            raise
        
        self.db = self.client[mongo_dbname]
        self.collection = self.db[mongo_collection]
        self.static_translation_collection = self.db["static_content_translation"]
        self.translated_amenities_collection = self.db["translated_amenities"]
        self.translated_things_to_do_collection = self.db["translated_things_to_do"]
    
    def _filter_property_data(self, properties: List[Dict]) -> List[Dict]:
        """Filter property data to return only specified fields based on actual database structure"""
        filtered_properties = []
        
        for prop in properties:
            filtered_prop = OrderedDict()
            
            # Property title and name (MOST IMPORTANT - put first)
            if 'title' in prop:
                filtered_prop['title'] = prop['title']
                filtered_prop['property_name'] = prop['title']  # Use title as property_name
            
            # Property key (important identifier)
            if 'property_key' in prop:
                filtered_prop['property_key'] = prop['property_key']
            elif 'id' in prop:
                filtered_prop['property_key'] = str(prop['id'])  # Use id as property_key if property_key not available
            
            # Basic property info
            if 'property_type' in prop:
                filtered_prop['property_type'] = prop['property_type']
            
            # Property details from property object
            if 'property' in prop:
                property_info = prop['property']
                if 'home_type' in property_info:
                    filtered_prop['home_type'] = property_info['home_type']
                if 'bedrooms' in property_info:
                    filtered_prop['bedrooms'] = property_info['bedrooms']
                if 'bathrooms' in property_info:
                    filtered_prop['bathrooms'] = property_info['bathrooms']
                if 'beds' in property_info:
                    filtered_prop['beds'] = property_info['beds']
                if 'accommodates' in property_info:
                    filtered_prop['accommodates'] = property_info['accommodates']
                if 'brand' in property_info and 'name' in property_info['brand']:
                    filtered_prop['hotel_chain'] = property_info['brand']['name']
            
            # Ratings and reviews
            if 'ratings' in prop:
                ratings = prop['ratings']
                if 'score' in ratings:
                    filtered_prop['review_score'] = ratings['score']
                if 'star_rating' in ratings:
                    filtered_prop['star_rating'] = ratings['star_rating']
                if 'reviews' in ratings:
                    filtered_prop['review_count'] = ratings['reviews']
            
            # Activities from tags - simplified format
            if 'tags' in prop and 'activities' in prop['tags']:
                activities = prop['tags']['activities']
                if 'data' in activities:
                    # Simplify activities to only include name, distance, and main category
                    simplified_activities = []
                    for activity_group in activities['data']:
                        for activity_type, activity_list in activity_group.items():
                            for activity in activity_list:
                                simplified_activities.append({
                                    'activity_name': activity.get('activity_name', ''),
                                    'distance_from_activity': activity.get('distance_from_activity', 0),
                                    'activity_main_category': activity.get('activity_main_category', '')
                                })
                    filtered_prop['activities'] = simplified_activities
                if 'meta' in activities:
                    filtered_prop['available_activities'] = activities['meta']
            
            # Attractions and landmarks from tags
            if 'tags' in prop:
                tags = prop['tags']
                attractions = {}
                if 'food' in tags:
                    attractions['food'] = tags['food']
                if 'shopping' in tags:
                    attractions['shopping'] = tags['shopping']
                if 'parks' in tags:
                    attractions['parks'] = tags['parks']
                if 'landmarks' in tags:
                    attractions['landmarks'] = tags['landmarks']
                if attractions:
                    filtered_prop['attractions'] = attractions
            
            # Booking rules and policies
            if 'booking_rules' in prop:
                booking_rules = prop['booking_rules']
                if 'cancellation_policy' in booking_rules:
                    filtered_prop['cancellation_policy'] = booking_rules['cancellation_policy']
                if 'instant_listing' in booking_rules:
                    filtered_prop['instant_booking'] = booking_rules['instant_listing']
            
            # Distance from location (not center)
            if 'location_data' in prop:
                location_data = prop['location_data']
                if 'distance_from_location' in location_data:
                    distance = location_data['distance_from_location']
                    # Filter for properties less than 5km from location
                    if isinstance(distance, (int, float)) and distance < 5:
                        filtered_prop['distance_from_location'] = distance
                    elif isinstance(distance, str):
                        try:
                            dist_val = float(distance.replace('km', '').strip())
                            if dist_val < 5:
                                filtered_prop['distance_from_location'] = distance
                        except (ValueError, AttributeError):
                            pass
                
                # Include neighborhood if available
                if 'neighbourhood' in location_data and location_data['neighbourhood']:
                    filtered_prop['neighbourhood'] = location_data['neighbourhood']
            
            # Location data for reference
            if 'location_data' in prop:
                filtered_prop['location_data'] = prop['location_data']
            
            # Property description
            if 'description' in prop:
                filtered_prop['description'] = prop['description']
            
            # Pricing information
            if 'pricing' in prop:
                pricing = prop['pricing']
                if 'currency' in pricing:
                    filtered_prop['currency'] = pricing['currency']
                if 'base_price' in pricing:
                    filtered_prop['base_price'] = pricing['base_price']
            
            # Only add property if it has some relevant data
            if len(filtered_prop) > 1:  # More than just location_data
                filtered_properties.append(filtered_prop)
        
        return filtered_properties
    
    def get_by_country(self, country: str, limit: int = 100, skip: int = 0) -> Dict[str, Any]:
        """Get properties by country with pagination and optimized query"""
        try:
            # Create index if it doesn't exist (idempotent operation)
            self.collection.create_index("location_data.country")
            
            # Use projection to only fetch needed fields
            projection = {
                "title": 1,
                "description": 1,
                "property": 1,
                "ratings": 1,
                "tags": 1,
                "location_data": 1,
                "booking_rules": 1,
                "pricing": 1,
                "property_key": 1,
                "id": 1
            }
            
            # Get total count for pagination info
            total_count = self.collection.count_documents({"location_data.country": country})
            
            # Get paginated results
            cursor = self.collection.find(
                {"location_data.country": country},
                projection
            ).skip(skip).limit(limit)
            
            properties = list(cursor)
            filtered_properties = self._filter_property_data(properties)
            
            return {
                "properties": filtered_properties,
                "total_count": total_count,
                "limit": limit,
                "skip": skip,
                "has_more": (skip + limit) < total_count
            }
        except Exception as e:
            print(f"Error in get_by_country: {e}")
            return {
                "properties": [],
                "total_count": 0,
                "limit": limit,
                "skip": skip,
                "has_more": False,
                "error": str(e)
            }
    
    def get_by_city(self, city: str, limit: int = 100, skip: int = 0) -> Dict[str, Any]:
        """Get properties by city with pagination and optimized query"""
        try:
            # Create index if it doesn't exist
            self.collection.create_index("location_data.city")
            
            # Use projection to only fetch needed fields
            projection = {
                "title": 1,
                "description": 1,
                "property": 1,
                "ratings": 1,
                "tags": 1,
                "location_data": 1,
                "booking_rules": 1,
                "pricing": 1,
                "property_key": 1,
                "id": 1
            }
            
            # Get total count for pagination info
            total_count = self.collection.count_documents({"location_data.city": city})
            
            # Get paginated results
            cursor = self.collection.find(
                {"location_data.city": city},
                projection
            ).skip(skip).limit(limit)
            
            properties = list(cursor)
            filtered_properties = self._filter_property_data(properties)
            
            return {
                "properties": filtered_properties,
                "total_count": total_count,
                "limit": limit,
                "skip": skip,
                "has_more": (skip + limit) < total_count
            }
        except Exception as e:
            print(f"Error in get_by_city: {e}")
            return {
                "properties": [],
                "total_count": 0,
                "limit": limit,
                "skip": skip,
                "has_more": False,
                "error": str(e)
            }
    
    def get_by_state(self, state: str, limit: int = 100, skip: int = 0) -> Dict[str, Any]:
        """Get properties by state with pagination and optimized query"""
        try:
            # Create index if it doesn't exist
            self.collection.create_index("location_data.state")
            
            # Use projection to only fetch needed fields
            projection = {
                "title": 1,
                "description": 1,
                "property": 1,
                "ratings": 1,
                "tags": 1,
                "location_data": 1,
                "booking_rules": 1,
                "pricing": 1,
                "property_key": 1,
                "id": 1
            }
            
            # Get total count for pagination info
            total_count = self.collection.count_documents({"location_data.state": state})
            
            # Get paginated results
            cursor = self.collection.find(
                {"location_data.state": state},
                projection
            ).skip(skip).limit(limit)
            
            properties = list(cursor)
            filtered_properties = self._filter_property_data(properties)
            
            return {
                "properties": filtered_properties,
                "total_count": total_count,
                "limit": limit,
                "skip": skip,
                "has_more": (skip + limit) < total_count
            }
        except Exception as e:
            print(f"Error in get_by_state: {e}")
            return {
                "properties": [],
                "total_count": 0,
                "limit": limit,
                "skip": skip,
                "has_more": False,
                "error": str(e)
            }


# Global database instance
db = Database()


def get_mongo_client() -> MongoClient:
    """
    Get the global MongoDB client instance.
    Reusable across all API endpoints.
    """
    return db.client
