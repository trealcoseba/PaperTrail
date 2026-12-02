import random
import re
from urllib.parse import quote
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Q
from django.db.models import Q, Subquery
from django.contrib.auth.models import User
from apps.profile.models import Profile
from papertrail.decorators import role_required

from .models import DocumentRequest, DocumentStageLog
from apps.workflows.models import WorkflowTemplate, WorkflowTemplateStep
from apps.offices.models import Office
from apps.notifications.models import Notification
from apps.audit_logs.utils import log_audit_event


def ensure_default_workflow_steps(template):
    """Guarantees that a template always has all 5 required sequential stages."""
    Office.objects.filter(code="DEAN_ENG").update(code="DEAN")

    if template.steps.count() < 5:
        off_chair, _ = Office.objects.get_or_create(code="DEPT_CHAIR", defaults={"name": "Department Chair Office", "building_location": "CS Bldg Rm 201"})
        off_dean, _ = Office.objects.get_or_create(code="DEAN", defaults={"name": "College Dean's Office", "building_location": "Main Wing Rm 302"})
        off_reg, _ = Office.objects.get_or_create(code="REGISTRAR", defaults={"name": "University Registrar", "building_location": "Admin Bldg Rm 101"})
        off_cashier, _ = Office.objects.get_or_create(code="CASHIER", defaults={"name": "Accounting & Cashier", "building_location": "Finance Bldg Rm 104"})
        off_vpaa, _ = Office.objects.get_or_create(code="VPAA", defaults={"name": "Office of Academic Affairs", "building_location": "Admin Bldg Rm 401"})

        WorkflowTemplateStep.objects.get_or_create(template=template, step_order=1, defaults={"office": off_chair, "required_action": "Initial Evaluation & Endorsement", "expected_duration_days": 1})
        WorkflowTemplateStep.objects.get_or_create(template=template, step_order=2, defaults={"office": off_dean, "required_action": "Dean Review & Signature", "expected_duration_days": 1})
        WorkflowTemplateStep.objects.get_or_create(template=template, step_order=3, defaults={"office": off_reg, "required_action": "Scholastic Record Verification", "expected_duration_days": 2})
        WorkflowTemplateStep.objects.get_or_create(template=template, step_order=4, defaults={"office": off_cashier, "required_action": "Student Account Clearance", "expected_duration_days": 1})
        WorkflowTemplateStep.objects.get_or_create(template=template, step_order=5, defaults={"office": off_vpaa, "required_action": "Final Approval & Document Release", "expected_duration_days": 1})

def notify_office_staff(office, doc, title, message):
    """Sends an in-app notification to all personnel assigned to the target office."""
    if not office:
        return
    staff_profiles = Profile.objects.select_related("user").filter(
        role="personnel",
        office=office
    )
    for sp in staff_profiles:
        Notification.objects.create(
            user=sp.user,
            document=doc,
            title=title,
            message=message
        )

def ensure_document_qr(request, doc):
    """Generates and saves the real absolute tracking QR code URL into Supabase."""
    track_path = reverse("documents:track", args=[doc.tracking_number])
    absolute_track_url = request.build_absolute_uri(track_path)
    qr_img_url = f"https://api.qrserver.com/v1/create-qr-code/?size=160x160&data={quote(absolute_track_url)}"
    if doc.qr_code_url != qr_img_url:
        doc.qr_code_url = qr_img_url
        doc.save(update_fields=["qr_code_url"])
    return absolute_track_url

