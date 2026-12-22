import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import SyncOperation

User = get_user_model()


class SyncSecurityTests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username="user_a", password="password123")
        self.user_b = User.objects.create_user(username="user_b", password="password123")
        self.sync_url = reverse("sync")
        self.records_url = reverse("records")

    def _auth_header(self, user):
        token = str(AccessToken.for_user(user))
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def _make_op(self, operation_id=None, user_id=None):
        payload = {
            "operation_id": str(operation_id or uuid.uuid4()),
            "device_id": "dev-test-1",
            "entity_type": "DAILY_LOG",
            "payload": {"eggs": 42, "notes": "morning collection"},
            "client_created_at": timezone.now().isoformat(),
        }
        if user_id is not None:
            payload["user_id"] = user_id
        return payload

    def test_unauthenticated_requests_rejected(self):
        sync_res = self.client.post(self.sync_url, self._make_op(), format="json")
        records_res = self.client.get(self.records_url)

        self.assertEqual(sync_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(records_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_and_expired_tokens_rejected(self):
        # Invalid token
        invalid_headers = {"HTTP_AUTHORIZATION": "Bearer invalid.jwt.token"}
        res_invalid = self.client.get(self.records_url, **invalid_headers)
        self.assertEqual(res_invalid.status_code, status.HTTP_401_UNAUTHORIZED)

        # Expired token
        expired_token = AccessToken.for_user(self.user_a)
        expired_token.set_exp(lifetime=timedelta(seconds=-10))
        expired_headers = {"HTTP_AUTHORIZATION": f"Bearer {str(expired_token)}"}
        res_expired = self.client.post(
            self.sync_url, self._make_op(), format="json", **expired_headers
        )
        self.assertEqual(res_expired.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_sync_uses_request_user(self):
        op = self._make_op(user_id="spoofed_user_b")
        res = self.client.post(
            self.sync_url, op, format="json", **self._auth_header(self.user_a)
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"][0]["status"], "created")

        stored = SyncOperation.objects.get(operation_id=op["operation_id"])
        self.assertEqual(stored.user, self.user_a)

    def test_cross_user_data_isolation(self):
        op_a = self._make_op()
        op_b = self._make_op()

        self.client.post(
            self.sync_url, op_a, format="json", **self._auth_header(self.user_a)
        )
        self.client.post(
            self.sync_url, op_b, format="json", **self._auth_header(self.user_b)
        )

        res_a = self.client.get(self.records_url, **self._auth_header(self.user_a))
        res_b = self.client.get(self.records_url, **self._auth_header(self.user_b))

        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_a.data), 1)
        self.assertEqual(res_a.data[0]["operation_id"], op_a["operation_id"])
        self.assertEqual(res_a.data[0]["user_id"], self.user_a.username)

        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_b.data), 1)
        self.assertEqual(res_b.data[0]["operation_id"], op_b["operation_id"])
        self.assertEqual(res_b.data[0]["user_id"], self.user_b.username)

    def test_duplicate_operation_same_user_ignored(self):
        op = self._make_op()
        headers = self._auth_header(self.user_a)

        res1 = self.client.post(self.sync_url, op, format="json", **headers)
        res2 = self.client.post(self.sync_url, op, format="json", **headers)

        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(res1.data["results"][0]["status"], "created")
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data["results"][0]["status"], "duplicate_ignored")
        self.assertEqual(SyncOperation.objects.count(), 1)

    def test_duplicate_operation_different_user_rejected(self):
        op = self._make_op()

        res_a = self.client.post(
            self.sync_url, op, format="json", **self._auth_header(self.user_a)
        )
        res_b = self.client.post(
            self.sync_url, op, format="json", **self._auth_header(self.user_b)
        )

        self.assertEqual(res_a.status_code, status.HTTP_200_OK)
        self.assertEqual(res_a.data["results"][0]["status"], "created")

        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        self.assertEqual(res_b.data["results"][0]["status"], "error")
        self.assertNotIn("server_received_at", res_b.data["results"][0])

        stored = SyncOperation.objects.get(operation_id=op["operation_id"])
        self.assertEqual(stored.user, self.user_a)
