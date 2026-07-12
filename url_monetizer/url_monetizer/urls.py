from django.contrib import admin
from django.urls import path, include
from links.views import LinkRedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('dashboard/', include('links.urls')),
    
    # Catch any routing queries at the root level.
    # Keep this path last so it does not block other top-level app views!
    path('<str:code>/', LinkRedirectView.as_view(), name='short_redirect'),
]