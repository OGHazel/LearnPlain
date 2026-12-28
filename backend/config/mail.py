"""Mailversand für settings.MAILERS: SMTP, wenn ein Server eingetragen ist, sonst ins Log."""


def mailers(host: str, port: int, user: str, password: str, *, tls: bool, ssl: bool) -> dict:
    if not host:  # der Admin sieht Einladungslinks dann direkt in der Oberfläche
        return {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}
    options = {
        "host": host,
        "port": port,
        "username": user,
        "password": password,
        "use_tls": tls,
        "use_ssl": ssl,
        "timeout": 15,
    }
    return {"default": {"BACKEND": "django.core.mail.backends.smtp.EmailBackend", "OPTIONS": options}}
