from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.db import transaction

class Command(BaseCommand):
    help = 'Remove all users except specified usernames (mohamed and shiine)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show which users would be deleted without actually deleting them',
        )
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Confirm deletion of users (required for actual deletion)',
        )

    def handle(self, *args, **options):
        # Usernames to keep
        usernames_to_keep = ['mohamed', 'shiine']
        
        # Get all users except the ones to keep
        users_to_delete = User.objects.exclude(username__in=usernames_to_keep)
        
        # Count users
        total_users = User.objects.count()
        users_to_keep_count = User.objects.filter(username__in=usernames_to_keep).count()
        users_to_delete_count = users_to_delete.count()
        
        self.stdout.write(
            self.style.SUCCESS(f'Total users in database: {total_users}')
        )
        self.stdout.write(
            self.style.SUCCESS(f'Users to keep: {users_to_keep_count} ({", ".join(usernames_to_keep)})')
        )
        self.stdout.write(
            self.style.WARNING(f'Users to delete: {users_to_delete_count}')
        )
        
        if users_to_delete_count == 0:
            self.stdout.write(
                self.style.SUCCESS('No users to delete. All specified users already exist.')
            )
            return
        
        # Show users that would be deleted
        self.stdout.write('\nUsers that would be deleted:')
        for user in users_to_delete:
            user_info = f"  - {user.username} (ID: {user.id}, Email: {user.email or 'N/A'})"
            self.stdout.write(self.style.WARNING(user_info))
        
        if options['dry_run']:
            self.stdout.write(
                self.style.SUCCESS('\nDRY RUN: No users were actually deleted.')
            )
            return
        
        # Ask for confirmation unless --confirm flag is used
        if not options['confirm']:
            self.stdout.write(
                self.style.ERROR('\nWARNING: This will permanently delete these users!')
            )
            self.stdout.write(
                self.style.ERROR('To proceed, run with --confirm flag')
            )
            return
        
        # Confirm deletion
        confirm_msg = f'\nAre you sure you want to delete {users_to_delete_count} users? [yes/N]: '
        confirm = input(confirm_msg)
        
        if confirm.lower() != 'yes':
            self.stdout.write(self.style.ERROR('Operation cancelled.'))
            return
        
        # Perform deletion
        try:
            with transaction.atomic():
                deleted_count, _ = users_to_delete.delete()
                self.stdout.write(
                    self.style.SUCCESS(f'\nSuccessfully deleted {deleted_count} users.')
                )
                self.stdout.write(
                    self.style.SUCCESS(f'Kept users: {", ".join(usernames_to_keep)}')
                )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error deleting users: {str(e)}')
            )
