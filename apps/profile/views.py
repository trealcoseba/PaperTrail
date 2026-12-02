from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render, get_object_or_404
from .models import Profile
from apps.offices.models import Office
from apps.audit_logs.utils import log_audit_event
from papertrail.decorators import role_required
from apps.documents.models import DocumentRequest
from apps.notifications.models import Notification

@login_required
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.full_name = request.POST.get("full_name", "")
        profile.bio = request.POST.get("bio", "")
        profile.save()
        return render(request, "profile/profile.html", {
            "profile": profile,
            "success": "Profile updated successfully!"
        })
    return render(request, "profile/profile.html", {"profile": profile})


@role_required(['admin'])
def user_management_view(request):
    """Admin Panel: Assign roles (student, personnel, admin) and offices to users."""
    success = None

    if request.method == "POST":
        target_user_id = request.POST.get("user_id")
        new_role = request.POST.get("role")
        office_id = request.POST.get("office_id")

        target_user = get_object_or_404(User, id=target_user_id)
        target_profile, _ = Profile.objects.get_or_create(user=target_user)
        target_profile.role = new_role
        
        # FIX: Convert office_id to int() so it matches integer IDs cleanly
        target_profile.office_id = int(office_id) if (office_id and new_role == 'personnel') else None
        target_profile.save()
        target_profile.refresh_from_db()

        if new_role == "personnel" and target_profile.office:
            pending_docs = DocumentRequest.objects.select_related("template").filter(
                pending_docs = DocumentRequest.objects.select_related("template").filter(
                    status__in=["Submitted", "Under Review", "For Signature"]
                )
            )
            for doc in pending_docs:
                current_step = doc.template.steps.filter(step_order=doc.current_step_order).first()
                if current_step and current_step.office_id == target_profile.office_id:
                    already_notified = Notification.objects.filter(
                        user=target_user, document=doc, is_read=False
                    ).exists()
                    if not already_notified:
                        Notification.objects.create(
                            user=target_user,
                            document=doc,
                            title=f"Approval Needed: {doc.tracking_number}",
                            message=f"'{doc.document_title}' is currently waiting at {target_profile.office.code} (Stage {doc.current_step_order})."
                        )

        log_audit_event(request, "ROLE_UPDATED", f"Updated {target_user.username} role to '{new_role}'")
        success = f"Updated role for '{target_user.username}' to {new_role.upper()}!"

    users = User.objects.select_related("profile", "profile__office").all().order_by("id")
    for u in users:
        Profile.objects.get_or_create(user=u)
    users = User.objects.select_related("profile", "profile__office").all().order_by("id")
    offices = Office.objects.all().order_by("code")

    return render(request, "profile/user_management.html", {
        "users": users,
        "offices": offices,
        "success": success,
    })