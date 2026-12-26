from unittest.mock import patch

from allauth.socialaccount.forms import SignupForm as SocialSignupForm
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.forms import PeyvandSocialSignupForm
from accounts.terms import TERMS_VERSION, record_terms_acceptance
from blog.models import UserProfile


class TermsAcceptanceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="existingtermsuser", email="existingterms@example.com",
            password="UniqueLongPassword!654",
        )

    def test_existing_users_have_no_fabricated_acceptance(self):
        self.assertEqual(self.user.profile.terms_accepted_version, "")
        self.assertIsNone(self.user.profile.terms_accepted_at)

    def test_new_google_signup_cannot_bypass_terms_form(self):
        self.assertFalse(settings.SOCIALACCOUNT_AUTO_SIGNUP)
        self.assertEqual(settings.SOCIALACCOUNT_FORMS["signup"], "accounts.forms.PeyvandSocialSignupForm")

    def social_form(self, accepted):
        sociallogin = SocialLogin(
            user=get_user_model()(username="newsocialterms", email="newsocialterms@example.com"),
            account=SocialAccount(provider="google", uid="test-google-terms"),
        )
        data = {
            "username": "newsocialterms", "email": "newsocialterms@example.com",
            "terms_version": TERMS_VERSION,
        }
        if accepted:
            data["accept_terms"] = "on"
        return PeyvandSocialSignupForm(data=data, sociallogin=sociallogin)

    def test_social_signup_requires_acceptance(self):
        form = self.social_form(False)
        self.assertFalse(form.is_valid())
        self.assertIn("accept_terms", form.errors)

    def test_social_signup_save_records_acceptance(self):
        form = self.social_form(True)
        self.assertTrue(form.is_valid(), form.errors)
        user = get_user_model().objects.create_user(
            username="savedgoogleterms", email="savedgoogleterms@example.com",
        )
        with patch.object(SocialSignupForm, "save", return_value=user):
            self.assertEqual(form.save(RequestFactory().post("/")), user)
        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.terms_accepted_version, TERMS_VERSION)
        self.assertIsNotNone(profile.terms_accepted_at)

    def test_setup_does_not_repeat_terms_for_newly_registered_user(self):
        record_terms_acceptance(self.user)
        UserProfile.objects.filter(user=self.user).update(is_site_verified=False)
        self.client.force_login(self.user)
        url = reverse("complete_setup")
        timestamp = UserProfile.objects.get(user=self.user).terms_accepted_at
        self.assertNotContains(self.client.get(url), 'name="accept_terms"')
        self.assertRedirects(self.client.post(url), reverse("home"), fetch_redirect_response=False)
        profile = UserProfile.objects.get(user=self.user)
        self.assertTrue(profile.is_site_verified)
        self.assertEqual(profile.terms_accepted_at, timestamp)

    def test_unverified_legacy_user_accepts_terms_during_setup(self):
        UserProfile.objects.filter(user=self.user).update(is_site_verified=False)
        self.client.force_login(self.user)
        url = reverse("complete_setup")
        self.assertContains(self.client.post(url, {"terms_version": TERMS_VERSION}), "پذیرش قوانین")
        self.assertFalse(UserProfile.objects.get(user=self.user).is_site_verified)
        response = self.client.post(url, {"accept_terms": "on", "terms_version": TERMS_VERSION})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        profile = UserProfile.objects.get(user=self.user)
        self.assertTrue(profile.is_site_verified)
        self.assertEqual(profile.terms_accepted_version, TERMS_VERSION)
        self.assertIsNotNone(profile.terms_accepted_at)
