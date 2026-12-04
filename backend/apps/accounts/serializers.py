from rest_framework import serializers


class SignupSerializer(serializers.Serializer):
    username = serializers.CharField(required=False, allow_blank=True, max_length=100)
    password = serializers.CharField(
        required=False,
        allow_blank=True,
        trim_whitespace=False,
        max_length=1024,
        write_only=True,
    )

    def validate(self, attrs):
        username = attrs.get("username", "").strip()
        password = attrs.get("password", "")
        if not username or not password:
            raise serializers.ValidationError({"message": "Username and password are required."})
        if len(password) < 12:
            raise serializers.ValidationError({"message": "Use a password with at least 12 characters."})
        return {"username": username, "password": password}


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=False, allow_blank=True, max_length=100)
    password = serializers.CharField(
        required=False,
        allow_blank=True,
        trim_whitespace=False,
        max_length=1024,
        write_only=True,
    )

    def validate(self, attrs):
        username = attrs.get("username", "").strip()
        password = attrs.get("password", "")
        if not username or not password:
            raise serializers.ValidationError({"message": "Enter a valid username and password."})
        return {"username": username, "password": password}
