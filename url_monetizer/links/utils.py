import secrets
import string

def generate_unique_code(length=6):
    """Generates a secure, random alphanumeric code for short links."""
    characters = string.ascii_letters + string.digits
    return ''.join(secrets.choice(characters) for _ in range(length))