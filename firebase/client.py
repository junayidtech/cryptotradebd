import requests
import json
import time
from typing import Dict, Any, Optional, List
from config import Config

class FirebaseClient:
    """Firebase REST API client"""
    
    def __init__(self):
        self.project_id = Config.FIREBASE_PROJECT_ID
        self.api_key = Config.FIREBASE_API_KEY
        self.database_url = Config.FIREBASE_DATABASE_URL
        
        self.auth_base_url = f"https://identitytoolkit.googleapis.com/v1/accounts"
        self.firestore_base_url = f"https://firestore.googleapis.com/v1/projects/{self.project_id}/databases/(default)/documents"
        
    def _make_request(self, method: str, url: str, data: dict = None, headers: dict = None) -> dict:
        """Make HTTP request to Firebase"""
        default_headers = {'Content-Type': 'application/json'}
        if headers:
            default_headers.update(headers)
        
        try:
            response = requests.request(
                method=method,
                url=url,
                json=data,
                headers=default_headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Firebase request failed: {str(e)}")
    
    def create_document(self, collection: str, document_id: str, data: dict) -> dict:
        """Create a document in Firestore"""
        url = f"{self.firestore_base_url}/{collection}/{document_id}"
        
        # Convert data to Firestore format
        firestore_data = self._to_firestore_format(data)
        
        return self._make_request('PATCH', url, {'fields': firestore_data})
    
    def get_document(self, collection: str, document_id: str) -> Optional[dict]:
        """Get a document from Firestore"""
        url = f"{self.firestore_base_url}/{collection}/{document_id}"
        
        try:
            response = self._make_request('GET', url)
            if 'fields' in response:
                return self._from_firestore_format(response['fields'])
            return None
        except Exception:
            return None
    
    def update_document(self, collection: str, document_id: str, data: dict) -> dict:
        """Update a document in Firestore"""
        url = f"{self.firestore_base_url}/{collection}/{document_id}"
        
        # Convert data to Firestore format
        firestore_data = self._to_firestore_format(data)
        
        return self._make_request('PATCH', url, {'fields': firestore_data})
    
    def delete_document(self, collection: str, document_id: str) -> bool:
        """Delete a document from Firestore"""
        url = f"{self.firestore_base_url}/{collection}/{document_id}"
        
        try:
            self._make_request('DELETE', url)
            return True
        except Exception:
            return False
    
    def query_collection(self, collection: str, filters: dict = None, limit: int = None) -> List[dict]:
        """Query a collection in Firestore"""
        url = f"{self.firestore_base_url}/{collection}"
        
        # Build query parameters
        params = {}
        if limit:
            params['pageSize'] = limit
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            documents = []
            if 'documents' in data:
                for doc in data['documents']:
                    if 'fields' in doc:
                        doc_data = self._from_firestore_format(doc['fields'])
                        doc_data['_id'] = doc['name'].split('/')[-1]
                        documents.append(doc_data)
            
            return documents
        except Exception:
            return []
    
    def _to_firestore_format(self, data: dict) -> dict:
        """Convert Python dict to Firestore format"""
        firestore_data = {}
        
        for key, value in data.items():
            if isinstance(value, str):
                firestore_data[key] = {'stringValue': value}
            elif isinstance(value, int):
                firestore_data[key] = {'integerValue': str(value)}
            elif isinstance(value, float):
                firestore_data[key] = {'doubleValue': value}
            elif isinstance(value, bool):
                firestore_data[key] = {'booleanValue': value}
            elif value is None:
                firestore_data[key] = {'nullValue': None}
            elif isinstance(value, dict):
                firestore_data[key] = {'mapValue': {'fields': self._to_firestore_format(value)}}
            elif isinstance(value, list):
                firestore_data[key] = {'arrayValue': {'values': [self._to_firestore_format({'item': item})['item'] for item in value]}}
            else:
                firestore_data[key] = {'stringValue': str(value)}
        
        return firestore_data
    
    def _from_firestore_format(self, data: dict) -> dict:
        """Convert Firestore format to Python dict"""
        result = {}
        
        for key, value in data.items():
            if 'stringValue' in value:
                result[key] = value['stringValue']
            elif 'integerValue' in value:
                result[key] = int(value['integerValue'])
            elif 'doubleValue' in value:
                result[key] = value['doubleValue']
            elif 'booleanValue' in value:
                result[key] = value['booleanValue']
            elif 'nullValue' in value:
                result[key] = None
            elif 'timestampValue' in value:
                result[key] = value['timestampValue']
            elif 'mapValue' in value and 'fields' in value['mapValue']:
                result[key] = self._from_firestore_format(value['mapValue']['fields'])
            elif 'arrayValue' in value and 'values' in value['arrayValue']:
                result[key] = [self._from_firestore_format({'item': item})['item'] for item in value['arrayValue']['values']]
            else:
                result[key] = str(value)
        
        return result