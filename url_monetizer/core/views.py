from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib import messages
from django.views import View
from .forms import UserRegistrationForm

class HomeView(View):
    def get(self, request):
        return render(request, 'core/home.html')

class RegisterView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect('home')
        form = UserRegistrationForm()
        return render(request, 'core/register.html', {'form': form})

    def post(self, request):
        if request.user.is_authenticated:
            return redirect('home')
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.username}! Your account has been registered successfully.")
            return redirect('home')
        else:
            messages.error(request, "There was an error in your registration form.")
        return render(request, 'core/register.html', {'form': form})