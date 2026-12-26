from django.core.exceptions import ValidationError
from django.db import models
from django.contrib.auth.models import User
from cloudinary.models import CloudinaryField
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone
from ads.commercial_time import STOCKHOLM, sweden_today

from .addresses import ADDRESS_HELP, POSTAL_HELP, is_swedish_address, is_visiting_address
from .config.subcategories import SUBCATEGORIES
from .advertising import TYPE_CHOICES


class AdCategory(models.Model):
    """
    Category for grouping advertisements.

    There will typically be around 10 categories, each with its own listing page.
    """
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(
        default=0,
        verbose_name="Display Order",
        help_text="Lower numbers appear first.",
    )
    image = CloudinaryField(
        "category_image",
        blank=True,
        null=True,
        help_text="Optional image for the category slider. Falls back to default mapping if not set.",
    )
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Advertisement Category"
        verbose_name_plural = "Advertisement Categories"
        ordering = ["display_order", "name"]

    def __str__(self):
        return self.name

    def ad_count(self):
        """Return number of approved, active ads in this category."""
        return self.ads.filter(is_active=True, is_approved=True).count()


class Ad(models.Model):
    """
    An advertisement with image and click-through URL.

    - Each Ad belongs to a category.
    - Each Ad has its own detail page (slug-based URL).
    - Image is displayed at 250x500 via CSS on the site.
    - The image links to a custom URL provided by the advertiser.
    - Visibility is controlled via approval and active flags and optional date range.
    """

    title = models.CharField(max_length=200)
    short_description = models.CharField(
        max_length=300, blank=True,
        verbose_name="معرفی کوتاه کسب‌وکار (اختیاری)",
        help_text="حداکثر ۳۰۰ کاراکتر؛ فارسی یا سوئدی. فقط در صفحه اختصاصی آگهی Pro نمایش داده می‌شود.",
    )
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    category = models.ForeignKey(
        AdCategory,
        on_delete=models.PROTECT,
        related_name="ads",
    )
    subcategory = models.SlugField(max_length=40, blank=True)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="ads",
        null=True,
        blank=True,
        help_text="User who created this ad",
    )

    image = CloudinaryField(
        "ad_image",
        blank=False,
        help_text="Upload the main ad image (will be displayed at 250x500).",
    )

    extra_image_1 = CloudinaryField(
        "ad_extra_image_1",
        blank=True,
        null=True,
        help_text="Optional second image for the ad (will be shown in image carousel).",
    )
    
    extra_image_2 = CloudinaryField(
        "ad_extra_image_2",
        blank=True,
        null=True,
        help_text="Optional third image for the ad (will be shown in image carousel).",
    )

    target_url = models.URLField(
        max_length=500,
        help_text="External URL to open when the ad is clicked.",
    )
    url_approved = models.BooleanField(
        default=False,
        help_text="Whether the target URL has been reviewed and approved by an admin.",
    )
    city = models.CharField(
        max_length=100,
        blank=True,
        help_text="City where the service/business is located (optional).",
    )
    address = models.TextField(
        max_length=500,
        blank=True,
        help_text="Full address of the service/business (optional).",
    )
    postal_address = models.TextField(max_length=500, blank=True)
    address_note = models.TextField(max_length=500, blank=True)
    phone = models.CharField(
        max_length=50,
        blank=True,
        help_text="Telephone number (optional).",
    )
    
    # Social media URLs
    instagram_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Instagram profile URL (optional).",
    )
    telegram_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Telegram channel/group URL (optional).",
    )
    website_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Website URL (optional).",
    )
    social_urls_approved = models.BooleanField(
        default=False,
        help_text="Whether social media URLs have been reviewed and approved by an admin. URLs are only clickable if approved.",
    )

    # Moderation and scheduling
    is_active = models.BooleanField(
        default=True,
        help_text="Uncheck to hide this ad without deleting it.",
    )
    is_approved = models.BooleanField(
        default=False,
        help_text="Only approved ads will be visible on the site.",
    )
    start_date = models.DateField(
        null=True,
        blank=True,
        help_text="Optional start date for showing this ad.",
    )
    end_date = models.DateField(
        null=True,
        blank=True,
        help_text="Optional end date for showing this ad.",
    )

    created_on = models.DateTimeField(auto_now_add=True)
    updated_on = models.DateTimeField(auto_now=True)

    # Featured ad feature
    is_featured = models.BooleanField(
        default=False,
        help_text="Featured ads appear first in listings and have special highlighting.",
    )
    featured_priority = models.PositiveIntegerField(
        null=True,
        blank=True,
        default=None,
        help_text="Priority for featured ads (1-39). Lower numbers appear first. Ads with priority 1-39 appear in top positions on page 1. Leave blank for automatic ordering by date.",
    )
    featured_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Optional: Featured status expires after this date. Leave blank for permanent featured status.",
    )

    # Ad Plan (Free/Pro)
    plan = models.CharField(
        max_length=10,
        choices=[('free', 'Free'), ('pro', 'Pro')],
        default='free',
        help_text="Ad plan type: Free or Pro",
    )

    is_editorial = models.BooleanField(default=False, verbose_name="معرفی مستقل پیوند")
    pro_until = models.DateField(null=True, blank=True, help_text="Last day of Pro benefits; publication dates are independent.")
    pro_started_at = models.DateTimeField(null=True, blank=True)
    featured_from = models.DateTimeField(null=True, blank=True)
    last_reviewed_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_paid_pro(self):
        return not self.is_editorial and self.plan == "pro" and (
            self.pro_until is None or self.pro_until >= sweden_today()
        )

    @property
    def has_full_details(self):
        return self.is_editorial or self.is_paid_pro

    # Pro Request Fields
    pro_requested = models.BooleanField(
        default=False,
        help_text="Whether the user has requested Pro upgrade",
    )

    pro_request_phone = models.CharField(
        max_length=30,
        null=True,
        blank=True,
        help_text="Phone number provided when requesting Pro upgrade",
    )

    pro_requested_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the Pro upgrade was requested",
    )

    @property
    def subcategory_label(self):
        if self.subcategory and (category := getattr(self, "category", None)):
            return SUBCATEGORIES.get(category.slug, {}).get(self.subcategory, "")
        return ""

    def clean(self):
        super().clean()
        if self.address and not is_visiting_address(self.address):
            raise ValidationError({"address": ADDRESS_HELP})
        if self.postal_address and not is_swedish_address(self.postal_address):
            raise ValidationError({"postal_address": POSTAL_HELP})
        if self.subcategory and not self.subcategory_label:
            raise ValidationError({"subcategory": "زیردسته با دسته‌بندی انتخاب‌شده هم‌خوانی ندارد."})

    class Meta:
        ordering = ["-created_on"]
        indexes = [
            models.Index(fields=['city']),
            models.Index(fields=['category', 'city']),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        """
        Automatically generate a unique slug from the title if not set.
        """
        if self.plan == "pro" and not self.is_editorial and not self.pro_started_at:
            self.pro_started_at = timezone.now()
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Ad.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_public_url(self):
        """Return the appropriate public destination for the ad's plan."""
        if self.has_full_details:
            return reverse("ads:ad_detail", args=[self.slug])
        # Free ads have no public detail page. Use the exact listing (not a
        # title search, which can match duplicates or change after editing).
        return f"{reverse('ads:ads_home')}?ad={self.pk}#directory-results-heading"

    def is_currently_visible(self):
        """
        Check if the ad should be shown based on approval, active flag, and date range.
        """
        if not (self.is_active and self.is_approved and self.url_approved):
            return False

        today = sweden_today()
        if self.start_date and today < self.start_date:
            return False
        if self.end_date and today > self.end_date:
            return False
        return True

    def is_currently_featured(self):
        """
        Check if the ad is currently featured (is_featured=True and featured_until is in future or null).
        """
        if not self.is_featured or not self.is_paid_pro or (self.featured_from and self.featured_from > timezone.now()):
            return False
        if self.featured_until is None:
            return True
        return timezone.now() < self.featured_until


class AdGalleryImage(models.Model):
    """
    Optional gallery image for an advertisement (0–10 per ad).

    Stored for all plans; visible on detail only when ad.plan == 'pro'.
    The primary Ad.image is never stored here.
    """

    ad = models.ForeignKey(
        Ad,
        on_delete=models.CASCADE,
        related_name="gallery_images",
    )
    image = CloudinaryField(
        "ad_gallery",
        blank=False,
        help_text="Optional gallery image for Pro ad detail pages.",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]
        indexes = [
            models.Index(fields=["ad", "sort_order"]),
        ]
        verbose_name = "Ad Gallery Image"
        verbose_name_plural = "Ad Gallery Images"

    def __str__(self):
        return f"Gallery image {self.pk} for {self.ad.title}"

    def save(self, *args, **kwargs):
        if self._state.adding:
            from .gallery import validate_gallery_capacity

            validate_gallery_capacity(self.ad, additional_images=1)
        super().save(*args, **kwargs)


class FavoriteAd(models.Model):
    """
    A model representing a user's favorite/saved advertisement.
    
    This model creates a many-to-many relationship between users and ads,
    allowing users to save ads for later reference. It includes a timestamp
    of when the ad was favorited.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE, related_name='favorites')
    added_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Meta options for FavoriteAd model."""
        unique_together = ('user', 'ad')

    def __str__(self):
        """Returns a string representation of the favorite."""
        return f"{self.user.username} saved {self.ad.title}"


class AdComment(models.Model):
    """
    A model representing a comment on an advertisement.
    
    Ad comments are published immediately (no moderation queue).
    Comments can be soft-deleted via is_deleted flag.
    """
    ad = models.ForeignKey(
        Ad,
        on_delete=models.CASCADE,
        related_name="comments",
        help_text="The advertisement this comment belongs to"
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="ad_comments",
        help_text="User who wrote this comment"
    )
    body = models.TextField(
        help_text="Comment text content"
    )
    created_on = models.DateTimeField(
        auto_now_add=True,
        help_text="When this comment was created"
    )
    updated_on = models.DateTimeField(
        auto_now=True,
        help_text="When this comment was last updated"
    )
    is_deleted = models.BooleanField(
        default=False,
        help_text="Soft delete flag (hide comment without deleting)"
    )

    class Meta:
        """Meta options for AdComment model."""
        ordering = ["created_on"]
        indexes = [
            models.Index(fields=['ad', 'created_on']),
            models.Index(fields=['author', 'created_on']),
        ]
        verbose_name = "Ad Comment"
        verbose_name_plural = "Ad Comments"

    def __str__(self):
        """Returns a string representation of the comment."""
        return f"Comment on {self.ad.title} by {self.author.username}"


class AdsViewCount(models.Model):
    """
    Aggregated view count for ads.
    
    Stores total view counts with atomic updates for performance.
    Updated on each ad detail view (with session-based deduplication).
    """
    ad = models.OneToOneField(
        Ad,
        on_delete=models.CASCADE,
        related_name='view_count_cache',
        unique=True
    )
    total_views = models.PositiveIntegerField(
        default=0,
        help_text="Total number of views"
    )
    last_viewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this ad was last viewed"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When the count was last updated"
    )
    
    class Meta:
        verbose_name = "Ad View Count"
        verbose_name_plural = "Ad View Counts"
        ordering = ['-total_views']
    
    def __str__(self):
        return f"{self.ad.title}: {self.total_views} views"