@role_required(['student', 'admin'])
def create_document_view(request):
    template = WorkflowTemplate.objects.first()
    if not template:
        template = WorkflowTemplate.objects.create(
            title="University Academic Clearance & Endorsement",
            description="5-stage sequential processing workflow across academic and administrative offices.",
            estimated_total_days=5
        )
    ensure_default_workflow_steps(template)

    templates = WorkflowTemplate.objects.filter(is_active=True)

    if request.method == "POST":
        template_id = request.POST.get("template_id")
        title = request.POST.get("document_title")
        purpose = request.POST.get("purpose")
        selected_template = get_object_or_404(WorkflowTemplate, id=template_id)
        ensure_default_workflow_steps(selected_template)

        tracking_num = f"PT-2026-{random.randint(1000, 9999)}"

        doc = DocumentRequest.objects.create(
            tracking_number=tracking_num,
            student=request.user,
            template=selected_template,
            document_title=title,
            purpose=purpose,
            current_step_order=1,
            status="Under Review"
        )
        ensure_document_qr(request, doc)

        first_step = selected_template.steps.first()
        if first_step:
            DocumentStageLog.objects.create(
                document=doc,
                step_order=1,
                office=first_step.office,
                actor=None,
                action_taken="Submitted for Review",
                remarks="Document received into department chair queue.",
                entered_at=timezone.now()
            )
            Notification.objects.create(
                user=request.user,
                document=doc,
                title=f"Request Submitted: {doc.tracking_number}",
                message=f"Your document '{doc.document_title}' has been submitted to {first_step.office.name}."
            )
            notify_office_staff(
                first_step.office,
                doc,
                f"Approval Needed: {doc.tracking_number}",
                f"New document '{doc.document_title}' by {request.user.username} is waiting for {first_step.office.code} review."
            )

        log_audit_event(request, "DOCUMENT_SUBMITTED", f"Submitted {doc.tracking_number}: {doc.document_title}")
        return redirect("documents:track", tracking_number=doc.tracking_number)

    return render(request, "documents/create_request.html", {"templates": templates})


@login_required
def tracker_view(request, tracking_number):
    document = get_object_or_404(DocumentRequest, tracking_number=tracking_number)
    ensure_default_workflow_steps(document.template)
    track_url = ensure_document_qr(request, document)

    steps = document.template.steps.all().order_by("step_order")

    if document.stage_logs.count() == 0 and steps.exists():
        DocumentStageLog.objects.create(
            document=document,
            step_order=1,
            office=steps.first().office,
            actor=None,
            action_taken="Submitted for Review",
            remarks="Document received into department chair queue.",
            entered_at=timezone.now()
        )

    logs = document.stage_logs.all().order_by("-entered_at")
    current_step = steps.filter(step_order=document.current_step_order).first()
    next_step = steps.filter(step_order=document.current_step_order + 1).first()

    return render(request, "documents/tracker.html", {
        "document": document,
        "steps": steps,
        "logs": logs,
        "current_step": current_step,
        "next_step": next_step,
        "track_url": track_url,
    })


def attach_stage_metadata(docs):
    """Attaches live current office and 5-step progress metadata to each document."""
    doc_list = list(docs)
    for doc in doc_list:
        ensure_default_workflow_steps(doc.template)
        steps = list(doc.template.steps.select_related("office").all().order_by("step_order"))
        doc.total_steps = len(steps) or 5
        current_step = next((s for s in steps if s.step_order == doc.current_step_order), None)
        doc.current_office = current_step.office if current_step else None
        doc.stage_steps = steps
    return doc_list


