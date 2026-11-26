from django.urls import path
from .views import SyncView, RecordsView

urlpatterns = [
    path("sync/", SyncView.as_view(), name="sync"),
    path("records/", RecordsView.as_view(), name="records"),
]
