from rest_framework import viewsets, status, serializers
from rest_framework.response import Response
from .models import ShortLink
from .serializers import ShortLinkSerializer
from .validators import RESERVED_WORDS
from django.db import models

class ShortLinkViewSet(viewsets.ModelViewSet):
    """
    API endpoint that allows short links to be viewed, created, or deleted.
    Access requires Token-based authentication.
    """
    serializer_class = ShortLinkSerializer

    def get_queryset(self):
        return ShortLink.objects.filter(owner=self.request.user).order_by('-created_at')

    def perform_create(self, serializer):
        from .utils import generate_unique_code
        attempts = 0
        short_code = ""
        while True:
            code = generate_unique_code()
            if code.lower() not in RESERVED_WORDS:
                code_exists = ShortLink.objects.filter(
                    models.Q(short_code=code) | models.Q(custom_alias=code)
                ).exists()
                if not code_exists:
                    short_code = code
                    break
            attempts += 1
            if attempts > 10:
                raise serializers.ValidationError("Unique routing key allocation exhausted. Try again.")
                
        serializer.save(owner=self.request.user, short_code=short_code)