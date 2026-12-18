"""
Custom email backend that dynamically loads email configuration from Clinic model.
This allows the developer to configure email settings through the admin interface.
"""
from django.core.mail.backends.smtp import EmailBackend
from django.conf import settings
from .models import Clinic


class ClinicEmailBackend(EmailBackend):
    """
    Custom email backend that uses Clinic model for email configuration.
    Falls back to settings if clinic configuration is not available.
    """
    
    def __init__(self, *args, **kwargs):
        # Get clinic configuration
        try:
            clinic = Clinic.objects.first()
            if clinic and clinic.email and clinic.app_password:
                # Use clinic configuration
                self.host = settings.EMAIL_HOST
                self.port = settings.EMAIL_PORT
                self.username = clinic.email
                self.password = clinic.app_password
                self.use_tls = settings.EMAIL_USE_TLS
                self.timeout = getattr(settings, 'EMAIL_TIMEOUT', 30)
            else:
                # Fall back to settings (should have EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)
                self.host = settings.EMAIL_HOST
                self.port = settings.EMAIL_PORT
                self.username = getattr(settings, 'EMAIL_HOST_USER', None)
                self.password = getattr(settings, 'EMAIL_HOST_PASSWORD', None)
                self.use_tls = settings.EMAIL_USE_TLS
                self.timeout = getattr(settings, 'EMAIL_TIMEOUT', 30)
        except Exception:
            # If there's any error, fall back to settings
            self.host = settings.EMAIL_HOST
            self.port = settings.EMAIL_PORT
            self.username = getattr(settings, 'EMAIL_HOST_USER', None)
            self.password = getattr(settings, 'EMAIL_HOST_PASSWORD', None)
            self.use_tls = settings.EMAIL_USE_TLS
            self.timeout = getattr(settings, 'EMAIL_TIMEOUT', 30)
        
        super().__init__(*args, **kwargs)
        
        # Override the connection settings with our dynamic values
        self.host = self.host
        self.port = self.port
        self.username = self.username
        self.password = self.password
        self.use_tls = self.use_tls
        self.timeout = self.timeout