from django import forms
from django.contrib import admin
from django.utils.html import format_html

from notifications.dispatchers import notify_ad_rejected

from .addresses import ADDRESS_HELP, NOTE_HELP, POSTAL_HELP, populate_address_initial
from .forms import ad_subcategory_field
from .models import AdCategory, Ad, AdComment, AdGalleryImage, AdsViewCount, AdvertisingPackage, AdvertisingOrder


class AdGalleryImageInline(admin.TabularInline):
    model = AdGalleryImage
    extra = 0
    max_num = 10
    fields = ("image", "sort_order", "created_on")
    readonly_fields = ("created_on",)
    ordering = ("sort_order", "id")


@admin.register(AdCategory)
class AdCategoryAdmin(admin.ModelAdmin):
    """Admin interface for advertisement categories."""

    list_display = (
        "display_order",
        "name",
        "slug",
        "image_preview",
        "ad_count",
        "created_on",
    )
    list_display_links = ("name",)
    list_editable = ("display_order",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "name")
    readonly_fields = ("image_preview", "created_on")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "slug",
                    "description",
                    "display_order",
                )
            },
        ),
        (
            "Category Image",
            {
                "fields": ("image", "image_preview"),
                "description": (
                    "Upload a slider image for this category. "
                    "If empty, the site uses the existing static image mapping."
                ),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_on",),
                "classes": ("collapse",),
            },
        ),
    )

    def image_preview(self, obj):
        """Show a thumbnail preview of the uploaded category image."""
        if obj and obj.image:
            return format_html(
                '<img src="{}" style="max-height: 120px; max-width: 120px; '
                'object-fit: cover; border-radius: 4px;" alt="">',
                obj.image.url,
            )
        return "-"

    image_preview.short_description = "Image Preview"


LISTING_TYPE_CHOICES = (
    ("free", "Free"),
    ("pro", "Pro"),
    ("editorial", "معرفی مستقل پیوند"),
)


def listing_type_for(ad):
    if ad.is_editorial:
        return "editorial"
    return "pro" if ad.is_paid_pro else "free"


class ListingTypeFilter(admin.SimpleListFilter):
    title = "Plan"
    parameter_name = "listing_type"

    def lookups(self, request, model_admin):
        return LISTING_TYPE_CHOICES

    def queryset(self, request, queryset):
        from .selectors.visibility import paid_pro_q
        if self.value() == "editorial":
            return queryset.filter(is_editorial=True)
        if self.value() == "pro":
            return queryset.filter(paid_pro_q())
        if self.value() == "free":
            return queryset.filter(is_editorial=False).exclude(paid_pro_q())
        return queryset


