import time
from django.core.cache import cache
from django.http import HttpResponseForbidden
from functools import wraps

def rate_limit(key_prefix, limit, period):
    """
    A lightweight, rolling-window rate-limiting decorator backed by Django's cache.
    
    limit: maximum allowed attempts within the window
    period: time window duration in seconds
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # Resolve client IP address, accounting for reverse proxies
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip = x_forwarded_for.split(',')[0].strip()
            else:
                ip = request.META.get('REMOTE_ADDR')
                
            cache_key = f"ratelimit_{key_prefix}_{ip}"
            request_timestamps = cache.get(cache_key, [])
            
            now = time.time()
            # Clean timestamps that fall outside our active tracking window
            request_timestamps = [t for t in request_timestamps if now - t < period]
            
            if len(request_timestamps) >= limit:
                return HttpResponseForbidden("Too many requests. Please try again later.")
                
            request_timestamps.append(now)
            # Persist tracking timestamps with a TTL matched to the window period
            cache.set(cache_key, request_timestamps, period)
            
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator