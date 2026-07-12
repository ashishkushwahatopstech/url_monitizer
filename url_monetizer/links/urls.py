from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api import ShortLinkViewSet
from .views import (
    DashboardView, LinkStatsView, LinkStatsJsonView, LinkQrCodeView, 
    LinkMonetizeCompleteView, WalletDashboardView, CreateWithdrawalView, 
    WithdrawalSlipView, DeleteLinkView # Added DeleteLinkView import
)

app_name = 'links'

router = DefaultRouter()
router.register(r'api/links', ShortLinkViewSet, basename='api_links')

urlpatterns = [
    path('', DashboardView.as_view(), name='dashboard'),
    path('<int:pk>/stats/', LinkStatsView.as_view(), name='link_stats'),
    path('<int:pk>/stats/json/', LinkStatsJsonView.as_view(), name='link_stats_json'),
    path('<int:pk>/qr/', LinkQrCodeView.as_view(), name='link_qr_code'),
    path('<int:pk>/monetize/complete/', LinkMonetizeCompleteView.as_view(), name='monetize_complete'),
    
    # Financial paths
    path('wallet/', WalletDashboardView.as_view(), name='wallet_dashboard'),
    path('wallet/withdraw/', CreateWithdrawalView.as_view(), name='create_withdrawal'),
    path('wallet/withdraw/<int:pk>/slip/', WithdrawalSlipView.as_view(), name='withdrawal_slip'),
    
    # Deletion path (New)
    path('<int:pk>/delete/', DeleteLinkView.as_view(), name='delete_link'),
    
    path('', include(router.urls)),
]