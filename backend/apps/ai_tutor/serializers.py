from rest_framework import serializers

from .models import AIConversation, AIMessage, AIUsageLog


class AIMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIMessage
        fields = ["id", "role", "content", "citations", "created_at"]


class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIConversation
        fields = ["id", "title", "subject", "topic", "course", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]


class ConversationDetailSerializer(ConversationSerializer):
    messages = AIMessageSerializer(many=True, read_only=True)

    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + ["messages"]


class MessageInSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=4000, trim_whitespace=True)


class UsageLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default=None)

    class Meta:
        model = AIUsageLog
        fields = ["id", "user_email", "feature", "provider", "model", "prompt_tokens", "completion_tokens",
                  "latency_ms", "success", "error", "created_at"]