@role_required(['personnel', 'admin'])
def office_queue_view(request):
    """Office Staff Dashboard: Strictly filters actionable documents and monitors SLA overdue alerts."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    is_admin = request.user.is_superuser or profile.role == "admin"
    now = timezone.now()

    active_statuses = ["Submitted", "Under Review", "For Signature"]
    all_active = DocumentRequest.objects.select_related("template", "student").filter(
        status__in=active_statuses
    ).order_by("-submitted_at")

    if is_admin:
        actionable_docs = attach_stage_metadata(all_active)
        history_qs = DocumentRequest.objects.select_related("template", "student").exclude(
            status__in=active_statuses
        ).order_by("-updated_at")
        history_docs = attach_stage_metadata(history_qs)
    else:
        actionable_docs = []
        if profile.office:
            for doc in all_active:
                ensure_default_workflow_steps(doc.template)
                current_step = doc.template.steps.filter(step_order=doc.current_step_order).first()
                if current_step and current_step.office_id == profile.office_id:
                    actionable_docs.append(doc)
                    # Check SLA & automatically notify staff if overdue
                    sla_days = doc.template.estimated_total_days if doc.template else 5
                    if (now - doc.submitted_at).days > sla_days:
                        overdue_title = f"SLA Overdue Alert: {doc.tracking_number} (Stage {doc.current_step_order})"
                        if not Notification.objects.filter(user=request.user, document=doc, title=overdue_title).exists():
                            Notification.objects.create(
                                user=request.user,
                                document=doc,
                                title=overdue_title,
                                message=f"'{doc.document_title}' has exceeded the {sla_days}-day processing period and requires urgent {profile.office.code} action."
                            )

            actionable_docs = attach_stage_metadata(actionable_docs)

            handled_ids = DocumentStageLog.objects.filter(
                office=profile.office
            ).values_list("document_id", flat=True).distinct()
            history_qs = DocumentRequest.objects.select_related("template", "student").filter(
                id__in=handled_ids
            ).exclude(
                id__in=[d.id for d in actionable_docs]
            ).order_by("-updated_at")
            history_docs = attach_stage_metadata(history_qs)
        else:
            history_docs = []

    return render(request, "documents/office_queue.html", {
        "actionable_docs": actionable_docs,
        "history_docs": history_docs,
        "pending_count": len(actionable_docs),
        "returned_count": sum(1 for d in history_docs if d.status == "Returned"),
        "completed_count": sum(1 for d in history_docs if d.status in ["Approved", "Released"]),
        "assigned_office": profile.office,
        "is_admin": is_admin,
    })


@role_required(['personnel', 'admin'])
def process_document_view(request, tracking_number):
    """Action Screen: Handles Approve, For Signature, and Return for Revision + records stage duration."""
    doc = get_object_or_404(DocumentRequest, tracking_number=tracking_number)
    steps = doc.template.steps.all().order_by("step_order")
    current_step = steps.filter(step_order=doc.current_step_order).first()
    next_step = steps.filter(step_order=doc.current_step_order + 1).first()

    profile, _ = Profile.objects.get_or_create(user=request.user)
    is_admin = request.user.is_superuser or profile.role == "admin"

    # Guard 1: Check if the document is awaiting office action
    if doc.status not in ["Submitted", "Under Review", "For Signature"]:
        return render(request, "403.html", {
            "current_role": profile.role,
            "error_title": "No Action Available",
            "error_message": f"Document {doc.tracking_number} is currently '{doc.status}' and cannot be processed right now.",
        }, status=403)

    # Guard 2: Verify office jurisdiction for personnel
    if not is_admin:
        if not profile.office or not current_step or current_step.office_id != profile.office_id:
            assigned_to = current_step.office.name if current_step else "another office"
            your_office = profile.office.name if profile.office else "Unassigned"
            return render(request, "403.html", {
                "current_role": profile.role,
                "error_title": "Not Assigned to Your Office",
                "error_message": f"This document is currently at Stage {doc.current_step_order} ({assigned_to}). Your assigned office is '{your_office}'.",
            }, status=403)

    if request.method == "POST":
        action = request.POST.get("action")
        remarks = request.POST.get("remarks", "").strip()
        target_office = current_step.office if current_step else steps.first().office
        processed_step_order = doc.current_step_order

        # Calculate exact hours spent in this stage
        now = timezone.now()
        last_log = doc.stage_logs.order_by("-entered_at").first()
        stage_start = last_log.entered_at if last_log else doc.submitted_at
        duration_hrs = max(0, int((now - stage_start).total_seconds() // 3600))

        if action == "approve":
            if next_step:
                doc.current_step_order += 1
                doc.status = "Under Review"
                action_text = f"Approved & Forwarded to {next_step.office.code}"
            else:
                doc.status = "Released"
                action_text = "Final Approval & Released"

            doc.save()

            DocumentStageLog.objects.create(
                document=doc,
                step_order=processed_step_order,
                office=target_office,
                actor=request.user,
                action_taken=action_text,
                remarks=remarks if remarks else "Approved without remarks.",
                entered_at=now,
                action_at=now,
                duration_hours=duration_hrs
            )
            Notification.objects.create(
                user=doc.student,
                document=doc,
                title=f"Stage Approved: {doc.tracking_number}",
                message=f"Update on '{doc.document_title}': {action_text}. Remarks: {remarks or 'None'}"
            )
            if next_step:
                notify_office_staff(
                    next_step.office,
                    doc,
                    f"Approval Needed: {doc.tracking_number}",
                    f"'{doc.document_title}' was approved by {target_office.code} and is now waiting at your office (Stage {doc.current_step_order})."
                )
            log_audit_event(request, "STAGE_APPROVED", f"{doc.tracking_number} - {action_text} ({duration_hrs}h)")

        elif action == "for_signature":
            doc.status = "For Signature"
            doc.save()

            DocumentStageLog.objects.create(
                document=doc,
                step_order=processed_step_order,
                office=target_office,
                actor=request.user,
                action_taken="For Signature",
                remarks=remarks if remarks else f"Evaluated by {target_office.code} and queued for physical signature.",
                entered_at=now,
                action_at=now,
                duration_hours=duration_hrs
            )
            Notification.objects.create(
                user=doc.student,
                document=doc,
                title=f"For Signature: {doc.tracking_number}",
                message=f"'{doc.document_title}' is now queued For Signature at {target_office.name}."
            )
            log_audit_event(request, "MARKED_FOR_SIGNATURE", f"{doc.tracking_number} marked For Signature at {target_office.code}")

        elif action == "return":
            doc.status = "Returned"
            doc.save()

            DocumentStageLog.objects.create(
                document=doc,
                step_order=processed_step_order,
                office=target_office,
                actor=request.user,
                action_taken="Returned for Revision",
                remarks=remarks if remarks else "Document returned: Additional requirements needed.",
                entered_at=now,
                action_at=now,
                duration_hours=duration_hrs
            )
            Notification.objects.create(
                user=doc.student,
                document=doc,
                title=f"Action Required: {doc.tracking_number} Returned",
                message=f"'{doc.document_title}' was returned by {target_office.name}. Reason: {remarks or 'Additional requirements needed.'}"
            )
            log_audit_event(request, "DOCUMENT_RETURNED", f"{doc.tracking_number} returned. Reason: {remarks}")

        return redirect("documents:track", tracking_number=doc.tracking_number)

    return render(request, "documents/process_document.html", {
        "document": doc,
        "current_step": current_step,
        "next_step": next_step,
    })


@role_required(['personnel', 'admin'])
def process_document_view(request, tracking_number):
    """Action Screen: Strictly enforces that only the active stage's office (or Admin) can process."""
    doc = get_object_or_404(DocumentRequest, tracking_number=tracking_number)
    steps = doc.template.steps.all().order_by("step_order")
    current_step = steps.filter(step_order=doc.current_step_order).first()
    next_step = steps.filter(step_order=doc.current_step_order + 1).first()

    profile, _ = Profile.objects.get_or_create(user=request.user)
    is_admin = request.user.is_superuser or profile.role == "admin"

    # Guard 1: Check if the document is actually awaiting office review
    if doc.status not in ["Submitted", "Under Review"]:
        return render(request, "403.html", {
            "current_role": profile.role,
            "error_title": "No Action Available",
            "error_message": f"Document {doc.tracking_number} is currently '{doc.status}' and cannot be processed right now.",
        }, status=403)

    # Guard 2: For personnel, verify the current stage belongs to THEIR assigned office
    if not is_admin:
        if not profile.office or not current_step or current_step.office_id != profile.office_id:
            assigned_to = current_step.office.name if current_step else "another office"
            your_office = profile.office.name if profile.office else "Unassigned"
            return render(request, "403.html", {
                "current_role": profile.role,
                "error_title": "Not Assigned to Your Office",
                "error_message": f"This document is currently at Stage {doc.current_step_order} ({assigned_to}). Your assigned office is '{your_office}'.",
            }, status=403)

    if request.method == "POST":
        action = request.POST.get("action")
        remarks = request.POST.get("remarks", "").strip()
        target_office = current_step.office if current_step else steps.first().office
        processed_step_order = doc.current_step_order

        if action == "approve":
            if next_step:
                doc.current_step_order += 1
                doc.status = "Under Review"
                action_text = f"Approved & Forwarded to {next_step.office.code}"
            else:
                doc.status = "Released"
                action_text = "Final Approval & Released"

            doc.save()

            DocumentStageLog.objects.create(
                document=doc,
                step_order=processed_step_order,
                office=target_office,
                actor=request.user,
                action_taken=action_text,
                remarks=remarks if remarks else "Approved without remarks.",
                entered_at=timezone.now()
            )
            Notification.objects.create(
                user=doc.student,
                document=doc,
                title=f"Stage Approved: {doc.tracking_number}",
                message=f"Update on '{doc.document_title}': {action_text}. Remarks: {remarks or 'None'}"
            )
            if next_step:
                notify_office_staff(
                    next_step.office,
                    doc,
                    f"Approval Needed: {doc.tracking_number}",
                    f"'{doc.document_title}' was approved by {target_office.code} and is now waiting at your office (Stage {doc.current_step_order})."
                )
            log_audit_event(request, "STAGE_APPROVED", f"{doc.tracking_number} - {action_text}")

        elif action == "return":
            doc.status = "Returned"
            doc.save()

            DocumentStageLog.objects.create(
                document=doc,
                step_order=processed_step_order,
                office=target_office,
                actor=request.user,
                action_taken="Returned for Revision",
                remarks=remarks if remarks else "Document returned: Additional requirements needed.",
                entered_at=timezone.now()
            )
            Notification.objects.create(
                user=doc.student,
                document=doc,
                title=f"Action Required: {doc.tracking_number} Returned",
                message=f"'{doc.document_title}' was returned by {target_office.name}. Reason: {remarks or 'Additional requirements needed.'}"
            )
            log_audit_event(request, "DOCUMENT_RETURNED", f"{doc.tracking_number} returned. Reason: {remarks}")

        return redirect("documents:track", tracking_number=doc.tracking_number)

    return render(request, "documents/process_document.html", {
        "document": doc,
        "current_step": current_step,
        "next_step": next_step,
    })


