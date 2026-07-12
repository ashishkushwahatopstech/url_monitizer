from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from core.forms import BootstrapFormMixin
from .models import ShortLink
from .validators import validate_alias_format

DOMAIN_CHOICES = [
    ('', 'None (Use Default Site Host)'),
    ('linkly.com', 'linkly.com (Primary Mock)'),
    ('lnk.to', 'lnk.to (Short Suffix)'),
    ('short.ly', 'short.ly (Premium Access)'),
    ('myearn.click', 'myearn.click (Fast Earnings)'),
]

class ShortLinkForm(BootstrapFormMixin, forms.ModelForm):
    domain = forms.ChoiceField(
        choices=DOMAIN_CHOICES,
        required=False,
        initial='',
        label="Domain Shortener Prefix"
    )
    custom_alias = forms.CharField(
        max_length=50,
        required=False,
        validators=[validate_alias_format],
        help_text="Optional custom suffix."
    )
    raw_password = forms.CharField(
        label="Password Protection",
        widget=forms.PasswordInput(attrs={'placeholder': 'Leave blank for none'}),
        required=False,
        help_text="Optional: Visitors must enter this password to proceed."
    )
    has_expiry = forms.BooleanField(
        required=False,
        label="Set Expiration Date?",
        help_text="Check this box to define a time window when this link will expire."
    )

    class Meta:
        model = ShortLink
        fields = ['original_url', 'domain', 'custom_alias', 'is_monetized', 'cpm_rate', 'expires_at']
        widgets = {
            'original_url': forms.URLInput(attrs={'placeholder': 'https://example.com/very-long-link'}),
            'expires_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'cpm_rate': forms.NumberInput(attrs={'step': '0.01', 'min': '0.10'}),
        }

    def clean_custom_alias(self):
        alias = self.cleaned_data.get('custom_alias')
        if not alias:
            return None
        alias = alias.lower().strip()
        
        if ShortLink.objects.filter(custom_alias__iexact=alias).exists() or ShortLink.objects.filter(short_code=alias).exists():
            raise ValidationError("This suffix is already in use by another link.")
        return alias

    def clean_expires_at(self):
        expires_at = self.cleaned_data.get('expires_at')
        if expires_at and expires_at < timezone.now():
            raise ValidationError("The expiration date and time must be set in the future.")
        return expires_at

    def clean(self):
        cleaned_data = super().clean()
        has_expiry = cleaned_data.get('has_expiry')
        # Enforce clean null constraints if expiry is disabled [1]
        if not has_expiry:
            cleaned_data['expires_at'] = None
        return cleaned_data