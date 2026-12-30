from django.urls import path

from accounts.views.resume_view import OwnerResumeDownloadView, ResumeDownloadView

app_name = "accounts"

urlpatterns = [
    path("resume/download/", OwnerResumeDownloadView.as_view(), name="owner-resume-download"),
    path(
        "resume/<str:email>/download/",
        ResumeDownloadView.as_view(),
        name="resume-download",
    ),
]