@role_required(['student', 'admin'])
def revise_document_view(request, tracking_number):
    doc = get_object_or_404(DocumentRequest, tracking_number=tracking_number, student=request.user)
    steps = doc.template.steps.all().order_by("step_order")
    current_step = steps.filter(step_order=doc.current_step_order).first()
    return_log = doc.stage_logs.filter(action_taken="Returned for Revision").order_by("-entered_at").first()

    if request.method == "POST":
        doc.document_title = request.POST.get("document_title", doc.document_title)
        doc.purpose = request.POST.get("purpose", doc.purpose)
        revision_note = request.POST.get("revision_note", "").strip()

        doc.status = "Under Review"
        doc.save()

        target_office = current_step.office if current_step else steps.first().office

        DocumentStageLog.objects.create(
            document=doc,
            step_order=doc.current_step_order,
            office=target_office,
            actor=request.user,
            action_taken="Resubmitted after Revision",
            remarks=revision_note if revision_note else "Student updated and resubmitted the document.",
            entered_at=timezone.now()
        )
        Notification.objects.create(
            user=request.user,
            document=doc,
            title=f"Document Resubmitted: {doc.tracking_number}",
            message=f"'{doc.document_title}' has been resubmitted to {target_office.name} for review."
        )
        notify_office_staff(
            target_office,
            doc,
            f"Resubmitted for Review: {doc.tracking_number}",
            f"{request.user.username} revised and resubmitted '{doc.document_title}'. Ready for {target_office.code} review."
        )
        log_audit_event(request, "DOCUMENT_RESUBMITTED", f"Revised and resubmitted {doc.tracking_number}")

        return redirect("documents:track", tracking_number=doc.tracking_number)

    return render(request, "documents/revise.html", {
        "document": doc,
        "current_step": current_step,
        "return_log": return_log,
    })


