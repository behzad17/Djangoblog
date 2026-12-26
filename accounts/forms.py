from allauth.account.forms import ResetPasswordForm, SignupForm
from captcha.fields import CaptchaField
from django.utils import translation


class CaptchaSignupForm(SignupForm):
    """
    Custom signup form that adds a CAPTCHA to reduce bot signups.
    """

    captcha = CaptchaField(
        label="کد امنیتی",
        error_messages={
            "required": "وارد کردن کد امنیتی الزامی است.",
            "invalid": "کد امنیتی واردشده صحیح نیست.",
            "incomplete": "کد امنیتی را کامل وارد کنید.",
        },
    )

    def __init__(self, *args, **kwargs):
        # Allauth builds the password validator help HTML eagerly at init time.
        # Scope the locale to this form instead of changing the entire website.
        with translation.override("fa"):
            super().__init__(*args, **kwargs)

    def full_clean(self):
        # Keep the original account/password/CAPTCHA validation and error codes.
        # Eager translations (including password validators) need this scope.
        with translation.override("fa"):
            super().full_clean()

    def save(self, request):
        user = super().save(request)
        return user


class PeyvandResetPasswordForm(ResetPasswordForm):
    """
    Password reset form that suppresses emails for unknown addresses while
    preserving enumeration-safe UX (same success redirect either way).
    """

    def save(self, request, **kwargs):
        email = self.cleaned_data["email"]
        if self.users:
            self._send_password_reset_mail(
                request, email, self.users, **kwargs
            )
        return email
