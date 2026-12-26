from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cloudinary
from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from blog.models import Category, Post
from blog.templatetags.performance import (
    responsive_image_attrs, secure_media_url, versioned_static,
)
from blog.utils import get_community_statistics


class AssetDeliveryTests(SimpleTestCase):
    def setUp(self):
        self.old_cloud = cloudinary.config().cloud_name
        cloudinary.config(cloud_name="demo")
        self.addCleanup(cloudinary.config, cloud_name=self.old_cloud)

    @override_settings(DEBUG=True)
    def test_asset_hash_stays_same_until_content_changes(self):
        with TemporaryDirectory() as folder:
            filename = Path(folder) / "asset.css"
            filename.write_text("body { color: red }")
            with patch("blog.templatetags.performance.finders.find", return_value=str(filename)):
                first = versioned_static("asset.css")
                self.assertEqual(first, versioned_static("asset.css"))
                self.assertIn("?v=", first)
                filename.write_text("body { color: blue }")
                self.assertNotEqual(first, versioned_static("asset.css"))

    def test_cloudinary_preserves_version_and_emits_correct_candidates(self):
        value = cloudinary.CloudinaryResource("folder/photo", format="jpg", version="123")
        result = str(responsive_image_attrs(value, "home_event"))
        self.assertIn("https://res.cloudinary.com/demo/image/upload/", result)
        self.assertIn("c_scale,f_auto,q_auto,w_540/v123/folder/photo.jpg", result)
        self.assertIn("w_240/v123/folder/photo.jpg 240w", result)
        self.assertIn("w_810/v123/folder/photo.jpg 810w", result)
        self.assertIn('sizes="(max-width: 349px) 78vw, 272px"', result)

    def test_secure_only_cloudinary_and_local_fallback(self):
        original = "http://res.cloudinary.com/demo/image/upload/v7/p.jpg"
        self.assertEqual(secure_media_url(original), original.replace("http:", "https:"))
        self.assertEqual(secure_media_url("http://example.test/x"), "http://example.test/x")
        self.assertEqual(str(responsive_image_attrs("/media/example.jpg")), 'src="/media/example.jpg"')
        self.assertNotIn("srcset", str(responsive_image_attrs(None)))
        self.assertIn("default.jpg", str(responsive_image_attrs(None)))

    def test_private_asset_not_transformed(self):
        value = cloudinary.CloudinaryResource("private", type="authenticated")
        self.assertNotIn("srcset", str(responsive_image_attrs(value)))

    def test_template_tags_available_without_load_and_fallback_escaped(self):
        rendered = Template('{% versioned_static "css/style.css" %} <img {% responsive_image_attrs image "tiny" %}>').render(
            Context({"image": "/media/image.jpg"})
        )
        self.assertIn("style.css?v=", rendered)
        self.assertIn('src="/media/image.jpg"', rendered)

    def test_homepage_hero_webp_same_dimensions_and_much_smaller(self):
        directory = Path(__file__).resolve().parents[1] / "static/images"
        original, optimized = directory / "heroback.png", directory / "heroback-home.webp"
        with Image.open(original) as a, Image.open(optimized) as b:
            self.assertEqual(a.size, b.size)
            self.assertEqual(b.format, "WEBP")
        self.assertLess(optimized.stat().st_size, original.stat().st_size // 5)


class PublicPerformanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = get_user_model().objects.create_user(username="speed-test")
        category = Category.objects.create(slug="events-announcements", name="رویدادها")
        cls.event = Post.objects.create(
            author=author, category=category, title="Responsive event", content="Text",
            slug="responsive-event", status=1, featured_image="image/upload/v123/event.jpg",
            event_start_date=timezone.localdate() + timedelta(days=5),
        )
        cls.author = author

    def test_page_css_version_stable_and_images_responsive(self):
        first = self.client.get(reverse("home"))
        second = self.client.get(reverse("home"))
        self.assertEqual(first.status_code, 200)
        css = versioned_static("css/style.css")
        self.assertContains(first, css)
        self.assertContains(second, css)
        self.assertContains(first, "heroback-home.webp")
        self.assertContains(first, "srcset=")
        self.assertContains(first, "f_auto")
        self.assertNotContains(first, "http://res.cloudinary.com/")
        events = self.client.get(reverse("category_posts", args=["events-announcements"]))
        self.assertContains(events, "srcset=")
        self.assertContains(events, "loading=\"lazy\"")
        self.assertNotContains(events, "http://res.cloudinary.com/")
        detail = self.client.get(self.event.get_absolute_url())
        self.assertContains(detail, "srcset=")
        self.assertNotContains(detail, "http://res.cloudinary.com/")

    def test_public_counts_are_exact_and_three_queries(self):
        with self.assertNumQueries(3):
            values = get_community_statistics()
        self.assertEqual(values["published_events"], 1)
        self.assertEqual(values["published_posts"], 1)
