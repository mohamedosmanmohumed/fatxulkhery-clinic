#!/usr/bin/env python
import os
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'climanagement.settings')
django.setup()

from django.contrib.auth.models import User
from demo.models import UserProfile

print("Fixing email data for users with verified emails but no profile email...")

fixed_count = 0
for user in User.objects.all():
    try:
        profile = user.user_profile
        
        # Check if user has email in Django User model but not in UserProfile
        if user.email and not profile.email and profile.email_verified:
            print(f"Fixing user: {user.username}")
            print(f"  User email: {user.email}")
            print(f"  Profile email was: {profile.email}")
            print(f"  Email verified: {profile.email_verified}")
            
            # Copy the email from User model to UserProfile
            profile.email = user.email
            profile.save()
            
            print(f"  Profile email now: {profile.email}")
            print("  ---")
            fixed_count += 1
            
        elif user.email and not profile.email and not profile.email_verified:
            print(f"User {user.username} has email but not verified - not auto-fixing")
            
    except UserProfile.DoesNotExist:
        print(f"User {user.username} has no profile")

print(f"\nFixed {fixed_count} user(s)")

print("\nCurrent status:")
for user in User.objects.all():
    try:
        profile = user.user_profile
        print(f"  - {user.username}:")
        print(f"    User email: {user.email}")
        print(f"    Profile email: {profile.email}")
        print(f"    Email verified: {profile.email_verified}")
    except UserProfile.DoesNotExist:
        print(f"  - {user.username}: No profile")
