"""CouchDB client with Redis caching for better performance."""

import redis
import json
import hashlib
import time
from typing import Dict, Any, Optional
from couchdb_client import CouchDBClient


class CachedCouchDBClient(CouchDBClient):
    """CouchDB client with Redis caching layer."""
    
    def __init__(self, 
                 couchdb_host: str = "http://localhost:5984",
                 redis_host: str = "localhost",
                 redis_port: int = 6379,
                 cache_ttl: int = 3600,
                 username: Optional[str] = None,
                 password: Optional[str] = None):
        """Initialize with CouchDB and Redis connections."""
        super().__init__(couchdb_host, username, password)
        
        # Setup Redis
        self.redis_client = None
        self.redis_available = False
        try:
            self.redis_client = redis.Redis(
                host=redis_host, 
                port=redis_port, 
                db=0,
                decode_responses=True,
                socket_connect_timeout=2
            )
            self.redis_client.ping()
            self.redis_available = True
            print(f"Redis connected: {redis_host}:{redis_port}")
        except Exception as e:
            print(f"Redis unavailable: {e}")
            print("Continuing without cache")
        
        self.cache_ttl = cache_ttl
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_errors = 0
    
    def _generate_cache_key(self, db_name: str, doc_id: str) -> str:
        """Generate cache key from database and document ID."""
        key_str = f"couchdb:{db_name}:{doc_id}"
        hash_value = hashlib.md5(key_str.encode()).hexdigest()
        return f"couchdb:{hash_value}"
    
    def get_document(self, db_name: str, doc_id: str, use_cache: bool = True) -> Dict[str, Any]:
        """Get document with caching."""
        if not use_cache or not self.redis_available:
            return super().get_document(db_name, doc_id)
        
        cache_key = self._generate_cache_key(db_name, doc_id)
        
        try:
            cached = self.redis_client.get(cache_key)
            if cached:
                self.cache_hits += 1
                return json.loads(cached)
        except Exception as e:
            self.cache_errors += 1
        
        # Cache missed
        self.cache_misses += 1
        document = super().get_document(db_name, doc_id)
        
        # Store in cache
        try:
            self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(document))
        except Exception as e:
            self.cache_errors += 1
        
        return document
    
    def invalidate_cache(self, db_name: str, doc_id: str) -> bool:
        """Remove document from cache."""
        if not self.redis_available:
            return False
        
        cache_key = self._generate_cache_key(db_name, doc_id)
        try:
            return bool(self.redis_client.delete(cache_key))
        except Exception:
            return False
    
    def get_by_country_code(self, db_name: str, country_code: str, use_cache: bool = True) -> Optional[Dict[str, Any]]:
        """Find document by country code with caching support."""
        if not use_cache or not self.redis_available:
            # Still track as "miss" even when cache is disabled for demo purposes
            if use_cache:
                self.cache_misses += 1
                print(f"   [Cache DISABLED - counting as MISS]")
            return super().get_by_country_code(db_name, country_code)
        
        # Generate a cache key for country code lookups
        cache_key = self._generate_cache_key(db_name, f"country:{country_code}")
        
        # Try cache first
        try:
            cached = self.redis_client.get(cache_key)
            if cached:
                self.cache_hits += 1
                print(f"   [Cache HIT]")
                return json.loads(cached)
        except Exception:
            self.cache_errors += 1
        
        # Cache miss
        self.cache_misses += 1
        print(f"   [Cache MISS]")
        document = super().get_by_country_code(db_name, country_code)
        
        # Store in cache if found
        if document:
            try:
                self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(document))
            except Exception:
                self.cache_errors += 1
        
        return document
    
    def clear_all_cache(self, pattern: str = "couchdb:*") -> int:
        """Clear all cached documents."""
        if not self.redis_available:
            return 0
        
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except Exception:
            return 0
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache performance stats."""
        total = self.cache_hits + self.cache_misses
        hit_rate = (self.cache_hits / total * 100) if total > 0 else 0
        
        return {
            "hits": self.cache_hits,
            "misses": self.cache_misses,
            "total": total,
            "hit_rate": f"{hit_rate:.1f}%",
            "errors": self.cache_errors,
            "status": "active" if self.redis_available else "disabled"
        }
    
    def reset_stats(self):
        """Reset statistics counters."""
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_errors = 0
    
    def close(self):
        """Close connections."""
        if self.redis_client:
            self.redis_client.close()
        super().close()


# Demo: Cache performance testing
if __name__ == "__main__":
    print("CouchDB with Redis Cache TEST")
    
    # Connect
    try:
        client = CachedCouchDBClient(
            couchdb_host="http://localhost:5984",
            redis_host="localhost",
            redis_port=6379,
            cache_ttl=3600,
            username="admin",
            password="mtu12345"
        )
    except ConnectionError as e:
        print(f"Error: {e}")
        exit(1)
    
    # Clear cache and reset
    print("\nClearing cache...")
    client.clear_all_cache()
    client.reset_stats()
    
    db_name = "countries_db"

    # Cache miss (first request)
    print("\n1. First request (cache miss)...")
    start = time.time()
    doc = client.get_by_country_code(db_name, "IRL")
    latency1 = (time.time() - start) * 1000
    if doc:
        print(f"   Country: {doc.get('Country Name')}")
        print(f"   Response time: {latency1:.2f}ms")
    
    # Cache hit (second request)
    print("\n2. Second request (cache hit)...")
    start = time.time()
    doc = client.get_by_country_code(db_name, "IRL")
    latency2 = (time.time() - start) * 1000
    print(f"   Response time: {latency2:.2f}ms")
    
    # Another cache hit
    print("\n3. Third request (cache hit)...")
    start = time.time()
    doc = client.get_by_country_code(db_name, "IRL")
    latency3 = (time.time() - start) * 1000
    print(f"   Response time: {latency3:.2f}ms")
    
    # Invalidate cache
    print("\n4. Invalidating cache...")
    client.invalidate_cache(db_name, f"country:IRL")
    
    print("\n5. After invalidation (cache miss)...")
    start = time.time()
    doc = client.get_by_country_code(db_name, "IRL")
    latency4 = (time.time() - start) * 1000
    print(f"   Response time: {latency4:.2f}ms")
    
    # Show stats
    print("Cache Statistics:")
    stats = client.get_cache_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # Performance comparison
    print("Performance Comparison:")
    print(f"  Cache miss:  {latency1:.2f}ms (CouchDB)")
    print(f"  Cache hit:   {latency2:.2f}ms (Redis)")
    
    if latency2 > 0:
        speedup = latency1 / latency2
        improvement = ((latency1 - latency2) / latency1) * 100
        print(f"  Speedup:     {speedup:.1f}x faster")
        print(f"  Improvement: {improvement:.1f}%")
    
    print("TEST completed!")
    client.close()

