import os
from django.core.management.base import BaseCommand, CommandError
from apps.accounts.models import User


class Command(BaseCommand):
    help = 'Creates or updates the single authorized Oakridge Academy Admin account from environment variables.'

    def handle(self, *args, **options):
        username = os.getenv('OAKRIDGE_ADMIN_USERNAME', '').strip()
        email = os.getenv('OAKRIDGE_ADMIN_EMAIL', '').strip().lower()
        password = os.getenv('OAKRIDGE_ADMIN_PASSWORD', '').strip()

        if not username or not email or not password:
            raise CommandError(
                'OAKRIDGE_ADMIN_USERNAME, OAKRIDGE_ADMIN_EMAIL, and OAKRIDGE_ADMIN_PASSWORD must be set in environment variables.'
            )

        # Deactivate any other unauthorized admin/superuser accounts without deleting teacher/student accounts
        User.objects.filter(role=User.Role.ADMIN).exclude(email__iexact=email).update(
            is_active=False, is_staff=False, is_superuser=False
        )

        admin_user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'username': username,
                'first_name': 'Oakridge',
                'last_name': 'Administrator',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
                'is_account_activated': True,
                'must_change_password': False,
            },
        )
        if not created:
            admin_user.username = username
            admin_user.role = User.Role.ADMIN
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.is_active = True
            admin_user.is_account_activated = True
            admin_user.must_change_password = False

        admin_user.set_password(password)
        admin_user.save()

        self.stdout.write(
            self.style.SUCCESS(f'Authorized Oakridge Admin account configured for {admin_user.email}.')
        )
