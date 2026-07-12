import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-your-development-only-secret-key-change-me'

DEBUG = False

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # REST Framework (Added for Step 9)
    'rest_framework',
    'rest_framework.authtoken', # Enables secure API Token authentication
    
    # Custom Apps
    'core.apps.CoreConfig',
    'links.apps.LinksConfig',
]


# ==============================================================================
# REST FRAMEWORK CONFIGURATION
# ==============================================================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ]
}


MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'url_monetizer.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [], # We will rely on app-level directories: app_name/templates
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'url_monetizer.wsgi.application'

# Database Setup
# Using SQLite for local development convenience. 
# We can swap this with PostgreSQL later in settings.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Custom User Model configuration
AUTH_USER_MODEL = 'core.User'

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static' if (BASE_DIR / 'static').exists() else BASE_DIR
]

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Redirect configurations for authentication
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'
LOGIN_URL = 'login'


# ==============================================================================
# GEOLOCATION CONFIGURATION
# ==============================================================================
# Options:
# 'links.services.geolocation.FreeApiGeoProvider' (Default zero-dependency API)
# 'links.services.geolocation.MaxMindGeoProvider' (Local MaxMind .mmdb offline parser)
GEOLOCATION_PROVIDER = 'links.services.geolocation.FreeApiGeoProvider'

# Set path for offline lookup if MaxMind is chosen:
GEOIP2_DATABASE_PATH = os.path.join(BASE_DIR, 'geoip', 'GeoLite2-City.mmdb')

# ==============================================================================
# STRIPE PAYMENTS CONFIGURATION (TEST MODE ONLY)
# ==============================================================================
# Never use real credentials or production keys.
STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY', 'sk_test_placeholder_keys_only')
STRIPE_PAYOUT_MINIMUM_LIMIT = 5.00 # Minimum balance threshold required to file a withdrawal