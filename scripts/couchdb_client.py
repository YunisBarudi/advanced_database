"""Simple CouchDB client using requests library."""

import requests
from typing import Dict, Any, Optional, List
from urllib.parse import quote


class CouchDBClient:
    """Lightweight CouchDB client for basic operations."""
    
    def __init__(self, host: str = "http://localhost:5984", 
                 username: Optional[str] = None, 
                 password: Optional[str] = None):
        """Initialize CouchDB client and verify connection."""
        self.host = host.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({'Content-Type': 'application/json'})
        
        if username and password:
            self.session.auth = (username, password)
        
        # Test connection
        try:
            response = self.session.get(f"{self.host}/")
            response.raise_for_status()
            self.server_info = response.json()
            print(f"Connected to CouchDB {self.server_info.get('version')}")
        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Cannot connect to CouchDB at {host}: {e}")
    
    def get_document(self, db_name: str, doc_id: str) -> Dict[str, Any]:
        """Get a document by ID."""
        encoded_id = quote(doc_id, safe='')
        url = f"{self.host}/{db_name}/{encoded_id}"
        
        response = self.session.get(url)
        if response.status_code == 404:
            raise KeyError(f"Document '{doc_id}' not found in '{db_name}'")
        response.raise_for_status()
        return response.json()
    
    def query_by_country(self, db_name: str, country_code: str) -> Dict[str, Any]:
        """Query unemployment data by country using MapReduce view."""
        view_url = f"{self.host}/{db_name}/_design/unemployment/_view/by_country"
        params = {"key": f'"{country_code}"', "reduce": "false"}
        
        response = self.session.get(view_url, params=params)
        response.raise_for_status()
        return response.json()
    
    def get_by_country_code(self, db_name: str, country_code: str) -> Optional[Dict[str, Any]]:
        """Find a document by country code using Mango query."""
        url = f"{self.host}/{db_name}/_find"
        query = {
            "selector": {
                "Country Code": country_code
            },
            "limit": 1
        }
        
        response = self.session.post(url, json=query)
        response.raise_for_status()
        results = response.json()
        
        if results.get('docs'):
            return results['docs'][0]
        return None
    
    def get_database_info(self, db_name: str) -> Dict[str, Any]:
        """Get database metadata"""
        url = f"{self.host}/{db_name}"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()
    
    def get_all_documents(self, db_name: str, limit: int = 100) -> Dict[str, Any]:
        """Get all documents from database."""
        url = f"{self.host}/{db_name}/_all_docs"
        params = {"include_docs": True, "limit": limit}
        
        response = self.session.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    def save_document(self, db_name: str, document: Dict[str, Any]) -> Dict[str, str]:
        """Save or update a document."""
        url = f"{self.host}/{db_name}"
        response = self.session.post(url, json=document)
        response.raise_for_status()
        return response.json()
    
    def delete_document(self, db_name: str, doc_id: str, revision: str) -> Dict[str, str]:
        """Delete a document (requires revision ID)."""
        encoded_id = quote(doc_id, safe='')
        url = f"{self.host}/{db_name}/{encoded_id}"
        params = {"rev": revision}
        
        response = self.session.delete(url, params=params)
        response.raise_for_status()
        return response.json()
    
    def create_index(self, db_name: str, fields: List[str]) -> Dict[str, Any]:
        """Create a Mango query index."""
        url = f"{self.host}/{db_name}/_index"
        payload = {
            "index": {"fields": fields},
            "name": f"index_{'_'.join(fields)}"
        }
        
        response = self.session.post(url, json=payload)
        response.raise_for_status()
        return response.json()
    
    def mango_query(self, db_name: str, selector: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a Mango query."""
        url = f"{self.host}/{db_name}/_find"
        payload = {"selector": selector}
        
        response = self.session.post(url, json=payload)
        response.raise_for_status()
        return response.json()
    
    def close(self):
        """Close the session."""
        self.session.close()


# Demo usage
if __name__ == "__main__":
    print("CouchDB TEST")
    try:
        client = CouchDBClient(
            host="http://localhost:5984",
            username="admin",
            password="mtu12345"
        )
    except ConnectionError as e:
        print(f"Error: {e}")
        exit(1)
    
    # Get a document by country code
    print("\n1. Getting document for Ireland by country code - 'IRL'")
    try:
        doc = client.get_by_country_code("countries_db", "IRL")
        if doc:
            print(f"   Country: {doc.get('Country Name')}")
            print(f"   Code: {doc.get('Country Code')}")
            print(f"   Unemployment 2021: {doc.get('2021', 'N/A')}%")
        else:
            print("   Country not found")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Query using view (all views are in data folder)
    print("\n2. Querying by country view")
    try:
        results = client.query_by_country("countries_db", "IRL")
        print(f"   Found {len(results.get('rows', []))} results")
        if results.get('rows'):
            for row in results['rows'][:3]:
                key = row.get('key')
                value = row.get('value')
                if isinstance(value, dict):
                    print(f"   - {value.get('name')}: {value.get('latest_year', 'N/A')}% (2021)")
                else:
                    print(f"   - Country Code: {key}, Value: {value}")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Database info
    print("\n3. Getting database info")
    try:
        db_info = client.get_database_info("countries_db")
        print(f"   Database: {db_info.get('db_name')}")
        print(f"   Documents: {db_info.get('doc_count')}")
        size = db_info.get('data_size') or db_info.get('sizes', {}).get('active', 0)
        print(f"   Size: {size:,} bytes")
    except Exception as e:
        print(f"   Error: {e}")
    
    # List all documents
    print("\n4. Listing first 10 documents")
    try:
        results = client.get_all_documents("countries_db", limit=10)
        for row in results.get('rows', []):
            doc = row.get('doc', {})
            print(f"   - {doc.get('Country Name', 'Unknown')} ({doc.get('_id')})")
    except Exception as e:
        print(f"   Error: {e}")
    
    # Create and delete a test document
    print("\n5. Creating and deleting test document")
    try:
        test_doc = {
            "type": "test",
            "country": "Test",
            "year": 2025,
            "rate": 3.5
        }
        
        result = client.save_document("countries_db", test_doc)
        print(f"   Created: {result.get('id')} (rev: {result.get('rev')[:8]}...)")
        client.delete_document("countries_db", result['id'], result['rev'])
        print(f"   Deleted successfully")
    except Exception as e:
        print(f"   Error: {e}")
    print("TEST completed!")
    client.close()

