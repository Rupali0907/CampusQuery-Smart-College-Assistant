from app.agent import _RESPONSE_CACHE

def get_cache_stats() -> dict:
    return {
        'cached_queries': len(_RESPONSE_CACHE),
        'keys': list(_RESPONSE_CACHE.keys()),
    }
