from rest_framework import serializers


class UsageSerializer(serializers.Serializer):
    key_prefix = serializers.CharField()
    plan = serializers.CharField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    transactions_scored = serializers.IntegerField()
