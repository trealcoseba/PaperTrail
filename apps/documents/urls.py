from django.urls import path
from . import views

app_name = "documents"

urlpatterns = [
    path("new/", views.create_document_view, name="create"),
    path("track/<str:tracking_number>/", views.tracker_view, name="track"),
    path("queue/", views.office_queue_view, name="queue"),
    path("process/<str:tracking_number>/", views.process_document_view, name="process"),
    path("revise/<str:tracking_number>/", views.revise_document_view, name="revise"),
    path("search/", views.search_documents_view, name="search"),
    path("scan/", views.scan_qr_view, name="scan"),
    path("qr-resolve/", views.qr_resolve_view, name="qr_resolve"),
    path("join-report/", views.join_report_view, name="join_report"),
    path("subquery-report/", views.subquery_report_view, name="subquery_report"),
]