class AdvertisingPackage(models.Model):
    """Editable published tariff in SEK including VAT; never triggers payment."""
    kind = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='نوع تبلیغ')
    period = models.CharField(max_length=80, verbose_name='مدت یا شیوه قیمت‌گذاری')
    price = models.PositiveIntegerField(verbose_name='تعرفه با مالیات (کرون)')
    max_price = models.PositiveIntegerField(null=True, blank=True, verbose_name='حداکثر تعرفه (در صورت بازه قیمت)')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='ترتیب نمایش')
    active = models.BooleanField(default=True, verbose_name='قابل سفارش و نمایش')

    class Meta:
        ordering = ('sort_order', 'pk')
        verbose_name = 'تعرفه تبلیغات'
        verbose_name_plural = 'تعرفه‌های تبلیغات'
        constraints = [models.CheckConstraint(check=models.Q(max_price__isnull=True) | models.Q(max_price__gte=models.F('price')), name='advertising_price_range_valid')]

    def clean(self):
        super().clean()
        if self.max_price is not None and self.max_price < self.price:
            raise ValidationError({'max_price': 'حداکثر تعرفه نباید کمتر از تعرفه پایه باشد.'})

    @property
    def price_label(self):
        if self.kind == 'featured' and not self.price:
            return 'پس از هماهنگی'
        if self.max_price is not None and self.max_price != self.price:
            return f'{self.price:,} تا {self.max_price:,} کرون'
        return f'{self.price:,} کرون' if self.price else 'رایگان'

    def __str__(self):
        return f'{self.get_kind_display()} - {self.period} - {self.price_label}'


