from django.urls import path

from .views import RecordListView, SyncView

urlpatterns = [
    path("sync/", SyncView.as_view(), name="sync"),
    path("records/", RecordListView.as_view(), name="records"),
]
