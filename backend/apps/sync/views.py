from django.db import IntegrityError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SyncOperation
from .serializers import SyncOperationInputSerializer, SyncOperationOutputSerializer


class SyncView(APIView):
    """Accepts a single operation or a list of operations idempotently."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        items = request.data if isinstance(request.data, list) else [request.data]
        results = []

        for item in items:
            serializer = SyncOperationInputSerializer(data=item)
            if not serializer.is_valid():
                results.append({"status": "error", "detail": serializer.errors})
                continue

            data = serializer.validated_data
            op_id = data["operation_id"]

            try:
                op, created = SyncOperation.objects.get_or_create(
                    operation_id=op_id,
                    defaults={
                        "user": request.user,
                        "device_id": data["device_id"],
                        "entity_type": data.get("entity_type", "DAILY_LOG"),
                        "entity_id": data.get("entity_id") or op_id,
                        "payload": data["payload"],
                        "client_created_at": data["client_created_at"],
                    },
                )
            except IntegrityError:
                op = SyncOperation.objects.get(operation_id=op_id)
                created = False

            if not created and op.user_id != request.user.id:
                results.append(
                    {
                        "operation_id": str(op_id),
                        "status": "error",
                        "detail": "Operation ID already exists for another user.",
                    }
                )
                continue

            results.append(
                {
                    "operation_id": str(op.operation_id),
                    "status": "created" if created else "duplicate_ignored",
                    "server_received_at": op.server_received_at.isoformat(),
                }
            )

        return Response({"results": results}, status=status.HTTP_200_OK)


class RecordListView(APIView):
    """Returns synced operations for the authenticated user ordered by server_received_at."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = SyncOperation.objects.filter(user=request.user).select_related("user")
        serializer = SyncOperationOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
