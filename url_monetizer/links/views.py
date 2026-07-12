import io
import logging
import time
from datetime import timedelta
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone


from django.utils.decorators import method_decorator
from .decorators import rate_limit  # Added import

from django.contrib.auth.hashers import make_password, check_password
from django.db import models, transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse, HttpResponse
from django.utils.module_loading import import_string
from django.conf import settings
from django.template.loader import render_to_string

import qrcode
import stripe
from user_agents import parse as parse_ua

from .models import ShortLink, ClickEvent, Wallet, MonetizationView, LedgerEntry, WithdrawalRequest
from .forms import ShortLinkForm
from .validators import RESERVED_WORDS

logger = logging.getLogger(__name__)

def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def parse_user_agent(ua_string):
    if not ua_string:
        return "Unknown", "Unknown", "Unknown"
    try:
        user_agent = parse_ua(ua_string)
        if user_agent.is_mobile:
            device = "Mobile"
        elif user_agent.is_tablet:
            device = "Tablet"
        elif user_agent.is_pc:
            device = "PC"
        elif user_agent.is_bot:
            device = "Bot"
        else:
            device = "Unknown"
        browser = f"{user_agent.browser.family} {user_agent.browser.version_string}".strip()
        os = f"{user_agent.os.family} {user_agent.os.version_string}".strip()
        return device, browser, os
    except Exception as e:
        logger.error(f"Error parsing user agent: {e}")
        return "Unknown", "Unknown", "Unknown"

def get_geolocation_provider():
    provider_path = getattr(settings, 'GEOLOCATION_PROVIDER', 'links.services.geolocation.FreeApiGeoProvider')
    try:
        return import_string(provider_path)()
    except Exception as e:
        logger.error(f"Failed to load geolocation provider '{provider_path}': {e}. Falling back to default.")
        from .services.geolocation import FreeApiGeoProvider
        return FreeApiGeoProvider()

@method_decorator(rate_limit(key_prefix='create_link', limit=10, period=60), name='post')
class DashboardView(LoginRequiredMixin, View):
    def get(self, request):
        form = ShortLinkForm()
        user_links = ShortLink.objects.filter(owner=request.user).annotate(
            total_clicks=Count('click_events'),
            unique_clicks=Count('click_events', filter=Q(click_events__is_unique_visitor=True))
        ).order_by('-created_at')
        
        return render(request, 'links/dashboard.html', {
            'form': form,
            'links': user_links
        })

    def post(self, request):
        form = ShortLinkForm(request.POST)
        if form.is_valid():
            short_link = form.save(commit=False)
            short_link.owner = request.user
            
            from .utils import generate_unique_code
            attempts = 0
            while True:
                code = generate_unique_code()
                if code.lower() not in RESERVED_WORDS:
                    code_exists = ShortLink.objects.filter(
                        models.Q(short_code=code) | models.Q(custom_alias=code)
                    ).exists()
                    if not code_exists:
                        short_link.short_code = code
                        break
                attempts += 1
                if attempts > 10:
                    messages.error(request, "Failed to generate a unique routing key. Please try again.")
                    return redirect('links:dashboard')
            
            raw_password = form.cleaned_data.get('raw_password')
            if raw_password:
                short_link.password_hash = make_password(raw_password)

            short_link.save()
            messages.success(request, "Short link created successfully.")
            return redirect('links:dashboard')
        else:
            user_links = ShortLink.objects.filter(owner=request.user).annotate(
                total_clicks=Count('click_events'),
                unique_clicks=Count('click_events', filter=Q(click_events__is_unique_visitor=True))
            ).order_by('-created_at')
            messages.error(request, "Please correct the errors below.")
            return render(request, 'links/dashboard.html', {
                'form': form,
                'links': user_links
            })

# ... [Keep your existing imports and other views completely unchanged]

class DeleteLinkView(LoginRequiredMixin, View):
    """Securely deletes a shortened URL after verifying database ownership."""
    def post(self, request, pk):
        link = get_object_or_404(ShortLink, pk=pk, owner=request.user)
        code = link.get_effective_code()
        link.delete()
        messages.success(request, f"Short link /{code} was deleted successfully.")
        return redirect('links:dashboard')


