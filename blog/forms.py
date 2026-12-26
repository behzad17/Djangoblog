from .models import Comment, Post, Category
from django import forms
from django.core.exceptions import ValidationError
from .utils import sanitize_html
from .event_schedule import validate_sessions, local_datetime


class PostCategorySelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value and value.instance.slug == 'events-announcements':
            option['attrs']['data-event-category'] = 'true'
        return option


class PostForm(forms.ModelForm):
    """
    A form for creating and editing blog posts.
    
    This form allows users to create new blog posts with title, content,
    excerpt, and featured image. It uses Summernote for rich text editing.
    Note: Status field is excluded - only admins can publish posts.
    Category is mandatory for all posts.
    """
    category = forms.ModelChoiceField(
        queryset=Category.objects.all().order_by('name'),
        required=True,
        empty_label="-- انتخاب دسته‌بندی --",
        widget=PostCategorySelect(attrs={'class': 'form-control'}),
        label='دسته‌بندی',
        help_text='لطفاً دسته‌بندی پست خود را انتخاب کنید (الزامی)'
    )
    
    external_url = forms.URLField(
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'form-control',
            'placeholder': 'https://example.com (اختیاری - نیاز به تایید مدیر دارد)'
        }),
        label='لینک خارجی',
        help_text='اختیاری: یک لینک خارجی اضافه کنید. قبل از نمایش توسط مدیر بررسی و تایید می‌شود.'
    )
    
    # Event date fields (optional, required only for Events category)
    event_start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
            'id': 'id_event_start_date'
        }),
        label='تاریخ شروع رویداد',
        help_text='برای دسته‌بندی رویدادها الزامی است'
    )
    event_end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control',
            'id': 'id_event_end_date'
        }),
        label='تاریخ پایان رویداد',
        help_text='برای دسته‌بندی رویدادها الزامی است'
    )
    event_city = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثلاً Göteborg یا آنلاین'}),
        label='شهر محل برگزاری',
    )
    event_location = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثلاً Götaplatsen 4'}),
        label='آدرس محل برگزاری',
        help_text='برای رویداد آنلاین می‌توانید آدرس را خالی بگذارید.',
    )

    event_sessions = forms.CharField(
        required=False, max_length=4000, label="نوبت‌های دقیق (اختیاری)",
        widget=forms.Textarea(attrs={"rows": 4, "dir": "ltr", "placeholder": "2027-01-08 15:00 | 2027-01-08 16:45"}),
        help_text="هر نوبت یک خط: تاریخ و ساعت شروع | تاریخ و ساعت پایان (به وقت سوئد). برای رویداد چندنوبتی، همه نوبت‌ها را وارد کنید.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and self.instance.pk:
            self.initial["event_sessions"] = "\n".join(
                f"{item['start']} | {item['end']}" for item in (self.instance.event_sessions or [])
            )
        # Show extra_image_1 and extra_image_2 only for Photo Gallery category.
        # On create we keep them in the form so the template can show them when category is photo-gallery (via JS).
        # On edit we remove them when the post is not in photo-gallery.
        if self.instance and self.instance.pk:
            category = getattr(self.instance, 'category', None)
            if not (category and getattr(category, 'slug', None) == 'photo-gallery'):
                self.fields.pop('extra_image_1', None)
                self.fields.pop('extra_image_2', None)
    
    class Meta:
        """Meta options for PostForm."""
        model = Post
        fields = (
            'title',
            'excerpt',
            'content',
            'featured_image',
            'extra_image_1',
            'extra_image_2',
            'category',
            'external_url',
            'event_start_date',
            'event_end_date',
            'event_city',
            'event_location',
            'event_type', 'event_language', 'event_cost', 'event_price', 'event_sessions',
        )
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان پست'}),
            'excerpt': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'خلاصه پست (اختیاری)'}),
            'content': forms.Textarea(attrs={'class': 'form-control'}),
        }
        labels = {
            'title': 'عنوان',
            'event_type': 'نوع رویداد', 'event_language': 'زبان برگزاری',
            'event_cost': 'هزینه ورود', 'event_price': 'قیمت بلیت (مثلاً ۱۵۰ کرون)',
            'excerpt': 'خلاصه',
            'content': 'محتوا',
            'featured_image': 'تصویر شاخص',
            'extra_image_1': 'تصویر اضافی ۱ (اختیاری)',
            'extra_image_2': 'تصویر اضافی ۲ (اختیاری)',
        }
        help_texts = {
            'title': 'عنوان پست خود را وارد کنید',
            'excerpt': 'خلاصه کوتاهی از پست (اختیاری)',
            'content': 'محتوا و متن کامل پست',
            'featured_image': 'فرمت‌های مجاز: JPG، JPEG، PNG، WebP، GIF | اندازه توصیه‌شده: 1080x1080 پیکسل حداکثر حجم فایل: 5 مگابایت',
            'extra_image_1': 'اختیاری: تصویر دوم برای پست (فقط برای گالری عکس در صورت نیاز).',
            'extra_image_2': 'اختیاری: تصویر سوم برای پست (فقط برای گالری عکس در صورت نیاز).',
        }
    
    def clean_event_sessions(self):
        category = self.cleaned_data.get("category")
        if not category or category.slug != "events-announcements":
            return []
        raw = self.cleaned_data["event_sessions"]
        try:
            items = []
            for line in raw.splitlines():
                if not line.strip():
                    continue
                start, end = (part.strip() for part in line.split("|"))
                items.append({"start": start, "end": end})
            validate_sessions(items)
        except (ValueError, ValidationError):
            raise ValidationError("هر نوبت را به‌صورت 2027-01-08 15:00 | 2027-01-08 16:45 وارد کنید. پایان باید پس از شروع باشد.")
        return sorted(items, key=lambda item: item["start"])

    def clean(self):
        """Validate event dates are required for Events category and end date is after start date."""
        cleaned_data = super().clean()
        category = cleaned_data.get('category')
        event_start_date = cleaned_data.get('event_start_date')
        event_end_date = cleaned_data.get('event_end_date')
        event_city = cleaned_data.get('event_city')
        event_location = cleaned_data.get('event_location')
        
        # Validate dates (and location) are required for Events category
        if category and category.slug == 'events-announcements':
            if cleaned_data.get("event_sessions"):
                sessions = cleaned_data["event_sessions"]
                if event_start_date and event_end_date and any(
                    local_datetime(item["start"]).date() < event_start_date or
                    local_datetime(item["end"]).date() > event_end_date for item in sessions
                ):
                    self.add_error("event_sessions", "تمام نوبت‌ها باید در بازه تاریخ شروع و پایان باشند.")
            if cleaned_data.get("event_cost") == "free":
                cleaned_data["event_price"] = ""
            if not event_start_date:
                raise ValidationError({
                    'event_start_date': 'Start date is required for Events category.'
                })
            if not event_end_date:
                raise ValidationError({
                    'event_end_date': 'End date is required for Events category.'
                })
            legacy_location = (
                self.instance.pk
                and not self.instance.event_city
                and self.instance.event_location
            )
            if 'event_city' in cleaned_data and not event_city and not (legacy_location and event_location):
                self.add_error('event_city', 'نام شهر را وارد کنید. برای رویداد مجازی «آنلاین» بنویسید.')
            # Validate end date is after or equal to start date
            if event_start_date and event_end_date:
                if event_end_date < event_start_date:
                    raise ValidationError({
                        'event_end_date': 'End date must be on or after start date.'
                    })
        
        elif category:
            for field in ('event_type','event_language','event_cost','event_price'):
                cleaned_data[field] = ''
            cleaned_data['event_sessions'] = []
            for field in ('event_start_date', 'event_end_date', 'event_city', 'event_location'):
                cleaned_data[field] = None if field.endswith('_date') else ''

        # Sanitize HTML content to prevent XSS
        if 'content' in cleaned_data and cleaned_data.get('content'):
            cleaned_data['content'] = sanitize_html(cleaned_data['content'])
        
        # Sanitize excerpt if it contains HTML
        if 'excerpt' in cleaned_data and cleaned_data.get('excerpt'):
            cleaned_data['excerpt'] = sanitize_html(cleaned_data['excerpt'])
        
        return cleaned_data
    
    def clean_featured_image(self):
        """Validate uploaded image file size and type."""
        image = self.cleaned_data.get('featured_image')
        if image:
            # Check file size (max 5MB)
            max_size = 5 * 1024 * 1024  # 5MB in bytes
            if hasattr(image, 'size') and image.size > max_size:
                raise ValidationError('Image file too large. Maximum size is 5MB.')
            
            # Check file type by content type
            if hasattr(image, 'content_type'):
                allowed_types = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp', 'image/gif']
                if image.content_type not in allowed_types:
                    raise ValidationError('Invalid file type. Only JPEG, PNG, WebP, and GIF images are allowed.')
            
            # Check file extension as additional validation
            if hasattr(image, 'name'):
                allowed_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif']
                file_ext = image.name.lower()
                if not any(file_ext.endswith(ext) for ext in allowed_extensions):
                    raise ValidationError('Invalid file extension. Only .jpg, .jpeg, .png, .webp, and .gif files are allowed.')
        
        return image