class AdvertisingOrder(models.Model):
    """A manual reservation enquiry, not a payment or confirmed allocation."""
    STATUS_CHOICES = [('pending', 'در انتظار بررسی'), ('confirmed', 'تأیید شده'), ('closed', 'بسته شده')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='advertising_orders', verbose_name='کاربر')
    package = models.ForeignKey(AdvertisingPackage, on_delete=models.PROTECT, verbose_name='بسته تبلیغاتی')
    ad = models.ForeignKey(Ad, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='آگهی مربوطه')
    package_label = models.CharField(max_length=200, verbose_name='بسته هنگام ثبت')
    quoted_price = models.CharField(max_length=80, verbose_name='تعرفه هنگام ثبت')
    contact_email = models.EmailField(verbose_name='ایمیل تماس')
    details = models.TextField(max_length=2000, blank=True, verbose_name='توضیحات')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='pending', verbose_name='وضعیت درخواست')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='زمان ثبت')

    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'درخواست تبلیغات'
        verbose_name_plural = 'درخواست‌های تبلیغات'

    def __str__(self):
        return f'{self.package_label} — #{self.pk}'


class AdRevision(models.Model):
    """Pending owner edit; the published Ad remains unchanged until approval."""
    ad = models.ForeignKey(Ad, on_delete=models.CASCADE, related_name="revisions")
    data = models.JSONField(default=dict)
    image = CloudinaryField("revision_image", null=True, blank=True)
    gallery_order = models.JSONField(default=list)
    gallery_delete = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=[("pending", "در انتظار بررسی"), ("approved", "تأیید"), ("rejected", "رد")], default="pending")

    def __str__(self):
        return f"{self.ad.title} — {self.get_status_display()}"

class AdRevisionImage(models.Model):
    revision = models.ForeignKey(AdRevision, on_delete=models.CASCADE, related_name="uploads")
    image = CloudinaryField("revision_gallery")
