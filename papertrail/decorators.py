from functools import wraps
from django.shortcuts import render
from django.contrib.auth.views import redirect_to_login
from apps.profile.models import Profile

def role_required(allowed_roles):
    """Restricts a view to users whose Profile.role is in allowed_roles (or superusers)."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())

            profile, _ = Profile.objects.get_or_create(user=request.user)
            if request.user.is_superuser or profile.role in allowed_roles:
                return view_func(request, *args, **kwargs)

            return render(request, "403.html", {
                "required_roles": allowed_roles,
                "current_role": profile.role,
            }, status=403)
        return _wrapped_view
    return decorator