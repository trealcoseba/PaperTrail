from django.urls import path
from .views import profile_view, user_management_view

app_name = "profile"

urlpatterns = [
    path("", profile_view, name="profile"),
    path("manage/", user_management_view, name="user_management"),
]