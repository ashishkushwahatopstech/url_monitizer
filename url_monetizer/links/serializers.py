from rest_framework import serializers
from .models import ShortLink
from .validators import validate_alias_format

class ShortLinkSerializer(serializers.ModelSerializer):
    short_url = serializers.SerializerMethodField()

    class Meta:
        model = ShortLink
        fields = [
            'id', 'original_url', 'short_code', 'custom_alias', 
            'is_monetized', 'cpm_rate', 'expires_at', 'is_active', 
            'created_at', 'short_url'
        ]
        read_only_fields = ['id', 'short_code', 'created_at', 'is_active']

    def get_short_url(self, obj):
        request = self.context.get('request')
        code = obj.get_effective_code()
        if request:
            return request.build_absolute_uri(f"/{code}/")
        return f"/{code}/"

    def validate_custom_alias(self, value):
        if not value:
            return None
        value = value.lower().strip()
        # Enforce reserved-word and format validations
        validate_alias_format(value)
        
        # Check uniqueness against both custom_alias and short_code fields
        if ShortLink.objects.filter(custom_alias__iexact=value).exists() or ShortLink.objects.filter(short_code=value).exists():
            raise serializers.ValidationError("This custom alias is already taken.")
        return value