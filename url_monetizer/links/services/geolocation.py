import abc
import json
import logging
import urllib.request
from django.conf import settings

logger = logging.getLogger(__name__)

class BaseGeoProvider(metaclass=abc.ABCMeta):
    """Abstract interface defining standard methods for lookups."""
    @abc.abstractmethod
    def lookup(self, ip_address):
        """Returns tuple of (country_name, city_name) for a given IP."""
        pass


class FreeApiGeoProvider(BaseGeoProvider):
    """
    A zero-dependency HTTP fallback provider.
    Uses 'ip-api.com' (Free endpoint, HTTP-only, 45 requests per minute limit).
    """
    def lookup(self, ip_address):
        if ip_address in ('127.0.0.1', '::1', None):
            return "Localhost", "Localhost"
        
        try:
            url = f"http://ip-api.com/json/{ip_address}"
            req = urllib.request.Request(url, headers={'User-Agent': 'Linkly/1.0'})
            with urllib.request.urlopen(req, timeout=3) as response:
                data = json.loads(response.read().decode('utf-8'))
                if data.get('status') == 'success':
                    country = data.get('country', 'Unknown')
                    city = data.get('city', 'Unknown')
                    return country, city
        except Exception as e:
            logger.error(f"FreeApiGeoProvider failed lookup: {e}")
            
        return "Unknown", "Unknown"


class MaxMindGeoProvider(BaseGeoProvider):
    """
    Offline local provider reading MaxMind .mmdb files via geoip2.
    Requires setting 'GEOIP2_DATABASE_PATH' in settings.py.
    """
    def lookup(self, ip_address):
        if ip_address in ('127.0.0.1', '::1', None):
            return "Localhost", "Localhost"
            
        db_path = getattr(settings, 'GEOIP2_DATABASE_PATH', None)
        if not db_path:
            logger.warning("MaxMind database path configuration missing.")
            return "Unknown", "Unknown"
            
        try:
            import geoip2.database
            with geoip2.database.Reader(db_path) as reader:
                response = reader.city(ip_address)
                country = response.country.name or "Unknown"
                city = response.city.name or "Unknown"
                return country, city
        except ImportError:
            logger.error("geoip2 library is not installed.")
        except Exception as e:
            logger.error(f"MaxMind DB lookup failed: {e}")
            
        return "Unknown", "Unknown"