@login_required
def search_documents_view(request):
    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()

    results = DocumentRequest.objects.all().order_by("-submitted_at")

    if query:
        results = results.filter(
            Q(tracking_number__icontains=query) |
            Q(document_title__icontains=query) |
            Q(purpose__icontains=query) |
            Q(student__username__icontains=query)
        )

    if status_filter:
        results = results.filter(status=status_filter)

    return render(request, "documents/search.html", {
        "results": results,
        "query": query,
        "status_filter": status_filter,
        "result_count": results.count(),
    })

@login_required
def join_report_view(request):
    """
    IMPLEMENTATION 1: SQL JOIN using Django ORM select_related()
    Combines document_stage_logs, document_requests, offices, and auth_user.
    """
    stage_logs = DocumentStageLog.objects.select_related(
        'document',
        'office',
        'document__student'
    ).all().order_by('-entered_at')

    # Print generated SQL to terminal for verification (Step 17)
    print("\n--- GENERATED SQL (JOIN) ---")
    print(stage_logs.query)

    return render(request, "documents/join_report.html", {
        "stage_logs": stage_logs,
        "generated_sql": str(stage_logs.query),
    })

@login_required
def subquery_report_view(request):
    """
    IMPLEMENTATION 2: SQL SUBQUERY using Django ORM Subquery()
    Inner query: Retrieves student_ids from document_requests.
    Outer query: Filters auth_user records matching those IDs.
    """
    submitted_student_ids = DocumentRequest.objects.values('student_id')
    
    active_requesters = User.objects.filter(
        id__in=Subquery(submitted_student_ids)
    ).order_by('id')

    # Print generated SQL to terminal for verification (Step 17)
    print("\n--- GENERATED SQL (SUBQUERY) ---")
    print(active_requesters.query)

    return render(request, "documents/subquery_report.html", {
        "active_requesters": active_requesters,
        "generated_sql": str(active_requesters.query),
    })

