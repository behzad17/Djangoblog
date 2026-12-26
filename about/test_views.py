from django.test import TestCase
from django.urls import reverse

from .models import CollaborateRequest


class TestCollaborateView(TestCase):

    def test_successful_collaboration_request_submission(self):
        """Test for a user requesting a collaboration"""
        post_data = {
            'name': 'test name',
            'email': 'test@email.com',
            'message': 'test message'
        }
        response = self.client.post(reverse('about'), post_data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(CollaborateRequest.objects.count(), 1)
        request = CollaborateRequest.objects.get()
        self.assertEqual(request.name, 'test name')
        self.assertEqual(request.email, 'test@email.com')
        self.assertEqual(request.message, 'test message')
        self.assertContains(
            response,
            'Collaboration request received! I endeavour to respond within 2 working days.',
        )


class MemberGuideAdAccessTests(TestCase):
    def test_public_guide_describes_current_ad_access(self):
        response = self.client.get(reverse("member_guide"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "جزئیات کامل آگهی‌های Pro منتشرشده")
        self.assertContains(response, "برای ثبت پست، نظر، آگهی یا سؤال از متخصص")
        self.assertContains(response, "جزئیات آگهی‌های Pro منتشرشده نیازی به ورود ندارد.")
        self.assertContains(response, "صفحه جزئیات عمومی ندارند.")
        self.assertContains(response, "بدون ثبت‌نام یا ورود نیز قابل مشاهده است.")
        self.assertNotContains(response, "جزئیات آگهی فقط برای کاربران ثبت‌نام‌کرده")
        self.assertNotContains(response, "جزئیات آگهی‌ها نمایش داده می‌شود")