class LinkRedirectView(View):
    def get(self, request, code):
        link = ShortLink.objects.filter(models.Q(short_code=code) | models.Q(custom_alias=code), is_active=True).first()
        if not link:
            raise Http404("Short link not found or inactive.")
        if link.expires_at and link.expires_at < timezone.now():
            return render(request, 'links/expired.html', status=410)
        if link.password_hash:
            session_key = f"unlocked_link_{link.id}"
            if not request.session.get(session_key):
                return render(request, 'links/password_gate.html', {'link': link})
        if link.is_monetized:
            request.session[f"interstitial_start_{link.id}"] = time.time()
            return render(request, 'links/interstitial.html', {'link': link})
        self._record_click(request, link)
        return redirect(link.original_url)

    def post(self, request, code):
        link = ShortLink.objects.filter(models.Q(short_code=code) | models.Q(custom_alias=code), is_active=True).first()
        if not link:
            raise Http404("Short link not found or inactive.")
        if link.expires_at and link.expires_at < timezone.now():
            return render(request, 'links/expired.html', status=410)
        submitted_password = request.POST.get('password', '')
        if link.password_hash and check_password(submitted_password, link.password_hash):
            request.session[f"unlocked_link_{link.id}"] = True
            return redirect(request.path)
        return render(request, 'links/password_gate.html', {'link': link, 'error': "Incorrect password. Please try again."})

    def _record_click(self, request, link):
        try:
            ip = get_client_ip(request)
            ua_string = request.META.get('HTTP_USER_AGENT', '')
            device, browser, os = parse_user_agent(ua_string)
            raw_referrer = request.META.get('HTTP_REFERER', '')
            referrer = raw_referrer[:2048] if raw_referrer else None
            time_threshold = timezone.now() - timedelta(hours=24)
            is_unique = not ClickEvent.objects.filter(short_link=link, ip_address=ip, created_at__gte=time_threshold).exists()
            geo_provider = get_geolocation_provider()
            country, city = geo_provider.lookup(ip)
            return ClickEvent.objects.create(short_link=link, ip_address=ip, user_agent_raw=ua_string, device_type=device, browser=browser, os=os, referrer=referrer, country=country, city=city, is_unique_visitor=is_unique)
        except Exception as e:
            logger.error(f"Failed to record ClickEvent: {e}")
            return None


class LinkMonetizeCompleteView(View):
    def post(self, request, pk):
        link = get_object_or_404(ShortLink, pk=pk, is_active=True)
        start_time = request.session.pop(f"interstitial_start_{link.id}", None)
        if not start_time:
            return JsonResponse({'error': 'Invalid ad session start.'}, status=400)
        elapsed = time.time() - start_time
        if elapsed < 4.8:
            return JsonResponse({'error': 'Ad skipped too early. Fraud attempt flagged.'}, status=403)
        redirect_view = LinkRedirectView()
        click_event = redirect_view._record_click(request, link)
        ip = get_client_ip(request)
        one_hour_ago = timezone.now() - timedelta(hours=1)
        duplicate_view = MonetizationView.objects.filter(short_link=link, click_event__ip_address=ip, counted_at__gte=one_hour_ago).exists()
        earning = 0.000000
        if not duplicate_view:
            earning = float(link.cpm_rate) / 1000.00
        try:
            with transaction.atomic():
                wallet, _ = Wallet.objects.select_for_update().get_or_create(user=link.owner)
                m_view = MonetizationView.objects.create(short_link=link, click_event=click_event, earning_amount=earning)
                if earning > 0.000000:
                    LedgerEntry.objects.create(wallet=wallet, monetization_view=m_view, amount=earning, kind=LedgerEntry.KIND_EARNING)
                    wallet.balance = models.F('balance') + earning
                    wallet.save()
        except Exception as e:
            logger.error(f"Failed to record atomic ledger updates: {e}")
            return JsonResponse({'error': 'Server transaction failed.'}, status=500)
        return JsonResponse({'destination': link.original_url})


# ==============================================================================
# WALLET & WITHDRAWAL CONTROLLERS (Corrected)
# ==============================================================================

