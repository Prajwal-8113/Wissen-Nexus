from rest_framework import serializers

from .services.datasource_service import validate_datasource_payload


class DataSourcePayloadSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    provider = serializers.CharField(required=False, allow_blank=True, max_length=100)
    endpoint = serializers.CharField(required=False, allow_blank=True, max_length=500)
    secrets = serializers.DictField(required=False)
    cato = serializers.DictField(required=False)

    def validate(self, attrs):
        try:
            attrs["validated_payload"] = validate_datasource_payload(
                self.initial_data,
                self.context["user_id"],
            )
        except (ValueError, TypeError, AttributeError) as error:
            message = str(error) or "Invalid data source request."
            raise serializers.ValidationError({"message": message}) from error
        return attrs
