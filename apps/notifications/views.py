from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Notification
from apps.profile.models import Profile

@login_required
def notification_list_view(request):
    notifications = Notification.objects.filter(user=request.user).order_by("-created_at")
    unread_count = notifications.filter(is_read=False).count()

    return render(request, "notifications/list.html", {
        "notifications": notifications,
        "unread_count": unread_count,
    })

@login_required
def mark_read_view(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save()

    if notif.document:
        profile, _ = Profile.objects.get_or_create(user=request.user)
        # If personnel and document is actively waiting at their office, jump straight to Process Stage
        if profile.role == "personnel" and profile.office and notif.document.status in ["Submitted", "Under Review", "For Signature"]:
            current_step = notif.document.template.steps.filter(step_order=notif.document.current_step_order).first()
            if current_step and current_step.office_id == profile.office_id:
                return redirect("documents:process", tracking_number=notif.document.tracking_number)

        return redirect("documents:track", tracking_number=notif.document.tracking_number)

    return redirect("notifications:list")

@login_required
def mark_all_read_view(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect("notifications:list")