class WalletDashboardView(LoginRequiredMixin, View):
    def get(self, request):
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        ledger_entries = LedgerEntry.objects.filter(wallet=wallet).order_by('-created_at')
        withdrawal_requests = WithdrawalRequest.objects.filter(user=request.user).order_by('-requested_at')
        
        return render(request, 'links/wallet.html', {
            'wallet': wallet,
            'ledger_entries': ledger_entries,
            'withdrawal_requests': withdrawal_requests,
            'minimum_limit': settings.STRIPE_PAYOUT_MINIMUM_LIMIT
        })


class CreateWithdrawalView(LoginRequiredMixin, View):
    def post(self, request):
        try:
            amount_str = request.POST.get('amount', '')
            amount = models.DecimalField(max_digits=12, decimal_places=2).to_python(amount_str)
        except Exception:
            messages.error(request, "Invalid payout amount format.")
            return redirect('links:wallet_dashboard')

        minimum_limit = getattr(settings, 'STRIPE_PAYOUT_MINIMUM_LIMIT', 5.00)
        if amount < minimum_limit:
            messages.error(request, f"The minimum withdrawal amount is ${minimum_limit:.2f}.")
            return redirect('links:wallet_dashboard')

        payout_request = None
        try:
            with transaction.atomic():
                # 1. Fetch or create the wallet and apply a safe database locking re-query
                wallet, _ = Wallet.objects.get_or_create(user=request.user)
                wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)
                
                # Check actual available balance
                if wallet.balance < amount:
                    messages.error(request, "Insufficient funds in your balance.")
                    return redirect('links:wallet_dashboard')

                # 2. Instantiate pending WithdrawalRequest record
                payout_request = WithdrawalRequest.objects.create(
                    user=request.user,
                    amount=amount,
                    status=WithdrawalRequest.STATUS_PENDING,
                    method=WithdrawalRequest.METHOD_STRIPE
                )

                # 3. Create negative Withdrawal ledger entry
                LedgerEntry.objects.create(
                    wallet=wallet,
                    amount=-amount,
                    kind=LedgerEntry.KIND_WITHDRAWAL
                )

                # 4. Deduct immediately from the user balance to lock funds during pending transfer
                wallet.balance = models.F('balance') - amount
                wallet.save()

        except Exception as e:
            logger.error(f"Failed to instantiate withdrawal session atomically: {e}")
            messages.error(request, "A database transaction error occurred. Please try again.")
            return redirect('links:wallet_dashboard')

        # Run the Stripe Payout network request OUTSIDE the active database transaction lock [1].
        if payout_request:
            self._process_payout(request, payout_request)
            
        return redirect('links:wallet_dashboard')

    def _process_payout(self, request, payout_request):
        """Simulates or issues payouts via Stripe outside active database locks."""
        api_key = getattr(settings, 'STRIPE_SECRET_KEY', 'sk_test_placeholder_keys_only')

        # Fallback simulation if Stripe keys are placeholder-only [1]
        if api_key == 'sk_test_placeholder_keys_only':
            payout_request.status = WithdrawalRequest.STATUS_PAID
            payout_request.provider_reference = f"ch_mock_{time.time():.0f}"
            payout_request.save()
            messages.success(request, f"Simulated test-mode payout of ${payout_request.amount:.2f} completed successfully.")
            return

        try:
            stripe.api_key = api_key
            payout = stripe.Payout.create(
                amount=int(payout_request.amount * 100),  # In cents
                currency="usd",
                method="instant",
                statement_descriptor="LINKLY PAYOUT"
            )
            payout_request.status = WithdrawalRequest.STATUS_PAID
            payout_request.provider_reference = payout.id
            payout_request.save()
            messages.success(request, f"Instant payout of ${payout_request.amount:.2f} issued via Stripe successfully.")
        except Exception as e:
            logger.error(f"Stripe Payout API exception thrown: {e}")
            payout_request.status = WithdrawalRequest.STATUS_FAILED
            payout_request.save()
            
            # Safe refund loop on failure
            try:
                with transaction.atomic():
                    wallet = Wallet.objects.select_for_update().get(user=payout_request.user)
                    wallet.balance = models.F('balance') + payout_request.amount
                    wallet.save()
                    
                    LedgerEntry.objects.create(
                        wallet=wallet,
                        amount=payout_request.amount,
                        kind=LedgerEntry.KIND_ADJUSTMENT
                    )
                messages.error(request, f"Stripe Transfer Failed: {e}. Funds returned to your wallet.")
            except Exception as db_err:
                logger.error(f"Failed to refund user wallet on stripe failure: {db_err}")
                messages.error(request, "Stripe transfer failed and refund system encountered an error.")


