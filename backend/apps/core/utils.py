from .models import AuditLog


def client_ip(request):
    if request is None:
        return None
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    return (fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")) or None


def audit(request, action, target=None, user=None, **metadata):
    u = user or (getattr(request, "user", None) if request is not None else None)
    if u is not None and not getattr(u, "is_authenticated", False):
        u = None
    return AuditLog.objects.create(
        user=u, action=action,
        target_type=target.__class__.__name__ if target is not None else "",
        target_id=str(getattr(target, "pk", "") or "") if target is not None else "",
        metadata=metadata, ip_address=client_ip(request))