class CommentForm(forms.ModelForm):
    """
    A form for creating and editing comments.
    
    This form is used for both creating new comments and editing existing ones.
    It includes a textarea widget for the comment body with custom styling.
    """
    honeypot = forms.CharField(
        required=False,
        label='',
        widget=forms.TextInput(attrs={
            'autocomplete': 'off',
            'tabindex': '-1',
            'aria-hidden': 'true',
            'hidden': True,
            'style': 'position:absolute;left:-10000px;top:auto;width:1px;height:1px;overflow:hidden;'
        })
    )

    class Meta:
        """Meta options for CommentForm."""
        model = Comment
        fields = ('body', 'honeypot')
        widgets = {
            'body': forms.Textarea(attrs={
                'rows': 5,
                'style': 'height:100px;',
                'placeholder': 'نظر خود را بنویسید...',
            })
        }
        labels = {'body': 'نظر'}
        error_messages = {'body': {'required': 'لطفاً متن نظر خود را بنویسید.'}}

    def clean_honeypot(self):
        data = self.cleaned_data.get('honeypot')
        if data:
            raise ValidationError("ارسال نظر معتبر نیست.", code="spam_detected")
        return data
    
    def clean_body(self):
        """Sanitize comment body to prevent XSS."""
        body = self.cleaned_data.get('body')
        if body:
            # Comments are plain text, but sanitize just in case
            # Use bleach to strip any HTML tags
            from .utils import sanitize_html
            body = sanitize_html(body)
        return body