@login_required
def scan_qr_view(request):
    """Renders the live webcam & image-upload QR Code Scanner."""
    error = request.GET.get("error")
    return render(request, "documents/scan_qr.html", {"error": error})


@login_required
def qr_resolve_view(request):
    """Decodes a scanned QR string/URL and routes the user smartly based on their role."""
    scanned_data = request.GET.get("code", "").strip()
    match = re.search(r"PT-\d{4}-\d+", scanned_data, re.IGNORECASE)

    if not match:
        return redirect(f"{reverse('documents:scan')}?error=Invalid+QR+code.+No+PaperTrail+tracking+ID+found.")

    tracking_num = match.group(0).upper()
    doc = DocumentRequest.objects.filter(tracking_number=tracking_num).first()

    if not doc:
        return redirect(f"{reverse('documents:scan')}?error=Document+{tracking_num}+not+found+in+database.")

    profile, _ = Profile.objects.get_or_create(user=request.user)
    is_admin = request.user.is_superuser or profile.role == "admin"

    # If Office Personnel or Admin and document is actively waiting at their office -> jump straight to Process Stage!
    if doc.status in ["Submitted", "Under Review", "For Signature"]:
        current_step = doc.template.steps.filter(step_order=doc.current_step_order).first()
        if is_admin or (profile.role == "personnel" and profile.office and current_step and current_step.office_id == profile.office_id):
            return redirect("documents:process", tracking_number=doc.tracking_number)

    return redirect("documents:track", tracking_number=doc.tracking_number)