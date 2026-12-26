from django import template
from django.templatetags.static import static
import re

register = template.Library()

DEFAULT_CATEGORY_IMAGE = "images/ads-categories/car-naghlie.jpg"


@register.filter
def phone_tel_href(value):
    """Return dial-ready phone digits for use in tel: links."""
    if not value:
        return ""
    phone = str(value).strip()
    digits = re.sub(r"\D", "", phone)
    if not digits:
        return ""
    if phone.startswith("+"):
        return "+" + digits
    if phone.startswith("00"):
        return "+" + digits[2:]
    return digits


@register.filter
def get_item(dictionary, key):
    """
    Safely get a value from a dictionary in templates.
    Usage: {{ my_dict|get_item:some_id }}
    """
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None


@register.filter
def category_icon(category_name):
    """
    Get the appropriate icon for a category name.
    Usage: {{ category.name|category_icon }}
    """
    try:
        if not category_name:
            return "fas fa-tag"

        icon_map = {
            "وسایل نقلیه": "fas fa-car",
            "مسکن": "fas fa-home",
            "کار و خدمات": "fas fa-briefcase",
            "اوقات فراغت": "fas fa-gamepad",
            "غذا و رستوران": "fas fa-utensils",
            "سلامت و رفاه": "fas fa-heart",
            "وسایل منزل": "fas fa-couch",
            "حقوقی و مالی": "fas fa-gavel",
        }
        category_str = str(category_name).strip()
        return icon_map.get(category_str, "fas fa-tag")
    except Exception:
        return "fas fa-tag"


@register.filter
def category_slider_image_src(category):
    """
    Resolve the category slider image URL with priority:
    1. category.image (Cloudinary upload)
    2. category_image_path static mapping
    3. default static image
    """
    try:
        if category and getattr(category, "image", None):
            url = category.image.url
            if url:
                return url
    except Exception:
        pass

    image_path = category_image_path(category)
    if image_path:
        return static(image_path)

    return static(DEFAULT_CATEGORY_IMAGE)


@register.filter
def category_image_path(category):
    """
    Get the full static path for a category image.
    Returns the full path (e.g., 'images/ads-categories/car-naghlie.jpg').
    Usage: {{ category|category_image_path }}
    """
    filename = category_image(category)
    if filename:
        return f'images/ads-categories/{filename}'
    return None


