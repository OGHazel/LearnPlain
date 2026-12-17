from django import forms
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .services import invitations

User = get_user_model()
admin.site.unregister(User)


class LearnerCreationForm(forms.ModelForm):
    """Neues Konto ohne Passwort: der Nutzer setzt es selbst über den Einladungslink."""

    send_invite = forms.BooleanField(label="Einladung per E-Mail senden", required=False, initial=True)

    class Meta:
        model = User
        fields = ("username", "email", "first_name")

    def clean(self):
        data = super().clean()
        if data.get("send_invite") and not data.get("email"):
            self.add_error("email", "Für die Einladung wird eine E-Mail-Adresse gebraucht.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_unusable_password()
        if commit:
            user.save()
        return user


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = LearnerCreationForm
    add_fieldsets = ((None, {"fields": ("username", "email", "first_name", "send_invite")}),)
    list_display = ("username", "email", "is_staff", "is_active", "passwort", "last_login")
    actions = ["einladen"]

    @admin.display(boolean=True, description="Passwort gesetzt")
    def passwort(self, obj):
        return obj.has_usable_password()

    def _invite(self, request, user):
        link = invitations.send_invite(user)
        if invitations.smtp_configured() and user.email:
            self.message_user(request, f"Link an {user.email} geschickt.")
        else:
            self.message_user(
                request,
                f"Kein SMTP eingerichtet. Link für {user.username} (7 Tage gültig): {link}",
                level=messages.WARNING,
            )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change and form.cleaned_data.get("send_invite"):
            self._invite(request, obj)

    @admin.action(description="Einladung / Passwort-Link per E-Mail senden")
    def einladen(self, request, queryset):
        for user in queryset:
            self._invite(request, user)
