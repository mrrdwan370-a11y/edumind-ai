from rest_framework.exceptions import APIException


class PaymentError(APIException):
    status_code = 503
    default_code = "payment_unavailable"
    default_detail = "Payments are not available right now."


class PaymentProvider:
    name = "base"

    def is_configured(self):
        raise NotImplementedError

    def create_checkout(self, user, plan, payment, success_url, cancel_url):
        """Returns (external_id, checkout_url). The URL is hosted by the provider (or a dev stub)."""
        raise NotImplementedError
