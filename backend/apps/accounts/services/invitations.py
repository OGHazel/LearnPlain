"""Einladungen und Passwort-Links. Es gibt keine Selbstregistrierung:
Konten legt nur der Admin an (Admin-Oberfläche oder `manage.py create_learner`)."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import base36_to_int, urlsafe_base64_decode, urlsafe_base64_encode

User = get_user_model()

ADMIN_LINK_SECONDS = 60 * 60  # Links für Admin-Konten gelten nur 1 Stunde, normale 7 Tage


class AdminTokenGenerator(PasswordResetTokenGenerator):
    """Wie der normale Generator, aber eigenes Salz und nur eine Stunde gültig."""

    key_salt = "lernapp.accounts.admin-link"

    def check_token(self, user, token):
        if not super().check_token(user, token):
            return False
        try:
            ts = base36_to_int(token.split("-")[0])
        except ValueError:
            return False
        return self._num_seconds(self._now()) - ts <= ADMIN_LINK_SECONDS


admin_token_generator = AdminTokenGenerator()


def _is_admin(user) -> bool:
    return user.is_staff or user.is_superuser


def _generator(user):
    return admin_token_generator if _is_admin(user) else default_token_generator


def password_link(user) -> str:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = _generator(user).make_token(user)  # ungültig, sobald das Passwort gesetzt ist
    return f"{settings.APP_BASE_URL}/konto/passwort?uid={uid}&token={token}"


def send_invite(user) -> str:
    """Schickt den Link zum Passwortsetzen. Gibt den Link zurück (für die Anzeige ohne SMTP)."""
    link = password_link(user)
    neu = not user.has_usable_password()
    subject = "Einladung zur Spanisch-Lernapp" if neu else "Neues Passwort für die Spanisch-Lernapp"
    body = (
        f"¡Hola {user.first_name or user.username}!\n\n"
        + (
            "Für dich wurde ein Konto in der Spanisch-Lernapp angelegt.\n"
            if neu
            else "Für dein Konto wurde ein Link zum Zurücksetzen des Passworts erstellt.\n"
        )
        + f"Benutzername: {user.username}\n\n"
        f"Hier legst du dein Passwort fest (der Link gilt {'1 Stunde' if _is_admin(user) else '7 Tage'} und nur einmal):\n{link}\n\n"
        "¡Hasta pronto!"
    )
    if user.email:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email])
    return link


def user_from_token(uid: str, token: str):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        return None
    if not user.is_active or not _generator(user).check_token(user, token):
        return None
    return user


def smtp_configured() -> bool:
    return bool(settings.EMAIL_HOST)
