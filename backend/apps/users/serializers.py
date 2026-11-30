from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    """Read-only serializer for authenticated user profile details."""

    class Meta:
        model = User
        fields = ("id", "username", "phone_number", "role", "created_at")
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    """Validates and creates a new user account."""

    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
        style={"input_type": "password"},
    )
    phone_number = serializers.CharField(
        max_length=20,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    role = serializers.ChoiceField(
        choices=User.Role.choices,
        default=User.Role.FARMER,
        required=False,
    )

    class Meta:
        model = User
        fields = ("username", "password", "phone_number", "role")

    def validate_phone_number(self, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if User.objects.filter(phone_number=cleaned).exists():
            raise serializers.ValidationError("A user with this phone number already exists.")
        return cleaned

    def create(self, validated_data: dict) -> User:
        return User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
            phone_number=validated_data.get("phone_number"),
            role=validated_data.get("role", User.Role.FARMER),
        )
