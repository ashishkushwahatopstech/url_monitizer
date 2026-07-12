import re
from django.core.exceptions import ValidationError

# Set of paths that must not be used as aliases
RESERVED_WORDS = {
    'admin', 'login', 'register', 'static', 'logout', 'api', 'media',
    'dashboard', 'links', 'home', 'accounts', 'wallet', 'withdraw',
    'analytics', 'payout', 'monetize', 'ledger', 'help', 'about', 'privacy',
    'terms', 'faq', 'support', 'contact'
}

def validate_alias_format(value):
    if not re.match(r'^[a-zA-Z0-9_-]+$', value):
        raise ValidationError("Only alphanumeric characters, hyphens, and underscores are allowed.")
    if value.lower() in RESERVED_WORDS:
        raise ValidationError("This custom alias is reserved for system use and cannot be used.")