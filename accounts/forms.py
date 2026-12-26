from allauth.account.forms import ResetPasswordForm, SignupForm
from allauth.socialaccount.forms import SignupForm as SocialSignupForm
from captcha.fields import CaptchaField
from django import forms
from django.db import transaction
from django.utils import translation

from .terms import TERMS_VERSION, record_terms_acceptance


def acceptance_field():
    return forms.BooleanField(
        required=True,
        label="قوانین و مقررات استفاده از پیوند را مطالعه کرده‌ام و می‌پذیرم.",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
        error_messages={"required": "پذیرش قوانین و مقررات الزامی است."},
    )


def version_field():
    return forms.CharField(
        required=True,
        initial=TERMS_VERSION,
        widget=forms.HiddenInput,
        error_messages={"required": "لطفاً صفحه را تازه‌سازی کنید و دوباره قوانین را بپذیرید."},
    )


class TermsVersionMixin:
    def clean_terms_version(self):
        if self.cleaned_data["terms_version"] != TERMS_VERSION:
            raise forms.ValidationError(
                "نسخهٔ قوانین تغییر کرده است. لطفاً صفحه را تازه‌سازی کنید و دوباره قوانین را بپذیرید."
            )
        return TERMS_VERSION


class TermsAcceptanceForm(TermsVersionMixin, forms.Form):
    accept_terms = acceptance_field()
    terms_version = version_field()


class RecordSignupTermsMixin(TermsVersionMixin):
    @transaction.atomic
    def save(self, request):
        if not self.cleaned_data.get("accept_terms") or self.cleaned_data.get("terms_version") != TERMS_VERSION:
            raise ValueError("Current terms acceptance is required before signup")
        user = super().save(request)
        record_terms_acceptance(user)
        return user


class CaptchaSignupForm(RecordSignupTermsMixin, SignupForm):
    """
    Custom signup form that adds a CAPTCHA to reduce bot signups.
    """

    accept_terms = acceptance_field()
    terms_version = version_field()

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

class PeyvandSocialSignupForm(RecordSignupTermsMixin, SocialSignupForm):
    """Require the same explicit acceptance for new social accounts."""
    accept_terms = acceptance_field()
    terms_version = version_field()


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
