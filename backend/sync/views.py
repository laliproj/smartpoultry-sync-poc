from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import SyncRecord
from .serializers import SyncRecordSerializer


def _process_one(record_data: dict) -> dict:
    """
    Insert a single record if its operation_id is new.
    Returns a result dict describing what happened.
    """
    op_id = record_data.get("operation_id")
    if not op_id:
        return {"status": "error", "detail": "operation_id is required"}

    existing = SyncRecord.objects.filter(operation_id=op_id).first()
    if existing:
        # Idempotency: duplicate – return the already-persisted timestamp.
        return {
            "status": "duplicate_ignored",
            "operation_id": str(existing.operation_id),
            "server_received_at": existing.server_received_at.isoformat(),
        }

    serializer = SyncRecordSerializer(data=record_data)
    if serializer.is_valid():
        instance = serializer.save()
        return {
            "status": "created",
            "operation_id": str(instance.operation_id),
            "server_received_at": instance.server_received_at.isoformat(),
        }

    return {"status": "error", "detail": serializer.errors}


class SyncView(APIView):
    """
    POST /api/sync/
    Accepts a single record object OR a list of records for batch sync.
    Always returns 200 so the client can inspect per-record statuses.
    """

    def post(self, request):
        data = request.data
        if isinstance(data, list):
            results = [_process_one(item) for item in data]
        else:
            results = [_process_one(data)]

        # 200 for all cases – the client reads per-item status.
        return Response({"results": results}, status=status.HTTP_200_OK)


class RecordsView(APIView):
    """
    GET /api/records/
    Returns all synced records ordered by server_received_at descending.
    """

    def get(self, request):
        records = SyncRecord.objects.all()  # already ordered by Meta.ordering
        serializer = SyncRecordSerializer(records, many=True)
        return Response(serializer.data)
