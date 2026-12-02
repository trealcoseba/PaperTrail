import re
from django.contrib.auth.models import User
from django.shortcuts import render, redirect
from apps.profile.models import Profile
from apps.user_settings.models import UserSettings

# Accepts: xx-xxxx-xxx (e.g. 22-1234-567) OR xxxx-xxxxx (e.g. 2024-00123)
ID_NUMBER_REGEX = re.compile(r"^(\d{2}-\d{4}-\d{3}|\d{4}-\d{5})$")

def register_view(request):
    if request.user.is_authenticated:
        return redirect("home:home")

    if request.method == "POST":
        id_number = request.POST.get("username", "").strip()
        password = request.POST.get("password")
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()

        if not ID_NUMBER_REGEX.match(id_number):
            return render(request, "register/register.html", {
                "error": "Invalid ID Number format. Use xx-xxxx-xxx (e.g. 22-1234-567) or xxxx-xxxxx (e.g. 2024-00123)."
            })

        if User.objects.filter(username=id_number).exists():
            return render(request, "register/register.html", {
                "error": "An account with this ID Number already exists."
            })

        user = User.objects.create_user(
            username=id_number,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        Profile.objects.create(
            user=user,
            full_name=f"{first_name} {last_name}".strip(),
            bio="Student Document Requester"
        )
        UserSettings.objects.create(user=user)

        return redirect("login:login")

    return render(request, "register/register.html")