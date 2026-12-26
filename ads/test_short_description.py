from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils.html import escape

from ads.forms import AdForm
from ads.models import Ad
from ads.test_gallery import AdGalleryTestMixin, MINIMAL_JPEG
from django.core.files.uploadedfile import SimpleUploadedFile


class AdShortDescriptionTests(AdGalleryTestMixin, TestCase):
    def _url(self, ad):
        return reverse("ads:ad_detail", args=[ad.slug])

    def _data(self, **kwargs):
        return {
            "title": "Sample business",
            "category": self.category.pk,
            "city": "Stockholm",
            "target_url": "https://example.com",
            **kwargs,
        }

    def test_create_and_edit_forms_offer_optional_bilingual_field(self):
        ad = self._create_ad("form-introduction", plan="pro")
        self.client.force_login(self.owner)
        for url in (reverse("ads:create_ad"), reverse("ads:edit_ad", args=[ad.slug])):
            response = self.client.get(url)
            self.assertContains(response, 'id="id_short_description"')
            self.assertContains(response, 'maxlength="300"')
            self.assertContains(response, 'aria-describedby="id_short_description_helptext"')
            self.assertContains(response, "فارسی یا سوئدی")
            field = response.context["form"].fields["short_description"]
            self.assertFalse(field.required)
            self.assertEqual(field.widget.attrs["dir"], "auto")

    @patch("cloudinary.uploader.upload")
    def test_create_stores_introduction_without_publishing_free_ad(self, mock_upload):
        mock_upload.return_value = {
            "public_id": "test/intro", "resource_type": "image",
            "version": 1, "type": "upload", "format": "png",
        }
        self.client.force_login(self.owner)
        intro = "Vi erbjuder rådgivning. مشاوره به فارسی"
        response = self.client.post(reverse("ads:create_ad"), self._data(
            short_description=intro,
            image=SimpleUploadedFile("intro.png", MINIMAL_JPEG, content_type="image/png"),
        ))
        self.assertRedirects(response, reverse("ads:my_ads"), fetch_redirect_response=False)
        ad = Ad.objects.get(title="Sample business")
        self.assertEqual(ad.short_description, intro)
        self.assertEqual(ad.plan, "free")
        self.assertFalse(ad.is_approved)

    def test_owner_edit_stores_and_clears_description_requires_review(self):
        ad = self._create_ad("edit-introduction", plan="pro", address="")
        self.client.force_login(self.owner)
        url = reverse("ads:edit_ad", args=[ad.slug])
        response = self.client.post(url, self._data(short_description="مرمت و تعمیرات"))
        self.assertRedirects(response, reverse("ads:my_ads"), fetch_redirect_response=False)
        ad.refresh_from_db()
        self.assertEqual(ad.short_description, "")
        self.assertTrue(ad.is_approved)
        self.assertEqual(ad.plan, "pro")
        self.assertEqual(ad.image.public_id, "test/ad-image")
        from ads.revisions import approve_revision
        revision = ad.revisions.get(status="pending")
        self.assertEqual(revision.data["short_description"], "مرمت و تعمیرات")
        approve_revision(revision.pk)
        ad.refresh_from_db()
        self.assertEqual(ad.short_description, "مرمت و تعمیرات")
        response = self.client.post(url, self._data(short_description=""))
        self.assertRedirects(response, reverse("ads:my_ads"), fetch_redirect_response=False)
        ad.refresh_from_db()
        self.assertEqual(ad.short_description, "مرمت و تعمیرات")
        approve_revision(ad.revisions.get(status="pending").pk)
        ad.refresh_from_db()
        self.assertEqual(ad.short_description, "")

    def test_length_limit_and_blank(self):
        ad = self._create_ad("validation", plan="pro")
        for value in ("", " " * 20, "ژ" * 300, "ö" * 300):
            form = AdForm(self._data(short_description=value), instance=ad)
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.cleaned_data["short_description"], value.strip())
        form = AdForm(self._data(short_description="ژ" * 301), instance=ad)
        self.assertIn("short_description", form.errors)

    def test_new_invalid_image_is_still_rejected_when_editing(self):
        ad = self._create_ad("bad-image", plan="pro")
        form = AdForm(
            self._data(short_description="Swedish text"),
            {"image": SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")},
            instance=ad,
        )
        self.assertIn("image", form.errors)

    def test_admin_can_edit_optional_description(self):
        ad = self._create_ad("admin-intro", plan="pro")
        self.owner.is_staff = self.owner.is_superuser = True
        self.owner.save(update_fields=["is_staff", "is_superuser"])
        self.client.force_login(self.owner)
        response = self.client.get(reverse("admin:ads_ad_change", args=[ad.pk]))
        self.assertEqual(response.status_code, 200)
        field = response.context["adminform"].form.fields["short_description"]
        self.assertFalse(field.required)
        self.assertEqual(field.max_length, 300)
        self.assertEqual(field.widget.attrs["dir"], "auto")

    def test_intro_visible_below_image_and_before_contact_for_both_languages(self):
        intro = "Vi erbjuder skadedjurskontroll. Öppet året runt."
        ad = self._create_ad("intro-pro", plan="pro", short_description=intro)
        for value in (intro, "خدمات کنترل آفات و مشاوره به فارسی", "خدمات فارسی — Både svenska och فارسی"):
            Ad.objects.filter(pk=ad.pk).update(short_description=value)
            response = self.client.get(self._url(ad))
            self.assertContains(response, f'<p dir="auto">{escape(value)}</p>')
            self.assertContains(response, '<h2 id="ad-short-description-title">معرفی کوتاه</h2>', html=True)
            self.assertContains(response, "background: #d4e5f5 !important;")
            html = response.content.decode()
            self.assertLess(html.index('class="ad-detail-image'), html.index('class="ad-short-description'))
            self.assertLess(html.index('class="ad-short-description'), html.index('class="ad-contact-card'))

    def test_missing_and_free_description_never_render_section(self):
        ad = self._create_ad("empty-intro", plan="pro")
        self.assertNotContains(self.client.get(self._url(ad)), 'class="ad-short-description')
        Ad.objects.filter(pk=ad.pk).update(short_description="   ")
        self.assertNotContains(self.client.get(self._url(ad)), 'class="ad-short-description')
        Ad.objects.filter(pk=ad.pk).update(plan="free", short_description="Stored but private")
        self.client.force_login(self.owner)
        response = self.client.get(self._url(ad))
        self.assertNotContains(response, "Stored but private")
        self.assertContains(response, "background: #7da0ca;")
        self.assertNotContains(response, "background: #d4e5f5 !important;")

    def test_description_is_plain_text_and_not_clickable_html(self):
        text = '<script>alert(1)</script><a href="https://example.org">Link</a>'
        ad = self._create_ad("escape-intro", plan="pro", short_description=text)
        response = self.client.get(self._url(ad))
        self.assertContains(response, escape(text))
        self.assertNotContains(response, text)

    def test_directory_and_global_search_match_visible_pro_descriptions_only(self):
        ad = self._create_ad("pro-intro-search", plan="pro", short_description="Skadedjurskontroll کنترل آفات")
        free = self._create_ad("free-intro-search", plan="free", short_description=ad.short_description)
        hidden = self._create_ad("hidden-intro-search", plan="pro", is_approved=False, short_description=ad.short_description)
        for query in ("skadedjurskontroll", "کنترل آفات"):
            for name in ("ads:ads_home", "site_search"):
                response = self.client.get(reverse(name), {"q": query})
                self.assertContains(response, ad.title)
                self.assertNotContains(response, free.title)
                self.assertNotContains(response, hidden.title)
                self.assertNotContains(response, ad.short_description)

