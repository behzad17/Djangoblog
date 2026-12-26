"""Public advertising catalogue; prices are managed separately in Django admin."""

ADVERTISING_TYPES = (
    {
        'key': 'free', 'title': 'آگهی رایگان', 'subtitle': 'Free Ad',
        'icon': 'fa-store', 'placement': 'در فهرست مشاغل و خدمات پیوند',
        'features': ('معرفی اولیه کسب‌وکار با کارت ساده و تصویر اصلی', 'قابل مشاهده برای همه کاربران', 'امکان ارتقا به Pro'),
    },
    {
        'key': 'pro', 'title': 'آگهی حرفه‌ای', 'subtitle': 'Pro',
        'icon': 'fa-crown', 'placement': 'در مشاغل و خدمات و بخش آگهی‌های Pro صفحه اول',
        'features': ('صفحه اختصاصی با معرفی کوتاه اختیاری و گالری تصاویر', 'نمایش آدرس، تلفن، وب‌سایت و شبکه‌های اجتماعی در صورت ثبت', 'شش جایگاه چرخشی Pro در صفحه اول، ساعت ۲ و ۱۴ به وقت سوئد؛ اولویت در دسته‌بندی'),
    },
    {
        'key': 'featured', 'title': 'آگهی ویژه', 'subtitle': 'Featured Pro',
        'icon': 'fa-star', 'placement': '۶ جایگاه ویژه صفحه اول و اولویت در دسته‌بندی',
        'features': ('افزونه آگهی Pro فعال', 'جایگاه ثابت در دوره تأییدشده، حداکثر شش آگهی', 'پس از پایان دوره ویژه، آگهی به Pro عادی بازمی‌گردد'),
    },
    {
        'key': 'banner', 'title': 'بنر ریسپانسیو', 'subtitle': 'Responsive Banner Ads',
        'icon': 'fa-image', 'placement': 'صفحه اول پیوند و صفحات جزئیات مطالب و رویدادها',
        'features': ('چهار جایگاه در هر دوره؛ رزرو پس از تأیید ظرفیت', 'دسکتاپ: بنرهای افقی صفحه اول در دو ستون و در کنار مطالب', 'موبایل: بنرهای متناسب با عرض صفحه در صفحه اول و پس از محتوای مطالب', 'قابلیت لینک‌دهی به مقصد مورد تأیید'),
    },
    {
        'key': 'top', 'title': 'بنر ویژه بالای صفحه', 'subtitle': 'Top Banner',
        'icon': 'fa-arrow-up', 'placement': 'بالای صفحه اول، درست زیر نوار منوی سایت',
        'features': ('یک جایگاه در هر دوره زمانی؛ منوط به تأیید ظرفیت', 'نمایش برجسته در ابتدای صفحه', 'قابل لینک‌دهی به مقصد مورد تأیید'),
    },
    {
        'key': 'sponsored', 'title': 'تبلیغات ویژه و اسپانسری', 'subtitle': 'Sponsored Post',
        'icon': 'fa-bullhorn', 'placement': 'جایگاه محتوای تبلیغاتی در صفحه اول، طبق توافق',
        'features': ('مناسب معرفی خدمات، دوره‌ها، رویدادها و محتوای تبلیغاتی', 'قیمت نهایی بر اساس حجم و جزئیات تبلیغ', 'زمان و محل انتشار پس از هماهنگی تعیین می‌شود'),
    },
)

TYPE_CHOICES = tuple((item['key'], item['title']) for item in ADVERTISING_TYPES)
TYPE_TITLES = dict(TYPE_CHOICES)


def catalogue():
    from .models import AdvertisingPackage
    packages = list(AdvertisingPackage.objects.filter(active=True).order_by('sort_order', 'pk'))
    return [dict(item, packages=[p for p in packages if p.kind == item['key']]) for item in ADVERTISING_TYPES]

