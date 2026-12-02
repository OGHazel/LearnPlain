"""Einladungen und Passwort-Links. Es gibt keine Selbstregistrierung:
Konten legt nur der Admin an (Admin-Oberfläche oder `manage.py create_learner`)."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

User = get_user_model()


def password_link(user) -> str:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)   # ungültig, sobald das Passwort gesetzt ist
    return f"{settings.APP_BASE_URL}/konto/passwort?uid={uid}&token={token}"


def send_invite(user) -> str:
    """Schickt den Link zum Passwortsetzen. Gibt den Link zurück (für die Anzeige ohne SMTP)."""
    link = password_link(user)
    neu = not user.has_usable_password()
    subject = "Einladung zur Spanisch-Lernapp" if neu else "Neues Passwort für die Spanisch-Lernapp"
    body = (f"¡Hola {user.first_name or user.username}!\n\n"
            + ("Für dich wurde ein Konto in der Spanisch-Lernapp angelegt.\n" if neu
               else "Für dein Konto wurde ein Link zum Zurücksetzen des Passworts erstellt.\n")
            + f"Benutzername: {user.username}\n\n"
            f"Hier legst du dein Passwort fest (der Link gilt 7 Tage und nur einmal):\n{link}\n\n"
            "¡Hasta pronto!")
    if user.email:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email])
    return link


def user_from_token(uid: str, token: str):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        return None
    if not user.is_active or not default_token_generator.check_token(user, token):
        return None
    return user


def smtp_configured() -> bool:
    return bool(settings.EMAIL_HOST)
