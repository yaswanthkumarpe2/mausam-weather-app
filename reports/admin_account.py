"""Creates the admin account from environment variables.

Render's free plan has no command line, so `createsuperuser` can't be run there.
Instead, set these on the server and the account is made (or its password updated)
every time `migrate` runs, which the start command does on each deploy:

    DJANGO_SUPERUSER_USERNAME   the login name
    DJANGO_SUPERUSER_PASSWORD   the password (Django's password rules apply)
    DJANGO_SUPERUSER_EMAIL      optional

With either of the first two missing, nothing happens.
"""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


def ensure_admin_account(environ=os.environ, log=print):
    username = environ.get('DJANGO_SUPERUSER_USERNAME', '').strip()
    password = environ.get('DJANGO_SUPERUSER_PASSWORD', '')
    if not username or not password:
        return None

    User = get_user_model()
    user = User.objects.filter(username=username).first() or User(username=username)
    try:
        validate_password(password, user)
    except ValidationError as problem:
        # A weak password must not stop the site from starting, so only warn.
        log(f'Admin account not set up: {" ".join(problem.messages)}')
        return None

    created = user.pk is None
    user.email = environ.get('DJANGO_SUPERUSER_EMAIL', user.email or '').strip()
    user.is_staff = True
    user.is_superuser = True
    user.is_active = True
    user.set_password(password)
    user.save()
    log(f'Admin account "{username}" {"created" if created else "updated"}.')
    return user
