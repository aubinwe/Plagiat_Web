from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import IntegrityError
from .models import Personne

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            
            # Gestion de la redirection vers la page demandée initialement (paramètre 'next')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url:
                return redirect(next_url)

            # Redirection par défaut selon le rôle
            if user.role == 'ETUDIANT':
                return redirect('etudiant_dashboard')
            elif user.role == 'CORDONATEUR':
                return redirect('cordo_dashboard')
            elif user.role == 'DA':
                return redirect('da_dashboard')
            else:
                return redirect('home')
        else:
            return render(request, 'utilisateurs/login.html', {'error': 'Identifiants invalides', 'messages': [{'tags': 'danger', 'content': 'Identifiants invalides'}]})
    return render(request, 'utilisateurs/login.html')

def logout_view(request):
    logout(request)
    return redirect('login')

def home_redirect(request):
    # Tout le monde voit la page vitrine maintenant !
    return render(request, 'utilisateurs/landing.html')

def register_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        prenom = request.POST.get('prenom')
        nom = request.POST.get('nom')
        role = request.POST.get('role', 'ETUDIANT')
        
        import random, string
        prefix = role[:3].upper()
        rand_str = ''.join(random.choices(string.digits, k=4))
        matricule = f"{prefix}-{rand_str}"
        username = email

        try:
            user = Personne.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=prenom,
                last_name=nom,
                matricule=matricule,
                role=role
            )
            login(request, user)
            messages.success(request, f"Compte créé avec succès ! Bienvenue {prenom}.")
            return redirect('home')
        except IntegrityError:
            messages.error(request, "Un utilisateur avec ce matricule ou email existe déjà.")
            return redirect('register')
            
    return render(request, 'utilisateurs/register.html')
