from django.contrib import admin
from django.db import models, transaction
from .models import ShortLink, ClickEvent, Wallet, MonetizationView, LedgerEntry, WithdrawalRequest

@admin.register(ShortLink)
class ShortLinkAdmin(admin.ModelAdmin):
    list_display = ('get_effective_code', 'owner', 'domain', 'is_monetized', 'is_active', 'created_at')
    list_filter = ('is_monetized', 'is_active', 'created_at', 'domain')
    search_fields = ('short_code', 'custom_alias', 'original_url', 'owner__username')
    actions = ['suspend_links', 'activate_links']

    def suspend_links(self, request, queryset):
        rows_updated = queryset.update(is_active=False)
        self.message_user(request, f"{rows_updated} links suspended successfully.")
    suspend_links.short_description = "🔴 Suspend Selected Links (Flag Fraud)"

    def activate_links(self, request, queryset):
        rows_updated = queryset.update(is_active=True)
        self.message_user(request, f"{rows_updated} links reactivated successfully.")
    activate_links.short_description = "🟢 Reactivate Selected Links"


@admin.register(ClickEvent)
class ClickEventAdmin(admin.ModelAdmin):
    list_display = ('short_link', 'ip_address', 'device_type', 'country', 'is_unique_visitor', 'created_at')
    list_filter = ('is_unique_visitor', 'device_type', 'country', 'created_at')
    search_fields = ('ip_address', 'short_link__short_code', 'short_link__custom_alias')


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance', 'updated_at')
    search_fields = ('user__username',)


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ('wallet', 'amount', 'kind', 'created_at')
    list_filter = ('kind', 'created_at')
    search_fields = ('wallet__user__username',)

    def save_model(self, request, obj, form, change):
        """
        Intercepts initial creations to atomically add or deduct funds from matching 
        user wallets while preserving the integrity of transactional financial audit lines.
        """
        if not change: # Only calculate balance updates on new entries
            with transaction.atomic():
                wallet = Wallet.objects.select_for_update().get(pk=obj.wallet.pk)
                obj.save()
                
                # Atomically apply the amount value to the user wallet balance database row
                wallet.balance = models.F('balance') + obj.amount
                wallet.save()
        else:
            super().save_model(request, obj, form, change)


admin.site.register(MonetizationView)
admin.site.register(WithdrawalRequest)