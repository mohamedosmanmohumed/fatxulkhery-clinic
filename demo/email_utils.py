"""
Email utility functions for sending emails using clinic configuration.
"""
from django.core.mail import send_mail
from django.conf import settings
from .models import Clinic
import logging

logger = logging.getLogger(__name__)


def get_clinic_email_config():
    """
    Get email configuration from Clinic model.
    Returns tuple of (email, app_password) or (None, None) if not configured.
    """
    try:
        clinic = Clinic.objects.first()
        if clinic and clinic.email and clinic.app_password:
            return clinic.email, clinic.app_password
    except Exception as e:
        logger.error(f"Error getting clinic email config: {e}")
    return None, None


def send_verification_email(email, verification_code):
    """
    Send a verification email with the 6-digit code.
    Returns True if successful, False otherwise.
    """
    try:
        clinic_email, app_password = get_clinic_email_config()
        
        if not clinic_email or not app_password:
            logger.error("Clinic email not configured")
            return False
        
        # Configure email settings dynamically
        from django.core.mail import get_connection
        
        connection = get_connection(
            backend=settings.EMAIL_BACKEND,
            host=settings.EMAIL_HOST,
            port=settings.EMAIL_PORT,
            username=clinic_email,
            password=app_password,
            use_tls=settings.EMAIL_USE_TLS,
            timeout=settings.EMAIL_TIMEOUT
        )
        
        subject = 'Email Verification Code'
        message = f'Your verification code is: {verification_code}\n\nThis code will expire in 1 hour.'
        from_email = clinic_email
        recipient_list = [email]
        
        send_mail(
            subject,
            message,
            from_email,
            recipient_list,
            connection=connection,
            fail_silently=False
        )
        
        logger.info(f"Verification email sent to {email}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send verification email to {email}: {e}")
        return False


def send_password_reset_email(email, reset_code):
    """
    Send a password reset email with the 6-digit code.
    Returns True if successful, False otherwise.
    """
    try:
        clinic_email, app_password = get_clinic_email_config()
        
        if not clinic_email or not app_password:
            logger.error("Clinic email not configured")
            return False
        
        # Configure email settings dynamically
        from django.core.mail import get_connection
        
        connection = get_connection(
            backend=settings.EMAIL_BACKEND,
            host=settings.EMAIL_HOST,
            port=settings.EMAIL_PORT,
            username=clinic_email,
            password=app_password,
            use_tls=settings.EMAIL_USE_TLS,
            timeout=settings.EMAIL_TIMEOUT
        )
        
        subject = 'Password Reset Code'
        message = f'Your password reset code is: {reset_code}\n\nThis code will expire in 1 hour.\n\nIf you did not request this code, please ignore this email.'
        from_email = clinic_email
        recipient_list = [email]
        
        send_mail(
            subject,
            message,
            from_email,
            recipient_list,
            connection=connection,
            fail_silently=False
        )
        
        logger.info(f"Password reset email sent to {email}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send password reset email to {email}: {e}")
        return False