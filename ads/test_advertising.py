from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.core import mail
from django.urls import reverse
from django.template.loader import render_to_string

from ads.models import AdvertisingOrder, AdvertisingPackage
from ads.tests import AdsTestMixin
from ads.signals import notify_admin_advertising_order, notify_admin_pro_request
from blog.banner_config import get_static_banner_url


class AdvertisingCatalogueTests(AdsTestMixin, TestCase):
    def package(self, kind, price):
        return AdvertisingPackage.objects.get(kind=kind, price=price)

    def payload(self, package, **extra):
        return {'contact_email': 'owner@example.com', 'details': 'درخواست نمونه', 'quoted_price': package.price_label, 'package_period': package.period, 'package_kind': package.kind, **extra}

    def order_url(self, package):
        return reverse('ads:advertising_order', args=[package.pk])

    def test_seeded_catalogue_prices_and_placement(self):
        response = self.client.get(reverse('ads:advertising_landing'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdvertisingPackage.objects.count(), 10)
        self.assertContains(response, 'صفحه اول پیوند و صفحات جزئیات مطالب و رویدادها')
        self.assertContains(response, '2,200 کرون')
        self.assertContains(response, '1,899 کرون')
        self.assertContains(response, '799 تا 1,799 کرون')
        self.assertContains(response, '5046-0641')
        self.assertContains(response, 'پیش از تأیید')
        self.assertContains(response, self.order_url(self.package('banner', 799)))

    def test_pro_price_and_updated_comparison_table(self):
        response = self.client.get(reverse('ads:pro_landing'))
        self.assertContains(response, '149 کرون')
        self.assertContains(response, '399 کرون')
        self.assertContains(response, '699 کرون')
        self.assertContains(response, 'معرفی کوتاه اختیاری')
        self.assertContains(response, 'نمایش عمومی گالری تصاویر')
        p = self.package('pro', 149)
        p.price = 199
        p.save()
        for route in ['ads:pro_landing', 'ads:advertising_landing']:
            self.assertContains(self.client.get(reverse(route)), '199 کرون')
            self.assertNotContains(self.client.get(reverse(route)), '149 کرون')

    def test_authentication_and_package_availability(self):
        p = self.package('banner', 799)
        self.assertEqual(self.client.get(self.order_url(p)).status_code, 302)
        self.assertEqual(self.client.post(self.order_url(p), self.payload(p)).status_code, 302)
        self.assertFalse(AdvertisingOrder.objects.exists())
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.order_url(p)), 'ثبت درخواست برای بررسی')
        p.active = False
        p.save()
        self.assertEqual(self.client.get(self.order_url(p)).status_code, 404)
        self.assertNotContains(self.client.get(reverse('ads:advertising_landing')), self.order_url(p))

    @patch('ads.views.notify_admin_advertising_order')
    def test_order_is_manual_private_and_deduplicated(self, notify):
        self.client.force_login(self.owner)
        p = self.package('banner', 799)
        with self.captureOnCommitCallbacks(execute=True):
            for _ in range(2):
                self.assertRedirects(self.client.post(self.order_url(p), self.payload(p)), reverse('ads:my_ads'), fetch_redirect_response=False)
        order = AdvertisingOrder.objects.get()
        notify.assert_called_once_with(order.pk)
        self.assertEqual(order.user, self.owner)
        self.assertEqual(order.quoted_price, '799 کرون')
        self.assertEqual(order.status, 'pending')
        self.assertContains(self.client.get(reverse('ads:my_ads')), order.package_label)
        other = User.objects.create_user(username='other-advertiser', password='test12345')
        self.client.force_login(other)
        self.assertNotContains(self.client.get(reverse('ads:my_ads')), order.package_label)

    def test_pro_order_requires_owned_ad(self):
        p = self.package('pro', 149)
        ad = self._create_ad('owned-pro-request', plan='free')
        other = User.objects.create_user(username='other-owner', password='test12345')
        other_ad = self._create_ad('other-pro-request', plan='free')
        other_ad.owner = other
        other_ad.save()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.order_url(p), self.payload(p, ad=other_ad.pk)).status_code, 200)
        self.assertFalse(AdvertisingOrder.objects.exists())
        self.assertRedirects(self.client.post(self.order_url(p), self.payload(p, ad=ad.pk)), reverse('ads:my_ads'), fetch_redirect_response=False)
        self.assertEqual(AdvertisingOrder.objects.get().ad, ad)
        ad.refresh_from_db()
        self.assertEqual(ad.plan, 'free')

    def test_stale_price_cannot_be_submitted(self):
        self.client.force_login(self.owner)
        p = self.package('banner', 799)
        payload = self.payload(p)
        p.price = 850
        p.save()
        response = self.client.post(self.order_url(p), payload)
        self.assertContains(response, 'تعرفه یا بسته تغییر کرده است')
        self.assertContains(response, '850 کرون')
        self.assertFalse(AdvertisingOrder.objects.exists())

    def test_actual_pro_example_only_public(self):
        public = self._create_ad('public-example', plan='pro')
        private = self._create_ad('private-example', plan='pro', is_approved=False)
        response = self.client.get(reverse('ads:advertising_landing'))
        self.assertContains(response, reverse('ads:ad_detail', args=[public.slug]))
        self.assertNotContains(response, reverse('ads:ad_detail', args=[private.slug]))

    def test_banner_no_dead_link_and_existing_urls_preserved(self):
        self.assertEqual(get_static_banner_url('ad-1'), '')
        self.assertEqual(get_static_banner_url('ad-top'), '/ads/advertise/')
        self.assertEqual(get_static_banner_url('ad-2'), 'https://www.nordicphoenix.se')
        self.assertIn('bokadirekt.se', get_static_banner_url('ad-3'))
        html = render_to_string('includes/static_banner.html', {'slot_id': 'ad-1'})
        self.assertNotIn('href="#"', html)
        self.assertIn('<span class="ad-link">', html)

    def test_admin_can_manage_packages_and_orders(self):
        self.owner.is_staff = self.owner.is_superuser = True
        self.owner.save(update_fields=['is_staff', 'is_superuser'])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('admin:ads_advertisingpackage_changelist')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:ads_advertisingorder_changelist')).status_code, 200)



@override_settings(ADMIN_EMAIL='unrelated@example.invalid', DEFAULT_FROM_EMAIL='sender@example.invalid', EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', ADMIN_NOTIFICATION_ENABLED=True)
class AdvertisingEmailRecipientTests(AdsTestMixin, TestCase):
    def test_ad_notifications_use_dedicated_peyvand_inbox(self):
        ad = self._create_ad('new-ad-dedicated-inbox', is_approved=False)
        notify_admin_pro_request(ad)
        notify_admin_advertising_order(123)
        self.assertEqual(len(mail.outbox), 3)
        for email in mail.outbox:
            self.assertEqual(email.to, ['peyvandsw@gmail.com'])
            self.assertEqual(email.from_email, 'sender@example.invalid')
        self.assertIn('/admin/ads/advertisingorder/123/change/', mail.outbox[-1].body)

    @override_settings(ADMIN_NOTIFICATION_ENABLED=False)
    def test_disabled_notifications_still_send_nothing(self):
        ad = self._create_ad('new-ad-disabled-inbox', is_approved=False)
        notify_admin_pro_request(ad)
        notify_admin_advertising_order(123)
        self.assertEqual(len(mail.outbox), 0)