class WithdrawalSlipView(LoginRequiredMixin, View):
    def get(self, request, pk):
        req = get_object_or_404(WithdrawalRequest, pk=pk, user=request.user, status=WithdrawalRequest.STATUS_PAID)
        html_string = render_to_string('links/payment_slip.html', {'payout': req})
        
        try:
            from weasyprint import HTML
            pdf_file = HTML(string=html_string).write_pdf()
            response = HttpResponse(pdf_file, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="receipt_{req.provider_reference}.pdf"'
            return response
        except Exception as e:
            logger.warning(f"WeasyPrint library environment issues: {e}. Rendering fallback HTML view.")
            return HttpResponse(html_string)


class LinkStatsView(LoginRequiredMixin, View):
    def get(self, request, pk):
        link = get_object_or_404(ShortLink, pk=pk, owner=request.user)
        summary = ClickEvent.objects.filter(short_link=link).aggregate(total_clicks=Count('id'), unique_clicks=Count('id', filter=Q(is_unique_visitor=True)))
        return render(request, 'links/stats.html', {'link': link, 'summary': summary, 'absolute_short_url': request.build_absolute_uri(f"/{link.get_effective_code()}/")})

class LinkStatsJsonView(LoginRequiredMixin, View):
    def get(self, request, pk):
        link = get_object_or_404(ShortLink, pk=pk, owner=request.user)
        today = timezone.now().date()
        date_list = [today - timedelta(days=x) for x in range(30)]
        date_list.reverse()
        clicks_by_day = {date.strftime('%Y-%m-%d'): 0 for date in date_list}
        thirty_days_ago = timezone.now() - timedelta(days=30)
        raw_clicks = ClickEvent.objects.filter(short_link=link, created_at__gte=thirty_days_ago).values('created_at__date').annotate(count=Count('id'))
        for click in raw_clicks:
            date_str = click['created_at__date'].strftime('%Y-%m-%d')
            if date_str in clicks_by_day:
                clicks_by_day[date_str] = click['count']
        devices = list(ClickEvent.objects.filter(short_link=link).values('device_type').annotate(count=Count('id')).order_by('-count')[:10])
        browsers = list(ClickEvent.objects.filter(short_link=link).values('browser').annotate(count=Count('id')).order_by('-count')[:10])
        os_split = list(ClickEvent.objects.filter(short_link=link).values('os').annotate(count=Count('id')).order_by('-count')[:10])
        countries = list(ClickEvent.objects.filter(short_link=link).values('country').annotate(count=Count('id')).order_by('-count')[:10])
        referrers = list(ClickEvent.objects.filter(short_link=link).values('referrer').annotate(count=Count('id')).order_by('-count')[:10])
        data = {
            'timeline': {'labels': list(clicks_by_day.keys()), 'values': list(clicks_by_day.values())},
            'devices': {'labels': [d['device_type'] or 'Unknown' for d in devices], 'values': [d['count'] for d in devices]},
            'browsers': {'labels': [b['browser'] or 'Unknown' for b in browsers], 'values': [b['count'] for b in browsers]},
            'os': {'labels': [o['os'] or 'Unknown' for o in os_split], 'values': [o['count'] for o in os_split]},
            'countries': {'labels': [c['country'] or 'Unknown' for c in countries], 'values': [c['count'] for c in countries]},
            'referrers': [{'referrer': r['referrer'] or 'Direct / No Referrer', 'count': r['count']} for r in referrers]
        }
        return JsonResponse(data)

class LinkQrCodeView(LoginRequiredMixin, View):
    def get(self, request, pk):
        link = get_object_or_404(ShortLink, pk=pk, owner=request.user)
        short_url = request.build_absolute_uri(f"/{link.get_effective_code()}/")
        qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
        qr.add_data(short_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        response = HttpResponse(buffer.getvalue(), content_type="image/png")
        response['Content-Disposition'] = f'attachment; filename="qr_{link.get_effective_code()}.png"'
        return response