@register.filter
def category_image(category):
    """
    Get the image filename for a category based on slug or name.
    Returns just the filename (e.g., 'car-naghlie.jpg').
    Usage: {{ category|category_image }}
    """
    try:
        if not category:
            return None

        # Map category slug/name to image filename
        # Based on actual database categories and images
        # Priority: exact slug > exact name > keyword match (specific)
        image_map = {
            # Exact slug matches (from database)
            'iran-services': 'iran-services.webp',
            'economi': 'financial-services.webp',
            'social-zendegi': 'administrative-services.webp',
            'work-services': 'home-construction.webp',
            'vehicles-repair': 'vehicles-repair.webp',
            'transport-moving': 'transport-moving.webp',
            'shops-shopping': 'shops-shopping.webp',
            'travel-accommodation': 'travel-accommodation.webp',
            'housing-real-estate': 'housing-real-estate.webp',
            'child-family-services': 'child-family-services.webp',
            'pet-services': 'pet-services.webp',
            'nightlife': 'nightlife.webp',
            'celebration-services': 'celebration-services.webp',
            'leisure': 'sports-recreation.webp',
            'arts-culture': 'arts-culture.webp',
            'ngmnh-o-rohh': 'community-associations.webp',
            'food-restaurant': 'ghaza-farhang.jpg',
            'health-welfare': 'salamat-refah.jpg',
            'beauty-appliances': 'khane-vasayel.jpg',
            'legal-financial': 'hoghooghi-mali.jpg',
            # آموزش، زبان و یادگیری
            'mozsh-zbn-o-dr': 'education-services.webp',
            # فناوری و خدمات دیجیتال
            'fnor-o-khdmt-dgtl': 'web-development.webp',
            # Exact name matches (Persian - from database)
            'امور و خدمات ایران': 'iran-services.webp',
            'خدمات مالی': 'financial-services.webp',
            'خدمات اداری و اجتماعی': 'administrative-services.webp',
            'خانه و ساختمان': 'home-construction.webp',
            'خودرو و تعمیرگاه': 'vehicles-repair.webp',
            'حمل‌ونقل و اسباب‌کشی': 'transport-moving.webp',
            'فروشگاه و خرید': 'shops-shopping.webp',
            'سفر، اقامت و گردشگری': 'travel-accommodation.webp',
            'مسکن و املاک': 'housing-real-estate.webp',
            'خدمات کودک و خانواده': 'child-family-services.webp',
            'حیوانات خانگی': 'pet-services.webp',
            'بار و کلوب شبانه': 'nightlife.webp',
            'مراسم و جشن‌ها': 'celebration-services.webp',
            'ورزش و سرگرمی': 'sports-recreation.webp',
            'هنر و فرهنگ': 'arts-culture.webp',
            'ورزش، هنر و سرگرمی': 'sports-recreation.webp',
            'خدمات آموزشی': 'education-services.webp',
            'فناوری و توسعه وب': 'web-development.webp',
            'انجمن‌ها و گروه‌ها': 'community-associations.webp',
            'انجمنها و گروهها': 'community-associations.webp',
            # رفت‌ وآمد و وسایل نقلیه
            'رفت‌ وآمد و وسایل نقلیه': 'car-naghlie.jpg',
            # مسکن و زندگی روزمره
            'مسکن و زندگی روزمره': 'maskan-zendegi.jpg',
            # کار و همراهی حرفه‌ای
            'کار و همراهی حرفه‌ای': 'kar-herfeh.jpg',
            # اوقات فراغت و زندگی اجتماعی
            'اوقات فراغت و زندگی اجتماعی': 'oghate-feraghat.jpg',
            # غذا، طعم و فرهنگ
            'غذا، طعم و فرهنگ': 'ghaza-farhang.jpg',
            # سلامت، رفاه و مراقبت
            'سلامت، رفاه و مراقبت': 'salamat-refah.jpg',
            # خانه و وسایل زندگی
            'خانه و وسایل زندگی': 'khane-vasayel.jpg',
            # خدمات حقوقی و مالی سوئد
            'خدمات حقوقی و مالی سوئد': 'hoghooghi-mali.jpg',
            # آموزش، زبان و یادگیری
            'آموزش، زبان و یادگیری': 'zaban-amozesh.jpg',
            # فناوری و خدمات دیجیتال
            'فناوری و خدمات دیجیتال': 'khademat-digital.jpg',
        }

        # Keyword mapping for partial matches (ordered by priority)
        keyword_map = {
            # Vehicles
            'vehicles': 'car-naghlie.jpg',
            'نقلیه': 'car-naghlie.jpg',
            # Housing / social services
            'social-zendegi': 'maskan-zendegi.jpg',
            'مسکن': 'maskan-zendegi.jpg',
            # Work
            'work-services': 'kar-herfeh.jpg',
            'work': 'kar-herfeh.jpg',
            'کار': 'kar-herfeh.jpg',
            # Leisure
            'leisure': 'oghate-feraghat.jpg',
            'فراغت': 'oghate-feraghat.jpg',
            # Food
            'food-restaurant': 'ghaza-farhang.jpg',
            'food': 'ghaza-farhang.jpg',
            'غذا': 'ghaza-farhang.jpg',
            # Health
            'health-welfare': 'salamat-refah.jpg',
            'health': 'salamat-refah.jpg',
            'سلامت': 'salamat-refah.jpg',
            # Beauty / home
            'beauty-appliances': 'khane-vasayel.jpg',
            'home': 'khane-vasayel.jpg',
            'خانه': 'khane-vasayel.jpg',
            # Legal
            'legal-financial': 'hoghooghi-mali.jpg',
            'legal': 'hoghooghi-mali.jpg',
            'حقوقی': 'hoghooghi-mali.jpg',
            # Education/Language
            'zaban': 'zaban-amozesh.jpg',
            'amozesh': 'zaban-amozesh.jpg',
            'آموزش': 'zaban-amozesh.jpg',
            'زبان': 'zaban-amozesh.jpg',
            # Digital
            'digital': 'khademat-digital.jpg',
            'دیجیتال': 'khademat-digital.jpg',
            'فناوری': 'khademat-digital.jpg',
        }

        # Try exact slug match first
        if hasattr(category, 'slug') and category.slug:
            slug_lower = category.slug.lower().strip()
            if slug_lower in image_map:
                return image_map[slug_lower]

        # Try exact name match
        if hasattr(category, 'name') and category.name:
            name_str = str(category.name).strip()
            if name_str in image_map:
                return image_map[name_str]

        # Try keyword matching (more specific, check slug first, then name)
        if hasattr(category, 'slug') and category.slug:
            slug_lower = category.slug.lower().strip()
            for keyword, image_file in keyword_map.items():
                if keyword in slug_lower:
                    return image_file

        if hasattr(category, 'name') and category.name:
            name_str = str(category.name).strip()
            for keyword, image_file in keyword_map.items():
                if keyword in name_str:
                    return image_file

        # Default fallback (should not happen if mapping is complete)
        return 'car-naghlie.jpg'
    except Exception:
        return None


@register.filter
def homepage_business_icon(category):
    """Bootstrap glyphs consistent with the other homepage category sections."""
    icons = {
        'iran-services': 'bi-globe2',
        'economi': 'bi-bank',
        'social-zendegi': 'bi-people',
        'work-services': 'bi-briefcase',
        'leisure': 'bi-dribbble',
        'arts-culture': 'bi-palette',
        'food-restaurant': 'bi-cup-hot',
        'health-welfare': 'bi-heart-pulse',
        'beauty-appliances': 'bi-flower1',
        'legal-financial': 'bi-shield-check',
        'mozsh-zbn-o-dr': 'bi-mortarboard',
        'fnor-o-khdmt-dgtl': 'bi-laptop',
    }
    return 'bi ' + icons.get(category.slug, 'bi-briefcase')
