from django.contrib import admin

from .models import AuditLog, ContactMessage, SystemSetting

admin.site.register(AuditLog)
admin.site.register(SystemSetting)
admin.site.register(ContactMessage)