class AdAdminForm(forms.ModelForm):
    listing_type = forms.ChoiceField(
        label="Plan",
        choices=LISTING_TYPE_CHOICES,
        help_text="نوع آگهی را انتخاب کنید. برای تبدیل معرفی پیوند به Pro، گزینه Pro و تاریخ پایان دوره را انتخاب کنید.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.original_listing_type = listing_type_for(self.instance)
        if "listing_type" in self.fields:
            self.initial["listing_type"] = self.original_listing_type
        if "featured_until" in self.fields:
            self.fields["featured_until"].help_text = "برای آگهی ویژه، زمان پایان دوره الزامی است."
        if "featured_priority" in self.fields:
            self.fields["featured_priority"].help_text = "عدد کوچک‌تر اولویت بالاتری دارد؛ حداکثر شش آگهی ویژه در صفحه اول."
        if self.instance.pk and "address" in self.fields:
            populate_address_initial(self.initial)

    def clean(self):
        data = super().clean()
        from django.utils import timezone
        from django.db.models import Q
        from .commercial_time import sweden_today

        kind = data.get("listing_type")
        if kind is None:
            return data
        pro_until = data.get("pro_until")
        if kind == "pro":
            activating = self.original_listing_type != "pro" or not self.instance.pk
            if activating and not pro_until:
                self.add_error("pro_until", "تاریخ پایان دوره Pro را وارد کنید.")
            elif pro_until and pro_until < sweden_today():
                self.add_error("pro_until", "تاریخ پایان دوره Pro نباید در گذشته باشد.")
        if data.get("is_featured"):
            now = timezone.now()
            start = data.get("featured_from") or now
            end = data.get("featured_until")
            if kind != "pro":
                self.add_error("is_featured", "برای آگهی ویژه، ابتدا در منوی Plan گزینه Pro را انتخاب کنید یا تیک ویژه را بردارید.")
            elif not end or end <= start:
                self.add_error("featured_until", "تاریخ پایان معتبر الزامی است.")
            elif pro_until and timezone.localtime(end, STOCKHOLM).date() > pro_until:
                self.add_error("featured_until", "مدت ویژه نباید از مدت Pro بیشتر باشد.")
            else:
                overlaps = Ad.objects.filter(is_featured=True, plan="pro", is_editorial=False).exclude(pk=self.instance.pk).filter(
                    Q(featured_until__isnull=True) | Q(featured_until__gt=start),
                    Q(featured_from__isnull=True) | Q(featured_from__lt=end),
                )
                if overlaps.count() >= 6:
                    self.add_error("is_featured", "ظرفیت شش آگهی ویژه در این دوره پر است.")
        return data

    def save(self, commit=True):
        from django.utils import timezone
        obj = super().save(commit=False)
        kind = self.cleaned_data.get("listing_type")
        if kind is not None:
            # Keep the existing persisted fields for compatibility with the
            # public directory, migrations, and the scheduled expiry job.
            obj.is_editorial = kind == "editorial"
            obj.plan = "free" if kind == "free" else "pro"
            if kind == "pro":
                if self.original_listing_type != "pro" or not obj.pro_started_at:
                    obj.pro_started_at = timezone.now()
                    obj.pro_requested = False
            else:
                obj.pro_until = None
                obj.pro_started_at = None
                obj.is_featured = False
                obj.featured_from = None
                obj.featured_until = None
                obj.featured_priority = None
                if kind == "editorial":
                    obj.pro_requested = False
        if commit:
            obj.save()
            self.save_m2m()
        return obj


@admin.register(Ad)
class AdAdmin(admin.ModelAdmin):
    """Admin interface for advertisements with moderation controls."""

    form = AdAdminForm
    inlines = (AdGalleryImageInline,)

    class Media:
        js = ("js/ad-subcategory-field.js",)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "subcategory":
            return ad_subcategory_field()
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        address_fields = {
            "address": ("نشانی مراجعه", ADDRESS_HELP, "ltr"),
            "postal_address": ("نشانی پستی", POSTAL_HELP, "ltr"),
            "address_note": ("توضیح مراجعه", NOTE_HELP, "auto"),
        }
        if db_field.name == "short_description":
            field.widget = forms.Textarea(attrs={
                "class": "vLargeTextField", "rows": 3, "dir": "auto",
                "maxlength": 300, "style": "text-align: start;",
            })
        if db_field.name in address_fields:
            field.label, field.help_text, field.widget.attrs["dir"] = address_fields[db_field.name]
        return field

    list_display = (
        "title",
        "category",
        "owner",
        "phone_display",
        "is_active",
        "is_approved",
        "is_featured",
        "featured_priority",
        "display_listing_type",
        "pro_until",
        "pro_request_status",
        "url_status",
        "social_urls_status",
        "start_date",
        "end_date",
        "created_on",
    )
    list_filter = (
        "category",
        "owner",
        "is_active",
        "is_approved",
        "is_featured",
        ListingTypeFilter,
        "pro_until",
        "pro_requested",
        "url_approved",
        "social_urls_approved",
        "start_date",
        "end_date",
    )
    list_editable = ("is_approved", "featured_priority")
    actions = ("reject_selected_ads",)
    search_fields = ("title", "short_description", "target_url", "category__name", "city", "address", "phone")
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = ("created_on", "updated_on", "pro_requested_at")

    fieldsets = (
        (
            "Ad Information",
            {
                "fields": (
                    "title",
                    "short_description",
                    "slug",
                    "category",
                    "subcategory",
                    "owner",
                )
            },
        ),
        (
            "Media",
            {
                "fields": ("image",),
                "description": (
                    "Primary image is required and used in listings. "
                    "Optional gallery images (up to 10) are managed in the Gallery Images section below."
                ),
            },
        ),
        (
            "Target URL",
            {
                "fields": ("target_url", "url_approved"),
                "description": "Advertiser-provided URL. Must be approved before being used on the site.",
            },
        ),
        (
            "Location & Contact Information",
            {
                "fields": ("city", "address", "postal_address", "address_note", "phone"),
                "description": "Location and contact information displayed publicly on the ad detail page.",
            },
        ),
        (
            "Social Media URLs",
            {
                "fields": ("instagram_url", "telegram_url", "website_url", "social_urls_approved"),
                "description": "Social media and website URLs. Must be approved before links become clickable on the site.",
            },
        ),
        (
            "Visibility & Scheduling",
            {
                "fields": ("is_active", "is_approved", "start_date", "end_date"),
                "description": "Control when this ad is visible to users. is_approved controls whether the ad appears in the ads list. You can approve ads even if URL or social links are not yet approved.",
            },
        ),
        (
            "Ad Plan & Pro Request",
            {
                "fields": ("listing_type", "pro_until", "pro_started_at", "last_reviewed_at", "pro_requested", "pro_request_phone", "pro_requested_at"),
                "description": "Free، Pro یا معرفی مستقل پیوند. با پایان دوره Pro، اصل آگهی باقی می‌ماند.",
            },
        ),
        (
            "Featured Ad",
            {
                "fields": ("is_featured", "featured_priority", "featured_from", "featured_until"),
                "description": "فقط برای آگهی Pro فعال؛ حداکثر شش جایگاه ویژه در صفحه اول.",
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_on", "updated_on"),
                "classes": ("collapse",),
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        from django.utils import timezone
        if obj.is_approved:
            obj.last_reviewed_at = timezone.now()
        super().save_model(request, obj, form, change)

    def url_status(self, obj):
        """Display URL approval status with a small label."""
        if not obj.target_url:
            return "No URL"
        if obj.url_approved:
            return format_html('<span style="color: green;">✓ URL Approved</span>')
        return format_html('<span style="color: orange;">⏳ URL Pending</span>')

    url_status.short_description = "URL Status"

    def phone_display(self, obj):
        """Display ad phone number, compact in list view."""
        phone = (obj.phone or "").strip()
        if not phone:
            return "-"
        if len(phone) > 18:
            return format_html(
                '<span title="{}" style="white-space: nowrap;">{}…</span>',
                phone,
                phone[:18],
            )
        return format_html('<span style="white-space: nowrap;">{}</span>', phone)

    phone_display.short_description = "Phone"
    phone_display.admin_order_field = "phone"
    
    def social_urls_status(self, obj):
        """Display social URLs approval status."""
        has_social = bool(obj.instagram_url or obj.telegram_url or obj.website_url)
        if not has_social:
            return "No Social URLs"
        if obj.social_urls_approved:
            return format_html('<span style="color: green;">✓ Social URLs Approved</span>')
        return format_html('<span style="color: orange;">⏳ Social URLs Pending</span>')
    
    social_urls_status.short_description = "Social URLs Status"
    
    @admin.display(description="Plan")
    def display_listing_type(self, obj):
        return dict(LISTING_TYPE_CHOICES)[listing_type_for(obj)]

    def pro_request_status(self, obj):
        """Show outstanding requests independently from the listing type."""
        if obj.is_editorial or obj.is_paid_pro:
            return "—"
        if obj.pro_requested:
            return format_html(
                '<span style="color: orange;">⏳ Pro Requested</span><br>'
                '<small>Phone: {}</small><br>'
                '<small>Date: {}</small>',
                obj.pro_request_phone or 'N/A',
                obj.pro_requested_at.strftime('%Y-%m-%d %H:%M') if obj.pro_requested_at else 'N/A'
            )
        return "—"

    pro_request_status.short_description = "Pro Request"

    def reject_selected_ads(self, request, queryset):
        """Reject selected ads and notify owners explicitly."""
        rejected = 0
        for ad in queryset:
            ad.is_approved = False
            ad.is_active = False
            ad.save(update_fields=['is_approved', 'is_active'])
            notify_ad_rejected(ad)
            rejected += 1
        self.message_user(request, f"{rejected} ad(s) rejected and owners notified.")

    reject_selected_ads.short_description = "Reject selected ads and notify owner"


@admin.register(AdComment)
class AdCommentAdmin(admin.ModelAdmin):
    """Admin interface for ad comments."""
    
    list_display = (
        'id',
        'body_preview',
        'author',
        'ad',
        'is_deleted',
        'created_on',
    )
    
    list_filter = (
        'is_deleted',
        'created_on',
    )
    
    search_fields = ('body', 'author__username', 'ad__title')
    
    readonly_fields = ('created_on', 'updated_on')
    
    fieldsets = (
        ('Comment Content', {
            'fields': ('body', 'ad', 'author')
        }),
        ('Status', {
            'fields': ('is_deleted',)
        }),
        ('Timestamps', {
            'fields': ('created_on', 'updated_on'),
            'classes': ('collapse',)
        }),
    )
    
    def body_preview(self, obj):
        """Show first 50 characters of comment."""
        if len(obj.body) > 50:
            return obj.body[:50] + '...'
        return obj.body
    body_preview.short_description = 'Comment'


@admin.register(AdsViewCount)
class AdsViewCountAdmin(admin.ModelAdmin):
    """Admin interface for AdsViewCount model."""
    list_display = ('ad_title', 'total_views', 'last_viewed_at', 'updated_at')
    search_fields = []  # Removed ad__title to prevent 500 errors with orphaned records
    list_filter = ('updated_at',)  # Only filter on non-nullable field
    readonly_fields = ('updated_at',)
    ordering = ['-total_views']
    
    def get_queryset(self, request):
        """Optimize queryset and filter out orphaned records."""
        qs = super().get_queryset(request)
        return qs.select_related('ad').filter(ad__isnull=False)
    
    def ad_title(self, obj):
        """Safely display ad title."""
        if obj.ad:
            return obj.ad.title
        return '(Ad deleted)'
    ad_title.short_description = 'Ad'
    
    fieldsets = (
        ('Ad', {
            'fields': ('ad',)
        }),
        ('View Statistics', {
            'fields': ('total_views', 'last_viewed_at', 'updated_at'),
            'description': 'Aggregated view counts. Updated automatically when views are tracked.'
        }),
    )



@admin.register(AdvertisingPackage)
class AdvertisingPackageAdmin(admin.ModelAdmin):
    list_display = ('kind', 'period', 'price', 'max_price', 'active', 'sort_order')
    list_editable = ('price', 'max_price', 'active', 'sort_order')
    list_filter = ('kind', 'active')
    ordering = ('sort_order', 'pk')


@admin.register(AdvertisingOrder)
class AdvertisingOrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'package_label', 'quoted_price', 'user', 'contact_email', 'status', 'created_at')
    list_filter = ('status', 'package__kind')
    search_fields = ('contact_email', 'user__username', 'package_label')
    readonly_fields = ('user', 'package', 'ad', 'package_label', 'quoted_price', 'contact_email', 'details', 'created_at')

    def has_add_permission(self, request):
        return False


from .models import AdRevision, AdRevisionImage
from .revisions import approve_revision
from .commercial_time import STOCKHOLM

class AdRevisionImageInline(admin.TabularInline):
    model = AdRevisionImage
    extra = 0
    readonly_fields = ("image",)
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False

@admin.register(AdRevision)
class AdRevisionAdmin(admin.ModelAdmin):
    list_display = ("ad", "status", "created_at")
    list_filter = ("status",)
    readonly_fields = ("ad", "data", "image", "gallery_order", "gallery_delete", "created_at", "status")
    inlines = (AdRevisionImageInline,)
    actions = ("approve", "reject")
    def has_add_permission(self, request):
        return False
    @admin.action(description="تأیید و انتشار نسخه پیشنهادی (شامل لینک‌ها)")
    def approve(self, request, queryset):
        from django.core.exceptions import ValidationError
        for revision in queryset.filter(status="pending"):
            try:
                approve_revision(revision.pk)
            except ValidationError as error:
                self.message_user(request, str(error), level=40)
    @admin.action(description="رد ویرایش و حفظ نسخه منتشرشده")
    def reject(self, request, queryset):
        queryset.filter(status="pending").update(status="rejected")
