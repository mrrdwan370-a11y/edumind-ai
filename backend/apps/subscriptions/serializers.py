from rest_framework import serializers

from .models import Payment, Plan, Subscription


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["id", "code", "name", "description", "price_cents", "currency", "interval", "ai_messages_per_month",
                  "quizzes_per_month", "documents_max", "features", "is_public", "sort_order"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True, default=None)
    university_name = serializers.CharField(source="university.name", read_only=True, default=None)

    class Meta:
        model = Subscription
        fields = ["id", "user", "user_email", "university", "university_name", "plan", "plan_code", "status",
                  "current_period_start", "current_period_end", "provider", "created_at"]

    def validate(self, a):
        if not a.get("user") and not a.get("university") and not self.instance:
            raise serializers.ValidationError("Provide a user or a university.")
        return a


class PaymentSerializer(serializers.ModelSerializer):
    plan = serializers.CharField(source="subscription.plan.code", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "plan", "amount_cents", "currency", "status", "provider", "created_at"]
