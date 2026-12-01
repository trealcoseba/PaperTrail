from apps.profile.models import Profile
from apps.user_settings.models import UserSettings
from apps.notifications.models import Notification

def user_context(request):
    if not request.user.is_authenticated:
        return {}

    profile, _ = Profile.objects.get_or_create(user=request.user)
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()

    effective_role = "admin" if request.user.is_superuser else profile.role

    return {
        "user_role": effective_role,
        "user_office": profile.office,
        "dark_mode": settings_obj.dark_mode,
        "unread_notif_count": unread_count,
    }