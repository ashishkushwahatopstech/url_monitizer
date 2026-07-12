from django.conf import settings
from django.db import models

class ShortLink(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='short_links'
    )
    original_url = models.URLField(max_length=2048)
    domain = models.CharField(max_length=255, null=True, blank=True, default='')  # Allowed blank for default host
    short_code = models.CharField(max_length=50, unique=True, db_index=True)
    custom_alias = models.CharField(max_length=50, unique=True, null=True, blank=True, db_index=True)
    
    # Monetization Settings
    is_monetized = models.BooleanField(default=False)
    cpm_rate = models.DecimalField(max_digits=6, decimal_places=2, default=1.50)
    
    # Protection & Access Limits
    password_hash = models.CharField(max_length=255, null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    def get_effective_code(self):
        return self.custom_alias if self.custom_alias else self.short_code

    def __str__(self):
        return f"{self.get_effective_code()} -> {self.original_url[:40]}"

        

class ClickEvent(models.Model):
    short_link = models.ForeignKey(
        ShortLink,
        on_delete=models.CASCADE,
        related_name='click_events'
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    user_agent_raw = models.TextField(null=True, blank=True)
    device_type = models.CharField(max_length=50, null=True, blank=True)
    browser = models.CharField(max_length=100, null=True, blank=True)
    os = models.CharField(max_length=100, null=True, blank=True)
    referrer = models.URLField(max_length=2048, null=True, blank=True)
    country = models.CharField(max_length=100, null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    is_unique_visitor = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"Click on {self.short_link.get_effective_code()} from {self.ip_address or 'Unknown IP'}"


class Wallet(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='wallet'
    )
    balance = models.DecimalField(max_digits=12, decimal_places=6, default=0.000000)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Wallet of {self.user.username} - Balance: ${self.balance:.6f}"


class MonetizationView(models.Model):
    short_link = models.ForeignKey(
        ShortLink,
        on_delete=models.CASCADE,
        related_name='monetized_views'
    )
    click_event = models.OneToOneField(
        ClickEvent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='monetization_view'
    )
    earning_amount = models.DecimalField(max_digits=10, decimal_places=6, default=0.000000)
    counted_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"Paid view on {self.short_link.get_effective_code()} earning ${self.earning_amount:.6f}"


class LedgerEntry(models.Model):
    KIND_EARNING = 'earning'
    KIND_WITHDRAWAL = 'withdrawal'
    KIND_ADJUSTMENT = 'adjustment'
    
    KIND_CHOICES = [
        (KIND_EARNING, 'Earning'),
        (KIND_WITHDRAWAL, 'Withdrawal'),
        (KIND_ADJUSTMENT, 'Adjustment'),
    ]

    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.CASCADE,
        related_name='ledger_entries'
    )
    monetization_view = models.OneToOneField(
        MonetizationView,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ledger_entry'
    )
    amount = models.DecimalField(max_digits=12, decimal_places=6)
    kind = models.CharField(max_length=15, choices=KIND_CHOICES, default=KIND_EARNING)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"Ledger {self.kind} - Amount: ${self.amount:.6f} for {self.wallet.user.username}"


class WithdrawalRequest(models.Model):
    METHOD_STRIPE = 'stripe'
    METHOD_PAYPAL = 'paypal'
    
    METHOD_CHOICES = [
        (METHOD_STRIPE, 'Stripe'),
        (METHOD_PAYPAL, 'PayPal'),
    ]
    
    STATUS_PENDING = 'pending'
    STATUS_PROCESSING = 'processing'
    STATUS_PAID = 'paid'
    STATUS_FAILED = 'failed'
    
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_PROCESSING, 'Processing'),
        (STATUS_PAID, 'Paid'),
        (STATUS_FAILED, 'Failed'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='withdrawal_requests'
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default=METHOD_STRIPE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    provider_reference = models.CharField(max_length=255, null=True, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"Withdrawal of ${self.amount:.2f} for {self.user.username} - {self.status}"