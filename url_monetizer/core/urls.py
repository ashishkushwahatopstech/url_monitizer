from django.urls import path
from django.contrib.auth import views as auth_views
from .views import HomeView, RegisterView

urlpatterns = [
    path('', HomeView.as_view(), name='home'),
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', auth_views.LoginView.as_view(
        template_name='core/login.html',
        redirect_authenticated_user=True
    ), name='login'),
    # Django 5 requires POST for logouts to improve security.
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
]