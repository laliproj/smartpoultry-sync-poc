from django.contrib.auth import get_user_model
from django.db import IntegrityError
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SyncOperation
from .serializers import SyncOperationInputSerializer, SyncOperationOutputSerializer

User = get_user_model()


class SyncView(APIView):
    """Accepts a single operation or a list of operations idempotently."""

    permission_classes = [AllowAny]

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

            if request.user and request.user.is_authenticated:
                user = request.user
            else:
                username = data.get("user_id") or "anonymous"
                user, _ = User.objects.get_or_create(username=username)

            try:
                op, created = SyncOperation.objects.get_or_create(
                    operation_id=op_id,
                    defaults={
                        "user": user,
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

            results.append(
                {
                    "operation_id": str(op.operation_id),
                    "status": "created" if created else "duplicate_ignored",
                    "server_received_at": op.server_received_at.isoformat(),
                }
            )

        return Response({"results": results}, status=status.HTTP_200_OK)


class RecordListView(APIView):
    """Returns synced operations ordered by authoritative server_received_at."""

    permission_classes = [AllowAny]

    def get(self, request):
        queryset = SyncOperation.objects.select_related("user").all()
        serializer = SyncOperationOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
