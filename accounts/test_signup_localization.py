from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation
from captcha.models import CaptchaStore
from accounts.terms import TERMS_VERSION


@override_settings(
    SITE_ID=1,
    ACCOUNT_EMAIL_VERIFICATION="optional",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    SOCIALACCOUNT_PROVIDERS={"google": {"APP": {"client_id": "test-id", "secret": "test-secret", "key": ""}}},
)
class SignupLocalizationTests(TestCase):
    def setUp(self):
        Site.objects.update_or_create(id=1, defaults={"domain": "testserver", "name": "Peyvand"})
        self.url = reverse("account_signup")

    def payload(self, password, confirm=None, invalid_captcha=False):
        key = CaptchaStore.generate_key()
        captcha = CaptchaStore.objects.get(hashkey=key)
        return {
            "username": "localizedsignup", "email": "localized@test.com",
            "password1": password, "password2": password if confirm is None else confirm,
            "accept_terms": "on", "terms_version": TERMS_VERSION,
            "captcha_0": key, "captcha_1": "wrong-answer" if invalid_captcha else captcha.response,
        }

    def test_actual_signup_page_localizes_help(self):
        previous_language = translation.get_language()
        response = self.client.get(self.url)
        self.assertContains(response, "گذرواژه شما نمی‌تواند شبیه سایر اطلاعات شخصی شما باشد.")
        self.assertContains(response, "حداقل از 8 حرف")
        self.assertContains(response, "کد امنیتی")
        self.assertNotContains(response, "Your password")
        self.assertEqual(translation.get_language(), previous_language)

    def test_password_validation_and_captcha_in_persian(self):
        for password, confirm, invalid_captcha, expected in (
            ("a", None, False, "حداقل"),
            ("password", None, False, "بسیار رایج"),
            ("826019382602", None, False, "عدد"),
            ("localizedsignup", None, False, "شبیه"),
            ("UniqueLongPassword!654", "not-the-same", False, "یکسان"),
            ("UniqueLongPassword!654", None, True, "کد امنیتی واردشده صحیح نیست."),
        ):
            with self.subTest(password=password, captcha=invalid_captcha):
                response = self.client.post(self.url, self.payload(password, confirm, invalid_captcha))
                self.assertContains(response, expected)
                self.assertFalse(get_user_model().objects.filter(username="localizedsignup").exists())
                with translation.override("fa"):
                    errors = response.context['form'].errors
                    self.assertTrue(errors)
                    for field_errors in errors.values():
                        for error in field_errors:
                            self.assertNotRegex(str(error), r"[A-Za-z]{2,}")

    def test_valid_signup_still_creates_user_with_password(self):
        password = "UniqueLongPassword!654"
        response = self.client.post(self.url, self.payload(password))
        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username="localizedsignup")
        self.assertTrue(user.check_password(password))
        self.assertEqual(user.email, "localized@test.com")

        self.assertEqual(user.profile.terms_accepted_version, TERMS_VERSION)
        self.assertIsNotNone(user.profile.terms_accepted_at)

    def test_signup_requires_explicit_terms_acceptance(self):
        payload = self.payload("UniqueLongPassword!654")
        payload.pop("accept_terms")
        response = self.client.post(self.url, payload)
        self.assertContains(response, "پذیرش قوانین و مقررات الزامی است.")
        self.assertFalse(get_user_model().objects.filter(username="localizedsignup").exists())

    def test_stale_terms_version_rejected(self):
        payload = self.payload("UniqueLongPassword!654")
        payload["terms_version"] = "old-version"
        response = self.client.post(self.url, payload)
        self.assertContains(response, "نسخهٔ قوانین تغییر کرده است.")
        self.assertFalse(get_user_model().objects.filter(username="localizedsignup").exists())
