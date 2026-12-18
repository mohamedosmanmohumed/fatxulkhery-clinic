# Email Verification and Password Reset Setup Guide

## Overview
The system now uses the clinic's email configuration (Gmail + App Password) to send verification codes for:
1. Email verification when users update their email
2. Password reset functionality (only for verified emails)

## Configuration Requirements

### 1. Clinic Email Configuration
The developer must configure the clinic email settings through the Developer Dashboard:

1. Go to Developer Dashboard → Clinic Configuration
2. Enter:
   - **Email**: Your Gmail address (e.g., clinic@gmail.com)
   - **App Password**: Gmail App Password (not your regular password)

### 2. Gmail App Password Setup
To generate an App Password:

1. Go to Google Account settings: https://myaccount.google.com/security
2. Enable 2-Step Verification if not already enabled
3. Go to "App passwords" under Security
4. Create a new app password with name "Clinic Management"
5. Copy the 16-character password (use this in the clinic configuration)

## Functionality

### Email Verification Flow
1. User goes to Profile page and enters a new email
2. System generates a 6-digit verification code
3. Email is sent using clinic's Gmail configuration
4. User enters the code to verify the email
5. Once verified, the user's email is updated and marked as verified

### Password Reset Flow
1. User clicks "Forgot Password" on login page
2. User enters their email address
3. System checks:
   - User exists with this email
   - User's email is verified
4. If checks pass, system generates a 6-digit reset code
5. Email is sent using clinic's Gmail configuration
6. User enters the code and sets a new password
7. Password is reset successfully

## Security Features

1. **Email Verification Required**: Password reset only works for verified emails
2. **Code Expiration**: Verification/reset codes expire after 1 hour
3. **Single-Use Codes**: Each code can only be used once
4. **Rate Limiting**: Old codes are deleted when new ones are generated
5. **Strong Passwords**: Password reset requires minimum 8 characters

## Testing the Setup

### Test Email Configuration
To test if the email configuration works:

1. Configure clinic email in Developer Dashboard
2. Try updating your user profile email
3. Check if verification email is received
4. Enter the code to complete verification

### Test Password Reset
1. Ensure you have a verified email address
2. Click "Forgot Password" on login page
3. Enter your verified email
4. Check if reset email is received
5. Enter the code and set new password
6. Login with new password

## Troubleshooting

### Emails Not Sending
- Check clinic email configuration is correct
- Verify Gmail app password is valid
- Ensure Gmail account has 2-Step Verification enabled
- Check network connectivity
- Review Django logs for error messages

### Email Not Verified
- Ensure user's email is marked as verified in UserProfile
- Check EmailVerification records for the user
- Verify verification code hasn't expired

### Password Reset Not Working
- Confirm user's email is verified
- Check PasswordReset records exist for the user
- Verify reset code hasn't expired or been used
- Ensure password meets minimum requirements

## Files Modified/Created

### New Files:
- `demo/email_backend.py` - Custom email backend using clinic configuration
- `demo/email_utils.py` - Email utility functions
- `templates/forgot_password.html` - Forgot password page
- `templates/password_reset.html` - Password reset page

### Modified Files:
- `climanagement/settings.py` - Email configuration settings
- `demo/models.py` - Added PasswordReset model
- `demo/views.py` - Added forgot_password and reset_password views
- `demo/urls.py` - Added password reset URL routes
- `templates/login.html` - Added forgot password link
- `demo/forms.py` - No changes needed

## Database Migration
A migration was created to add the PasswordReset model:
- `demo/migrations/0028_passwordreset.py`

## Production Considerations

1. **Security**: Store app passwords securely, never commit to version control
2. **Rate Limiting**: Consider adding rate limiting for email sending
3. **Monitoring**: Monitor email delivery rates and failures
4. **Fallback**: Consider backup email providers if Gmail fails
5. **HTTPS**: Ensure the site uses HTTPS in production
6. **Email Templates**: Customize email templates for your clinic branding