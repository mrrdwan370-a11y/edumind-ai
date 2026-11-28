import json
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsSuperAdmin
from apps.core.utils import audit

from .models import Payment, Plan, Subscription
from .payments import PaymentError, get_payment_provider
from .payments.stripe import verify_webhook
from .serializers import PaymentSerializer, PlanSerializer, SubscriptionSerializer
from .services import get_plan, usage_summary

PERIOD = timedelta(days=30)


class PlanListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(PlanSerializer(Plan.objects.filter(is_public=True), many=True).data)


class MySubscriptionView(APIView):
    def get(self, request):
        plan = get_plan(request.user)
        sub = Subscription.objects.filter(user=request.user, plan=plan).order_by("-created_at").first()
        return Response({"plan": PlanSerializer(plan).data, "usage": usage_summary(request.user),
                         "subscription": SubscriptionSerializer(sub).data if sub else None,
                         "via_university": bool(sub is None and plan.code != "free")})


def _activate(payment):
    sub = payment.subscription
    now = timezone.now()
    sub.status, sub.current_period_start, sub.current_period_end = Subscription.Status.ACTIVE, now, now + PERIOD
    sub.provider = payment.provider
    sub.save()
    payment.status = Payment.Status.SUCCEEDED
    payment.save(update_fields=["status", "updated_at"])
    # Replace other live paid subscriptions of this user so only one plan applies.
    Subscription.objects.filter(user=sub.user, status="active").exclude(pk=sub.pk).update(status="canceled")


class CheckoutView(APIView):
    def post(self, request):
        plan = Plan.objects.filter(code=request.data.get("plan"), is_public=True).first()
        if not plan:
            raise ValidationError({"plan": "Unknown plan."})
        if plan.price_cents <= 0:
            raise ValidationError({"plan": f"The {plan.name} plan is not self-serve. Contact sales."})
        if get_plan(request.user).code == plan.code:
            raise ValidationError({"plan": "You are already on this plan."})
        provider = get_payment_provider()
        if not provider.is_configured():
            raise PaymentError("Payments are not configured. Set STRIPE_SECRET_KEY, or use PAYMENT_PROVIDER=mock for development.")
        base = request.data.get("return_url") or request.build_absolute_uri("/")[:-1]
        if not base.startswith(tuple(settings.CORS_ALLOWED_ORIGINS + [request.build_absolute_uri("/")[:-1]])):
            raise ValidationError({"return_url": "Not an allowed return address."})
        with transaction.atomic():
            sub = Subscription.objects.create(user=request.user, plan=plan, status=Subscription.Status.PENDING, provider=provider.name)
            payment = Payment.objects.create(subscription=sub, amount_cents=plan.price_cents, currency=plan.currency, provider=provider.name)
            ext, url = provider.create_checkout(request.user, plan, payment, f"{base}/billing/success", f"{base}/billing/cancel")
            payment.external_id, payment.checkout_url = ext, url
            payment.save(update_fields=["external_id", "checkout_url"])
        audit(request, "billing.checkout_started", payment, plan=plan.code)
        return Response({"payment": payment.id, "checkout_url": url, "provider": provider.name}, status=201)


class MockConfirmView(APIView):
    """Development only: completes a mock payment. 404 for any other provider."""

    def post(self, request, pk):
        if settings.PAYMENT_PROVIDER != "mock":
            return Response(status=404)
        payment = Payment.objects.filter(pk=pk, subscription__user=request.user, provider="mock", status="pending").first()
        if not payment:
            return Response(status=404)
        if request.data.get("outcome") == "fail":
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status", "updated_at"])
            payment.subscription.status = Subscription.Status.CANCELED
            payment.subscription.save()
            return Response({"status": "failed"})
        _activate(payment)
        audit(request, "billing.payment_succeeded", payment, provider="mock")
        return Response({"status": "succeeded", "plan": payment.subscription.plan.code})


class StripeWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        if not verify_webhook(request.body, request.META.get("HTTP_STRIPE_SIGNATURE", ""), settings.STRIPE_WEBHOOK_SECRET):
            return Response({"detail": "Invalid signature."}, status=400)
        event = json.loads(request.body)
        if event.get("type") == "checkout.session.completed":
            obj = event["data"]["object"]
            payment = Payment.objects.filter(pk=obj.get("client_reference_id"), provider="stripe", external_id=obj.get("id")).first()
            if payment and payment.status == Payment.Status.PENDING and obj.get("payment_status") == "paid":
                _activate(payment)
                audit(None, "billing.payment_succeeded", payment, user=payment.subscription.user, provider="stripe")
        return Response({"received": True})


class CancelView(APIView):
    def post(self, request):
        sub = Subscription.objects.filter(user=request.user, status="active").exclude(plan__code="free").order_by("-created_at").first()
        if not sub:
            raise ValidationError({"detail": "No paid subscription to cancel."})
        sub.status = Subscription.Status.CANCELED  # access continues until current_period_end
        sub.save()
        audit(request, "billing.canceled", sub)
        return Response(SubscriptionSerializer(sub).data)


class MyPaymentsView(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = PaymentSerializer

    def get_queryset(self):
        return Payment.objects.filter(subscription__user=self.request.user).select_related("subscription__plan").order_by("-created_at")


class AdminPlanViewSet(viewsets.ModelViewSet):
    queryset = Plan.objects.all()
    serializer_class = PlanSerializer
    permission_classes = [IsSuperAdmin]

    def perform_update(self, ser):
        audit(self.request, "plan.updated", ser.save())


class AdminSubscriptionViewSet(viewsets.ModelViewSet):
    """Super admin assigns plans (e.g. University / Enterprise contracts) without a card checkout."""
    queryset = Subscription.objects.select_related("plan", "user", "university").order_by("-created_at")
    serializer_class = SubscriptionSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["status", "plan", "university", "user"]

    def perform_create(self, ser):
        now = timezone.now()
        obj = ser.save(provider="manual", current_period_start=ser.validated_data.get("current_period_start") or now,
                       current_period_end=ser.validated_data.get("current_period_end") or now + timedelta(days=365))
        audit(self.request, "subscription.assigned", obj, plan=obj.plan.code)

    def perform_update(self, ser):
        audit(self.request, "subscription.updated", ser.save())


class AdminPaymentViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Payment.objects.select_related("subscription__plan").order_by("-created_at")
    serializer_class = PaymentSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["status", "provider"]
