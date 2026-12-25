"""Seed curated resources after the five directory categories exist.

First-party sources reviewed on 2026-12-25. This migration performs no network
requests: it preserves all pre-existing links and skips equivalent URLs across
categories rather than moving or overwriting editorial records. Rollback is a
safe no-op because links may have existing references or subsequent edits.
"""

from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit

from django.db import migrations
from django.db.models import Max


# title, URL, resource type, Persian summary, publisher/source
LINKS = {
    'work-rights': [
        (
            'Platsbanken | جست\u200cوجوی شغل در سراسر سوئد',
            'https://arbetsformedlingen.se/Platsbanken/', 'online-service',
            'سامانه رسمی اداره کاریابی برای یافتن آگهی\u200cهای استخدام بر اساس شهر، حرفه و نوع کار.', 'Arbetsförmedlingen',
        ),
        (
            'Arbetsförmedlingen – ثبت\u200cنام در نخستین روز بیکاری',
            'https://arbetsformedlingen.se/for-arbetssokande/arbetslos---vad-hander-nu/skriv-in-dig-forsta-arbetslosa-dagen', 'government-service',
            'راهنمای ثبت\u200cنام به\u200cعنوان کارجو، پیگیری بیکاری و شروع فرایند جست\u200cوجوی کار.', 'Arbetsförmedlingen',
        ),
        (
            'Arbetsförmedlingen – راهنمای نگارش رزومه',
            'https://arbetsformedlingen.se/for-arbetssokande/cv-ansokan-och-intervju/skriva-cv', 'guide',
            'الگو و توصیه\u200cهای اداره کاریابی برای تدوین رزومه متناسب با بازار کار سوئد.', 'Arbetsförmedlingen',
        ),
        (
            'Arbetsförmedlingen – نامه درخواست کار',
            'https://arbetsformedlingen.se/for-arbetssokande/cv-ansokan-och-intervju/skriva-personligt-brev', 'guide',
            'راهنمای نگارش نامه معرفی حرفه\u200cای برای همراهی رزومه.', 'Arbetsförmedlingen',
        ),
        (
            'Hitta yrken – آشنایی با مشاغل سوئد',
            'https://arbetsformedlingen.se/for-arbetssokande/vilket-yrke-passar-dig/hitta-yrken', 'online-service',
            'اطلاعات وظایف شغلی، مهارت\u200cهای لازم، تحصیلات و درآمد حرفه\u200cهای مختلف.', 'Arbetsförmedlingen',
        ),
        (
            'Offentliga Jobb – استخدام بخش عمومی',
            'https://www.offentligajobb.se/', 'website',
            'جست\u200cوجوی فرصت\u200cهای شغلی شهرداری\u200cها، مناطق درمانی و سازمان\u200cهای عمومی.', 'Offentliga Jobb',
        ),
        (
            'JobbSafari – موتور جست\u200cوجوی استخدام',
            'https://jobbsafari.se/', 'website',
            'جست\u200cوجوی آگهی\u200cهای کار بر اساس حرفه، کارفرما و محل سکونت.', 'JobbSafari',
        ),
        (
            'Academic Work – فرصت\u200cهای شغلی و حرفه\u200cای',
            'https://www.academicwork.se/lediga-jobb', 'website',
            'بانک استخدام و فرصت\u200cهای کاری در حوزه\u200cهای تخصصی و حرفه\u200cای.', 'Academic Work',
        ),
        (
            'Manpower – استخدام و کاریابی',
            'https://www.manpower.se/sv/lediga-jobb', 'website',
            'آگهی استخدام و فرصت\u200cهای کاری از طریق شرکت خدمات استخدام و تأمین نیروی انسانی.', 'Manpower',
        ),
        (
            'UHR – ارزیابی تحصیلات برای کار در سوئد',
            'https://www.uhr.se/bedomning-av-utlandsk-utbildning/arbete-och-studier/arbeta-i-Sverige/', 'guide',
            'راهنمای استفاده از مدارک تحصیلی خارجی در بازار کار و شناسایی حرفه\u200cهای دارای مقررات خاص.', 'UHR',
        ),
        (
            'UHR Bedömningstjänsten – مقایسه مدارک خارجی',
            'https://www.uhr.se/bedomning-av-utlandsk-utbildning/bedomningstjanst/', 'government-service',
            'سامانه مقایسه مدارک تحصیلی خارجی با مدارک متناظر در نظام آموزشی سوئد.', 'UHR',
        ),
        (
            'Jobbsprånget – کارآموزی متخصصان مهاجر',
            'https://jobbspranget.se/internship/', 'website',
            'اطلاعات و شرایط شرکت در دوره\u200cهای کارآموزی حرفه\u200cای برای متقاضیان واجد شرایط با تحصیلات دانشگاهی خارجی.', 'Jobbsprånget',
        ),
        (
            'Sveriges a-kassor – پیدا کردن صندوق بیمه بیکاری',
            'https://www.sverigesakassor.se/ga-med-i-a-kassan/hitta-din-a-kassa', 'online-service',
            'ابزار پیدا کردن صندوق بیمه بیکاری متناسب با زمینه شغلی و تحصیلی.', 'Sveriges a-kassor',
        ),
        (
            'Sveriges a-kassor – شرایط دریافت مقرری بیکاری',
            'https://www.sverigesakassor.se/sok-ersattning/villkor-for-ersattning', 'guide',
            'راهنمای عمومی شرایط دریافت مقرری بیکاری و نحوه بررسی استحقاق.', 'Sveriges a-kassor',
        ),
        (
            'Alfa-kassan – صندوق بیمه بیکاری عمومی',
            'https://alfakassan.se/', 'website',
            'صندوق بیمه بیکاری مستقل از اتحادیه\u200cهای صنفی برای گروه\u200cهای مختلف شغلی.', 'Alfa-kassan',
        ),
        (
            'Akademikernas a-kassa – بیمه بیکاری دانشگاه\u200cدیدگان',
            'https://www.akademikernasakassa.se/', 'website',
            'صندوق بیمه بیکاری ویژه متقاضیان واجد شرایط با پیشینه تحصیلات دانشگاهی.', 'Akademikernas a-kassa',
        ),
        (
            'IAF – نظارت بر بیمه بیکاری',
            'https://www.iaf.se/', 'website',
            'نهاد نظارتی بیمه بیکاری؛ مقررات، آمار و اطلاعات گواهی جست\u200cوجوی کار در اتحادیه اروپا.', 'IAF',
        ),
        (
            'LO – انتخاب اتحادیه صنفی',
            'https://www.lo.se/bli-medlem', 'guide',
            'راهنمای یافتن اتحادیه صنفی مناسب بر اساس حرفه و محیط کاری در گروه\u200cهای تحت پوشش LO.', 'LO',
        ),
        (
            'TCO – فهرست اتحادیه\u200cهای کارکنان حرفه\u200cای',
            'https://tco.se/om-tco/medlemsfoerbund', 'guide',
            'فهرست اتحادیه\u200cهای کارمندان بخش خصوصی و عمومی برای انتخاب تشکل صنفی مناسب.', 'TCO',
        ),
        (
            'Saco – انتخاب اتحادیه دانشگاه\u200cدیدگان',
            'https://www.saco.se/yrkesliv/hitta-ditt-sacoforbund/', 'guide',
            'راهنمای انتخاب اتحادیه تخصصی متناسب با تحصیلات یا حرفه دانشگاهی.', 'Saco',
        ),
        (
            'Kommunal – اتحادیه کارکنان خدمات عمومی',
            'https://www.kommunal.se/', 'website',
            'حمایت صنفی و اطلاعات قراردادها برای گروه\u200cهایی مانند رانندگان اتوبوس، کمک\u200cپرستاران و کارکنان خدمات عمومی.', 'Kommunal',
        ),
        (
            'Unionen – اتحادیه کارمندان بخش خصوصی',
            'https://www.unionen.se/', 'website',
            'راهنمای حقوق شغلی، دستمزد، قرارداد جمعی و حمایت صنفی کارمندان بخش خصوصی.', 'Unionen',
        ),
        (
            'Handels – اتحادیه کارکنان فروشگاه و انبار',
            'https://www.handels.se/', 'website',
            'اطلاعات حقوق، اضافه\u200cدستمزد و قراردادهای فعالان فروشگاه، انبار و تجارت الکترونیکی.', 'Handels',
        ),
        (
            'IF Metall – اتحادیه کارکنان صنعت',
            'https://www.ifmetall.se/', 'website',
            'اطلاعات قراردادها و حمایت صنفی کارگران بخش صنعت و تولید.', 'IF Metall',
        ),
        (
            'Transport – اتحادیه کارکنان حمل\u200cونقل',
            'https://www.transport.se/', 'website',
            'پشتیبانی صنفی کارکنان حمل\u200cونقل، باربری، بنادر، خدمات نظافت شهری و حفاظت.', 'Transport',
        ),
        (
            'HRF – اتحادیه هتل و رستوران',
            'https://www.hrf.net/', 'website',
            'اطلاعات دستمزد، قرارداد، ساعات کار و حقوق کارکنان هتل، رستوران و بخش گردشگری.', 'HRF',
        ),
        (
            'Byggnads – اتحادیه کارگران ساختمانی',
            'https://www.byggnads.se/', 'website',
            'حمایت صنفی کارکنان ساخت\u200cوساز و اطلاعات مقررات و محیط کار.', 'Byggnads',
        ),
        (
            'Vision – اتحادیه کارکنان خدمات رفاهی',
            'https://vision.se/', 'website',
            'مشاوره و اطلاعات صنفی برای کارمندان و مدیران حوزه\u200cهای رفاهی، شهرداری و درمان.', 'Vision',
        ),
        (
            'Vårdförbundet – اتحادیه حرفه\u200cهای درمانی',
            'https://www.vardforbundet.se/', 'website',
            'حمایت حرفه\u200cای و صنفی پرستاران، ماماها و دیگر گروه\u200cهای درمانی تحت پوشش.', 'Vårdförbundet',
        ),
        (
            'Sveriges Ingenjörer – اتحادیه مهندسان',
            'https://www.sverigesingenjorer.se/', 'website',
            'راهنمای دستمزد، قرارداد شغلی و پیشرفت حرفه\u200cای مهندسان.', 'Sveriges Ingenjörer',
        ),
        (
            'Arbetsmiljöverket – قانون ساعات کار',
            'https://www.av.se/arbetsmiljoarbete-och-inspektioner/lagar-och-regler-om-arbetsmiljo/om-arbetstidslagen/', 'guide',
            'راهنمای رسمی ساعات کاری، زمان استراحت، کار شبانه و استثناهای قانونی.', 'Arbetsmiljöverket',
        ),
        (
            'DO – تبعیض در محیط کار',
            'https://www.do.se/jobbet-skolan-samhallet/diskriminering-pa-jobbet', 'guide',
            'اطلاعات رسمی درباره تبعیض هنگام استخدام یا اشتغال و حقوق افراد در محیط کار.', 'DO',
        ),
        (
            'LO – قرارداد جمعی',
            'https://www.lo.se/i-facket/kollektivavtal', 'guide',
            'راهنمای قرارداد جمعی و نقش آن در تعیین حقوق و شرایط کار.', 'LO',
        ),
        (
            'Arbetsdomstolen – کمک حقوقی در اختلاف کار',
            'https://arbetsdomstolen.se/sv/processen-i-arbetsdomstolen/juridisk-hjaelp/', 'guide',
            'راهنمای مراجعه به اتحادیه یا مشاور حقوقی هنگام اختلاف با کارفرما.', 'Arbetsdomstolen',
        ),
        (
            'Riksdagen – قانون حمایت از استخدام (LAS)',
            'https://www.riksdagen.se/sv/dokument-och-lagar/dokument/svensk-forfattningssamling/lag-198280-om-anstallningsskydd_sfs-1982-80/', 'guide',
            'متن رسمی قانون حمایت از استخدام درباره قرارداد و خاتمه اشتغال.', 'Sveriges riksdag',
        ),
        (
            'Riksdagen – قانون مرخصی سالانه',
            'https://www.riksdagen.se/sv/dokument-och-lagar/dokument/svensk-forfattningssamling/semesterlag-1977480_sfs-1977-480/', 'guide',
            'متن رسمی قانون مرخصی و مزایای مربوط به تعطیلات سالانه.', 'Sveriges riksdag',
        ),
    ],
    'transport-driving': [
        (
            'Resrobot – برنامه\u200cریزی سفر در سراسر سوئد',
            'https://www.resrobot.se/', 'online-service',
            'جست\u200cوجوی مسیر و ترکیب قطار، اتوبوس و دیگر وسایل حمل\u200cونقل عمومی در سراسر کشور.', 'Resrobot',
        ),
        (
            'Trafikverket – اطلاعات لحظه\u200cای ترافیک',
            'https://www.trafikverket.se/resa-och-trafik/trafikinformation/', 'government-service',
            'وضعیت مسیرهای جاده\u200cای، قطارها، تعمیرات و کشتی\u200cهای جاده\u200cای را بررسی کنید.', 'Trafikverket',
        ),
        (
            'SJ – جست\u200cوجو و خرید بلیت قطار',
            'https://www.sj.se/sok-resa', 'online-service',
            'جست\u200cوجوی سفرهای ریلی، مقایسه زمان حرکت و تهیه بلیت از شرکت SJ.', 'SJ',
        ),
        (
            'SL – بلیت حمل\u200cونقل استکهلم',
            'https://sl.se/biljetter/sortiment-och-regler/enkelbiljetter/enkelbiljett-75-minuter', 'guide',
            'راهنمای بلیت تک\u200cسفره، اعتبار، تعویض وسیله و شرایط استفاده از حمل\u200cونقل عمومی استکهلم.', 'SL',
        ),
        (
            'Västtrafik – برنامه\u200cریزی سفر در غرب سوئد',
            'https://www.vasttrafik.se/reseplanering/Reseplaneraren/', 'online-service',
            'مسیر و زمان حرکت اتوبوس، تراموا، قطار و کشتی در وسترا یوتالاند.', 'Västtrafik',
        ),
        (
            'Skånetrafiken – بلیت حمل\u200cونقل اسکونه',
            'https://www.skanetrafiken.se/biljetter', 'guide',
            'انواع بلیت اتوبوس و قطار در مالمو، لوند و اسکونه و سفرهای منطقه\u200cای و دانمارک.', 'Skånetrafiken',
        ),
        (
            'UL – حمل\u200cونقل اوپسالا',
            'https://www.ul.se/reseinfo/resa-med-oss/', 'guide',
            'راهنمای سفر، قوانین و بلیت\u200cهای اتوبوس و قطار در اوپسالا و اطراف آن.', 'UL',
        ),
        (
            'Östgötatrafiken – حمل\u200cونقل اوستریوتلاند',
            'https://www.ostgotatrafiken.se/', 'website',
            'مسیرها، زمان حرکت و خرید بلیت اتوبوس و قطار در لینشوپینگ، نورشوپینگ و منطقه.', 'Östgötatrafiken',
        ),
        (
            'Jönköpings Länstrafik – حمل\u200cونقل یونشوپینگ',
            'https://www.jlt.se/', 'website',
            'برنامه حرکت و بلیت اتوبوس و قطار در استان یونشوپینگ.', 'Jönköpings Länstrafik',
        ),
        (
            'Hallandstrafiken – حمل\u200cونقل هالاند',
            'https://www.hallandstrafiken.se/', 'website',
            'جست\u200cوجوی سفر، زمان\u200cبندی و بلیت اتوبوس و قطار در هالاند.', 'Hallandstrafiken',
        ),
        (
            'Länstrafiken Örebro – حمل\u200cونقل اوربرو',
            'https://www.lanstrafiken.se/', 'website',
            'برنامه\u200cریزی مسیر و بلیت حمل\u200cونقل عمومی اوربرو و پیرامون آن.', 'Länstrafiken Örebro',
        ),
        (
            'Mälartåg – قطارهای منطقه ملاردالن',
            'https://www.malardalstrafik.se/', 'website',
            'اطلاعات مسیرهای قطار منطقه\u200cای استکهلم و ملاردالن و بلیت\u200cهای Movingo.', 'Mälardalstrafik',
        ),
        (
            'Öresundståg – بلیت قطار اورسوند',
            'https://boka.oresundstag.se/', 'online-service',
            'جست\u200cوجو و خرید بلیت قطار میان جنوب سوئد و دانمارک.', 'Öresundståg',
        ),
        (
            'Vy – قطار و اتوبوس وای',
            'https://www.vy.se/', 'online-service',
            'جست\u200cوجوی سفر و تهیه بلیت قطار و اتوبوس\u200cهای Vy.', 'Vy',
        ),
        (
            'Länstrafiken Västerbotten – حمل\u200cونقل وستربوتن',
            'https://www.tabussen.nu/', 'website',
            'بررسی زمان حرکت و تغییرات اتوبوس\u200cهای منطقه\u200cای و محلی اومئو و شلفتئو.', 'Länstrafiken Västerbotten',
        ),
        (
            'Värmlandstrafik – زمان حرکت حمل\u200cونقل ورملاند',
            'https://www.varmlandstrafik.se/tidtabeller', 'guide',
            'جدول زمانی اتوبوس، قطار و قایق و نحوه پیدا کردن مسیر در ورملاند.', 'Värmlandstrafik',
        ),
        (
            'X-trafik – زمان حرکت حمل\u200cونقل یوله\u200cبوری',
            'https://xtrafik.se/SV/tidtabeller', 'guide',
            'دسترسی به جدول زمانی اتوبوس و قطار در استان یوله\u200cبوری.', 'X-trafik',
        ),
        (
            'Transportstyrelsen – گواهینامه خارجی در سوئد',
            'https://www.transportstyrelsen.se/sv/vagtrafik/Korkort/har-korkort/utlandska-korkort/', 'guide',
            'راهنمای رسمی اعتبار، ترجمه، شرایط استفاده و امکان تعویض گواهینامه خارجی؛ مقررات بسته به کشور صادرکننده متفاوت است.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – مجوز آموزش رانندگی',
            'https://www.transportstyrelsen.se/sv/vagtrafik/korkort/ta-korkort/korkortstillstand/', 'government-service',
            'شرایط و روش درخواست مجوز رانندگی آموزشی و مدارک مورد نیاز.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – گواهینامه خودروی سواری',
            'https://www.transportstyrelsen.se/sv/vagtrafik/korkort/ta-korkort/valj-behorighet/personbil-och-latt-lastbil/b-personbil-och-latt-lastbil/', 'guide',
            'شرایط دریافت گواهینامه خودرو و کامیون سبک در رده B.', 'Transportstyrelsen',
        ),
        (
            'Trafikverket – رزرو آزمون گواهینامه',
            'https://www.trafikverket.se/e-tjanster/boka-och-betala-korkortsprov/', 'government-service',
            'خدمات رسمی رزرو آزمون نظری و عملی رانندگی و پرداخت هزینه.', 'Trafikverket',
        ),
        (
            'Trafikverket – آزمون نظری به زبان دیگر',
            'https://www.trafikverket.se/korkort/ta-korkort/personbil-och-latt-lastbil/teoriprovet-pa-annat-sprak/', 'guide',
            'زبان\u200cهای موجود برای آزمون نظری و مسیر درخواست آزمون با مترجم.', 'Trafikverket',
        ),
        (
            'Transportstyrelsen – تمدید گواهینامه',
            'https://www.transportstyrelsen.se/sv/vagtrafik/korkort/har-korkort/fornya-korkortet/', 'guide',
            'راهنمای تمدید گواهینامه و تهیه عکس و مدارک ضروری.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – استعلام مشخصات و مالکیت خودرو',
            'https://www.transportstyrelsen.se/sv/vagtrafik/fordon/fordons-agaruppgift/sok-fordons-och-agaruppgifter/', 'government-service',
            'بررسی اطلاعات ثبت\u200cشده خودرو و مالکیت از مسیر رسمی پیش از خرید یا فروش.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – انتقال مالکیت خودرو',
            'https://www.transportstyrelsen.se/agarbyte/', 'government-service',
            'راهنمای قانونی تغییر مالکیت خودرو، ثبت درخواست و مدارک لازم.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – معاینه فنی خودرو',
            'https://www.transportstyrelsen.se/fordonsbesiktning/', 'guide',
            'مقررات معاینه فنی، زمان\u200cبندی بازرسی و پیگیری نتیجه یا منع رانندگی.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – قوانین لاستیک زمستانی',
            'https://www.transportstyrelsen.se/sv/vagtrafik/Fordon/Fordonsregler/dack/Vinterdack/', 'guide',
            'مقررات به\u200cروز استفاده از لاستیک زمستانی، آج و الزامات انواع وسایل نقلیه.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – مالیات خودرو',
            'https://www.transportstyrelsen.se/sv/vagtrafik/fordon/skatter-och-avgifter/fordonsskatt/', 'guide',
            'قوانین مالیات وسیله نقلیه، محاسبه و پرداخت آن.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – عوارض ترافیک شهری',
            'https://www.transportstyrelsen.se/trangselskatt/', 'guide',
            'عوارض ورود به محدوده\u200cهای مشمول در استکهلم و گوتنبرگ؛ زمان، نرخ و پرداخت.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – واردات و ثبت خودرو',
            'https://www.transportstyrelsen.se/sv/vagtrafik/fordon/aga-kopa-eller-salja-fordon/import-och-export-av-fordon/fordonsimport-och-ursprungskontroll/', 'guide',
            'مراحل کنترل منشأ خودرو و ثبت وسیله نقلیه وارداتی در سوئد.', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – صلاحیت حرفه\u200cای رانندگان',
            'https://www.transportstyrelsen.se/sv/vagtrafik/yrkestrafik/yrkesforarkompetens/for-forare/', 'guide',
            'شرایط آموزش پایه و دوره\u200cهای تکمیلی برای رانندگان حرفه\u200cای اتوبوس و کامیون (YKB).', 'Transportstyrelsen',
        ),
        (
            'Transportstyrelsen – مجوز رانندگی تاکسی',
            'https://www.transportstyrelsen.se/sv/vagtrafik/yrkestrafik/taxi/taxiforare/ansokan-om-taxiforarlegitimation/', 'guide',
            'راهنمای شرایط، مدارک و درخواست مجوز راننده تاکسی.', 'Transportstyrelsen',
        ),
        (
            'Polisen – اعتراض به جریمه پارکینگ عمومی',
            'https://polisen.se/lagar-och-regler/boter/parkeringsanmarkning/', 'government-service',
            'راهنمای پلیس برای درخواست اصلاح یا اعتراض به برگه جریمه رسمی پارکینگ؛ نه هزینه کنترل پارکینگ خصوصی.', 'Polisen',
        ),
        (
            'Transportstyrelsen – راهنمای مسافران تاکسی',
            'https://www.transportstyrelsen.se/sv/vagtrafik/yrkestrafik/taxi/taxikunder/', 'guide',
            'اطلاعات قیمت\u200cگذاری، بررسی نرخ و دریافت رسید برای سفر با تاکسی.', 'Transportstyrelsen',
        ),
        (
            'Norrtåg – قطارهای منطقه\u200cای شمال سوئد',
            'https://norrtag.se/', 'website',
            'جست\u200cوجوی سفر، خرید بلیت و بررسی زمان حرکت قطارهای منطقه\u200cای در شمال سوئد.', 'Norrtåg',
        ),
    ],
    'consumer-legal': [
        (
            'Konsumentverket – راهنمای مصرف\u200cکنندگان اداره حمایت از مصرف\u200cکننده',
            'https://www.konsumentverket.se/om-oss/vagledning-for-konsumenter/', 'government-service',
            'راهنمای رسمی درباره حقوق خرید، اعتراض و راه\u200cهای ارتباط با مشاوران.', 'Konsumentverket',
        ),
        (
            'Kommunal konsumentvägledning – مشاوره مصرف\u200cکننده در شهرداری',
            'https://www.konsumentverket.se/konsumentratt/kommunal-konsumentvagledning/', 'government-service',
            'جست\u200cوجوی مشاوره محلی بر اساس شهر یا کد پستی و آشنایی با خدمات شهرداری.', 'Konsumentverket',
        ),
        (
            'Ångerrätt – حق انصراف از خرید',
            'https://www.konsumentverket.se/konsumentratt-process/angerratt/', 'guide',
            'شرایط انصراف از خرید اینترنتی و تلفنی، روش اقدام و استثناها.', 'Konsumentverket',
        ),
        (
            'Reklamationsrätt – اعتراض بابت کالای معیوب',
            'https://www.konsumentverket.se/konsumentratt-process/reklamera-vara/', 'guide',
            'حقوق خریدار هنگام خرابی یا نقص کالا و پیگیری از فروشنده.', 'Konsumentverket',
        ),
        (
            'Reklamera felaktig tjänst – اعتراض بابت خدمات معیوب',
            'https://www.konsumentverket.se/konsumentratt-process/reklamera-tjanst/', 'guide',
            'راهنمای پیگیری خدمات نامناسب، از تعمیرات تا خدمات حرفه\u200cای.', 'Konsumentverket',
        ),
        (
            'Garanti – ضمانت کالا و خدمات',
            'https://www.konsumentverket.se/konsumentratt/garanti/', 'guide',
            'تفاوت ضمانت و حق قانونی اعتراض و شرایط استفاده از ضمانت.', 'Konsumentverket',
        ),
        (
            'Problem med kundtjänst – مشکل در تماس با خدمات مشتریان',
            'https://www.konsumentverket.se/konsumentratt/problem-med-kundtjanst/', 'guide',
            'در صورت عدم پاسخ شرکت، مسیرهای ثبت اعتراض و پیگیری درخواست را بشناسید.', 'Konsumentverket',
        ),
        (
            'Digitala tjänster – حقوق مصرف\u200cکننده خدمات دیجیتال',
            'https://www.konsumentverket.se/varor-och-tjanster/digitala-tjanster-och-digitalt-innehall/', 'guide',
            'حقوق خرید محتوای دیجیتال، نرم\u200cافزار، اشتراک و خدمات آنلاین.', 'Konsumentverket',
        ),
        (
            'Avtalsvillkorslagen – شرایط ناعادلانه قراردادها',
            'https://www.konsumentverket.se/lagar/avtalsvillkorslagen-konsument/', 'guide',
            'شناخت شروط قراردادی ناعادلانه و راه اعتراض به آن\u200cها.', 'Konsumentverket',
        ),
        (
            'Konsument Europa (ECC) – کمک در خرید از کشورهای اروپایی',
            'https://www.konsumentverket.se/omrade/konsument-europa-en-del-av-ecc-natverket/', 'government-service',
            'راهنمایی و در موارد واجد شرایط میانجی\u200cگری اختلاف با فروشندگان خارجی.', 'Konsumentverket',
        ),
        (
            'ARN – رسیدگی به اختلاف مصرف\u200cکننده با شرکت',
            'https://www.arn.se/konsument', 'government-service',
            'شرایط و روش درخواست بررسی اختلاف خرید توسط هیئت رسیدگی به شکایات مصرف\u200cکنندگان.', 'Allmänna reklamationsnämnden (ARN)',
        ),
        (
            'Konsumenternas Försäkringsbyrå – اعتراض به تصمیم شرکت بیمه',
            'https://www.konsumenternas.se/konsumentstod/klaga-angra-anmal/klaga-i-ett-forsakringsarende/', 'guide',
            'مراحل اعتراض، درخواست بررسی مجدد و مراجع بیرونی در اختلاف بیمه.', 'Konsumenternas Försäkringsbyrå',
        ),
        (
            'Konsumenternas Bank- och finansbyrå – مشاوره مستقل بانکی و مالی',
            'https://konsumenternasbankochfinansbyra.se/om-oss/konsumenternas-bank--och-finansbyra', 'website',
            'راهنمایی مستقل و رایگان درباره پرداخت، وام، پس\u200cانداز و مشکلات بانکی.', 'Konsumenternas Bank- och finansbyrå',
        ),
        (
            'Telekområdgivarna – مشاوره اختلاف تلفن و اینترنت',
            'https://telekomradgivarna.se/kontakta-oss/', 'online-service',
            'راهنمایی بی\u200cطرفانه و رایگان درباره قرارداد تلفن، اینترنت، تلویزیون و فیبر.', 'Telekområdgivarna',
        ),
        (
            'Konsumenternas Energimarknadsbyrå – مشاوره حقوق مصرف\u200cکننده انرژی',
            'https://www.energimarknadsbyran.se/om-oss/kontakta-oss/', 'online-service',
            'راهنمایی رایگان درباره قرارداد، قبض و اختلاف برق، گاز و گرمایش شهری.', 'Konsumenternas Energimarknadsbyrå',
        ),
        (
            'Advokatjouren – مشاوره اولیه رایگان وکیل',
            'https://www.advokatsamfundet.se/Anlita-en-advokat/Advokatjouren/', 'website',
            'معرفی مراکز مشاوره اولیه رایگان حدود پانزده دقیقه و شرایط محلی مراجعه.', 'Sveriges advokatsamfund',
        ),
        (
            'Sök advokat – جست\u200cوجوی وکیل متخصص',
            'https://www.advokatsamfundet.se/Sok-advokat/', 'online-service',
            'جست\u200cوجوی وکیل عضو کانون وکلای سوئد بر اساس شهر و حوزه حقوقی.', 'Sveriges advokatsamfund',
        ),
        (
            'Om rättshjälp – کمک هزینه حقوقی دولتی',
            'https://www.domstol.se/amnen/rattshjalp/vad-ar-rattshjalp-och-radgivning/om-rattshjalp/', 'guide',
            'شرایط کلی حمایت مالی دولتی برای هزینه مشاوره و نمایندگی حقوقی.', 'Sveriges Domstolar',
        ),
        (
            'Rådgivning enligt rättshjälpslagen – مشاوره حقوقی با تعرفه قانونی',
            'https://www.domstol.se/rattshjalpsmyndigheten/amnen/rattshjalp/vad-ar-rattshjalp-och-radgivning/radgivning-enligt-rattshjalpslagen/', 'guide',
            'راهنمای دریافت مشاوره طبق قانون کمک حقوقی با تعرفه مشخص و شرایط کاهش هزینه.', 'Sveriges Domstolar',
        ),
        (
            'Hur gör jag för att få rättshjälp? – درخواست کمک هزینه حقوقی',
            'https://www.domstol.se/amnen/rattshjalp/vad-ar-rattshjalp-och-radgivning/hur-gor-jag-for-att-fa-rattshjalp/', 'guide',
            'مراحل بررسی پوشش بیمه و درخواست حمایت مالی با کمک وکیل یا حقوقدان.', 'Sveriges Domstolar',
        ),
        (
            'Ansök om stämning – درخواست رسیدگی قضایی به اختلاف مالی',
            'https://www.domstol.se/rattshjalpsmyndigheten/amnen/tvist-om-pengar/ansok-om-stamning/', 'government-service',
            'فرم و مراحل ارائه دادخواست اختلاف مالی به دادگاه صالح.', 'Sveriges Domstolar',
        ),
        (
            'Så hanteras ett tvistemål i tingsrätten – مراحل رسیدگی به دعوای مدنی',
            'https://www.domstol.se/domstolsverket/amnen/tvist-om-pengar/sa-hanteras-ett-tvistemal-i-tingsratten/', 'guide',
            'توضیح روند دادگاه، سازش، پرونده\u200cهای مالی کوچک و هزینه\u200cهای احتمالی.', 'Sveriges Domstolar',
        ),
        (
            'Kronofogden – اعتراض به مطالبه نادرست بدهی',
            'https://kronofogden.se/nagon-har-krav-mot-dig/du-har-fatt-ett-krav-forelaggande/kravet-ar-fel---du-vill-invanda', 'government-service',
            'روش اعتراض به مطالبه نادرست و توجه به مهلت پاسخ به اداره اجرای احکام.', 'Kronofogden',
        ),
        (
            'Kommunal budget- och skuldrådgivning – مشاوره بدهی و بودجه خانوار',
            'https://www.konsumentverket.se/ekonomi/kommunal-budget-och-skuldradgivning/', 'government-service',
            'یافتن مشاوره بودجه و بدهی شهرداری محل سکونت برای سامان\u200cدهی مشکلات مالی.', 'Konsumentverket',
        ),
        (
            'DO – ثبت شکایت تبعیض',
            'https://www.do.se/diskriminerad/anmal-diskriminering', 'government-service',
            'راهنمای گزارش تبعیض به نهاد مقابله با تبعیض و نکات پیش از ثبت شکایت.', 'DO',
        ),
        (
            'JO – شکایت از عملکرد نهادهای دولتی',
            'https://www.jo.se/JO-anmalan/', 'government-service',
            'راهنمای شکایت به بازرس پارلمان درباره نحوه عملکرد دستگاه\u200cهای عمومی.', 'JO',
        ),
        (
            'IMY – شکایت بابت نقض حریم خصوصی داده\u200cها',
            'https://www.imy.se/privatperson/utfora-arenden/lamna-ett-klagomal/', 'government-service',
            'نحوه اعتراض به پردازش نادرست داده\u200cهای شخصی و ارائه مستندات به IMY.', 'IMY',
        ),
        (
            'Brottsoffermyndigheten – جبران خسارت قربانیان جرم',
            'https://www.brottsoffermyndigheten.se/sok-ersattning/brottsskadeersattning/', 'government-service',
            'شرایط درخواست جبران خسارت دولتی ناشی از جرم در موارد واجد شرایط.', 'Brottsoffermyndigheten',
        ),
        (
            'Brottsofferjouren – حمایت از قربانیان جرم به فارسی',
            'https://www.brottsofferjouren.se/stod/stod-pa-eget-sprak/', 'online-service',
            'راه ارتباط با خدمات حمایتی رایگان قربانیان، شاهدان و خانواده\u200cها با درخواست پشتیبانی به زبان فارسی.', 'Brottsofferjouren',
        ),
        (
            'Polisen – گزارش کلاهبرداری به پلیس',
            'https://polisen.se/bedragerier', 'government-service',
            'راه\u200cهای گزارش کلاهبرداری اینترنتی، تلفنی و مالی و اقدامات لازم پس از آن.', 'Polisen',
        ),
    ],
    'business-startup': [
        (
            'Verksamt – خدمات الکترونیکی کسب\u200cوکار در سوئد',
            'https://verksamt.se/tjanster', 'government-service',
            'دسترسی یکجا به خدمات دولتی ثبت و تغییر اطلاعات شرکت، چک\u200cلیست و ابزارهای مالی.', 'Verksamt',
        ),
        (
            'Välj företagsform – انتخاب نوع شرکت',
            'https://verksamt.se/starta-foretag/valj-foretagsform', 'guide',
            'مقایسه شرکت سهامی، کسب\u200cوکار انفرادی، شرکت تضامنی و سایر انواع کسب\u200cوکار.', 'Verksamt',
        ),
        (
            'Checklista för att starta företag – چک\u200cلیست راه\u200cاندازی کسب\u200cوکار',
            'https://verksamt.se/starta-foretag/checklista', 'online-service',
            'چک\u200cلیست متناسب با نوع فعالیت و نیازهای متقاضی برای آغاز کسب\u200cوکار.', 'Verksamt',
        ),
        (
            'Så skriver du en affärsplan – تدوین طرح کسب\u200cوکار',
            'https://verksamt.se/starta-foretag/forbered/affarsplan', 'guide',
            'راهنمای تنظیم طرح کسب\u200cوکار شامل ایده، بازار و برنامه عملیاتی.', 'Verksamt',
        ),
        (
            'Hitta tillstånd – جست\u200cوجوی مجوزهای کسب\u200cوکار',
            'https://verksamt.se/bransch/hitta-tillstand', 'online-service',
            'یافتن مجوز و الزامات احتمالی برای فعالیت در هر رشته.', 'Verksamt',
        ),
        (
            'Hitta rådgivning och finansiering – جست\u200cوجوی مشاوره و تأمین مالی',
            'https://verksamt.se/finansiering-radgivning/hitta-radgivning-och-finansiering', 'online-service',
            'پیدا کردن مشاوران و منابع حمایتی بر اساس محل فعالیت و نیاز شرکت.', 'Verksamt',
        ),
        (
            'Bolagsverket – ثبت شرکت سهامی در سوئد',
            'https://bolagsverket.se/foretag/aktiebolag/starta', 'guide',
            'مراحل ثبت شرکت سهامی، مدارک تأسیس و سرمایه اولیه.', 'Bolagsverket',
        ),
        (
            'Bolagsverket – راه\u200cاندازی کسب\u200cوکار انفرادی',
            'https://bolagsverket.se/foretag/enskildnaringsverksamhet/startaenskildnaringsverksamhet.821.html', 'guide',
            'راهنمای راه\u200cاندازی کسب\u200cوکار انفرادی و ثبت نام تجاری.', 'Bolagsverket',
        ),
        (
            'Skatteverket – آغاز و ثبت مالیاتی شرکت',
            'https://www.skatteverket.se/foretag/drivaforetag/startaochregistrera.4.58d555751259e4d661680006123.html', 'guide',
            'معرفی مسیر ثبت مالیاتی کسب\u200cوکار و خدمات اداره مالیات.', 'Skatteverket',
        ),
        (
            'F-skatt och FA-skatt – مالیات F و FA برای خوداشتغالان',
            'https://www.skatteverket.se/foretag/drivaforetag/startaochregistrera/fochfaskatt', 'guide',
            'شرایط درخواست F-skatt و FA-skatt و تکالیف مالیاتی خوداشتغالان.', 'Skatteverket',
        ),
        (
            'Skatteverket – ثبت شرکت برای مالیات بر ارزش افزوده',
            'https://www.skatteverket.se/foretag/moms/momsregistrering/registreradigformoms.4.deeebd105a602bfe38000256.html', 'guide',
            'شرایط و روش ثبت شرکت برای پرداخت و گزارش مالیات بر ارزش افزوده.', 'Skatteverket',
        ),
        (
            'Deklarera moms – نحوه اظهار مالیات بر ارزش افزوده',
            'https://www.skatteverket.se/foretag/moms/deklareramoms.4.7459477810df5bccdd480006935.html', 'government-service',
            'راهنمای ارسال اظهارنامه مالیات بر ارزش افزوده و دوره\u200cهای گزارش\u200cدهی.', 'Skatteverket',
        ),
        (
            'Skatteverket – ثبت به\u200cعنوان کارفرما',
            'https://www.skatteverket.se/foretagorganisationer/arbetsgivare/registrering.4.18e1b10334ebe8bc80003496.html', 'guide',
            'بررسی شرایط ثبت کارفرمایی پیش از پرداخت حقوق به کارکنان.', 'Skatteverket',
        ),
        (
            'Skatteverket – مسئولیت\u200cهای کارفرما',
            'https://www.skatteverket.se/foretag/arbetsgivare/arbetsgivarregistrering/dittansvarsomarbetsgivare.4.361dc8c15312eff6fd16ec2.html', 'guide',
            'تکالیف کارفرما در پرداخت حقوق، کسر مالیات و گزارش حق بیمه کارکنان.', 'Skatteverket',
        ),
        (
            'Hämta företagsinformation – بررسی وضعیت مالیاتی شرکت\u200cها',
            'https://www.skatteverket.se/hamtaforetagsinfo', 'government-service',
            'بررسی ثبت F-skatt، مالیات بر ارزش افزوده و کارفرمایی شرکت طرف قرارداد.', 'Skatteverket',
        ),
        (
            'Skatteverket – راهنمای شرکت\u200cهای خارجی در سوئد',
            'https://www.skatteverket.se/foretag/internationellt/utlandskaforetagisverige/guideforutlandskaforetag.4.676f4884175c97df419b5.html', 'guide',
            'مسیر مالیاتی شرکت\u200cهای مستقر در خارج از سوئد که در این کشور فعالیت می\u200cکنند.', 'Skatteverket',
        ),
        (
            'Att föra bok – راهنمای عملی حسابداری شرکت',
            'https://www.bfn.se/informationsmaterial/att-fora-bok/', 'guide',
            'راهنمای حسابداری، اسناد مالی، بودجه و تنظیم صورت\u200cهای مالی برای کسب\u200cوکارهای تازه\u200cکار.', 'Bokföringsnämnden',
        ),
        (
            'BFN – راهنماهای رسمی حسابداری و گزارش مالی',
            'https://www.bfn.se/informationsmaterial/vagledningar/', 'guide',
            'راهنماها و استانداردهای حسابداری برای انواع و اندازه\u200cهای مختلف شرکت.', 'Bokföringsnämnden',
        ),
        (
            'Arbetsförmedlingen – حمایت اداره کاریابی برای آغاز کسب\u200cوکار',
            'https://arbetsformedlingen.se/for-arbetssokande/extra-stod/stod-a-o/starta-eget-stod-till-start-av-naringsverksamhet', 'guide',
            'اطلاعات حمایت مشروط خوداشتغالی برای جویندگان کار واجد شرایط.', 'Arbetsförmedlingen',
        ),
        (
            'NyföretagarCentrum – مشاوره رایگان برای کارآفرینان نوپا',
            'https://nyforetagarcentrum.se/radgivning/', 'website',
            'مشاوره محرمانه و رایگان در زمینه ایده تجاری و آغاز کسب\u200cوکار در سراسر سوئد.', 'NyföretagarCentrum',
        ),
        (
            'Coompanion – راه\u200cاندازی کسب\u200cوکار تعاونی',
            'https://coompanion.se/coompanion/starta-foretag/', 'website',
            'مشاوره رایگان برای ایجاد شرکت مشارکتی، تعاونی یا کسب\u200cوکار اجتماعی.', 'Coompanion',
        ),
        (
            'Almi – تأمین مالی و وام کسب\u200cوکار',
            'https://www.almi.se/lan-finansiering/', 'website',
            'انواع وام و تأمین مالی برای شروع، توسعه و رشد شرکت؛ بر اساس شرایط و ارزیابی.', 'Almi',
        ),
        (
            'Vinnova – حمایت مالی از پروژه\u200cهای نوآورانه',
            'https://www.vinnova.se/sok-finansiering/', 'website',
            'اطلاع از فراخوان\u200cها، شرایط و مسیر درخواست حمایت مالی پروژه\u200cهای نوآورانه.', 'Vinnova',
        ),
        (
            'Drivhuset – مشاوره رایگان توسعه ایده تجاری',
            'https://drivhuset.se/boka-radgivning/om-var-radgivning/', 'website',
            'مشاوره حضوری یا آنلاین برای تبدیل ایده به کسب\u200cوکار و توسعه آن.', 'Drivhuset',
        ),
        (
            'SISP – فهرست مراکز رشد و پارک\u200cهای علم و فناوری',
            'https://www.sisp.se/medlemmar/', 'website',
            'جست\u200cوجوی مراکز رشد، شتاب\u200cدهنده\u200cها و محیط\u200cهای نوآوری بر اساس منطقه و زمینه فعالیت.', 'SISP',
        ),
        (
            'Tullverket – آغاز واردات تجاری',
            'https://www.tullverket.se/foretag/internationellhandel/importeravaror/borjaimportera.4.7928802816bd208774c2c7.html', 'guide',
            'راهنمای رسمی گمرک برای واردات تجاری کالا، مجوزها و اظهارنامه\u200cها.', 'Tullverket',
        ),
        (
            'Tullverket – آغاز صادرات تجاری',
            'https://www.tullverket.se/foretag/internationellhandel/exporteravaror/borjaexportera.4.7928802816bd208774c43f.html', 'guide',
            'راهنمای شروع صادرات، مجوزها و مدارک لازم در تجارت بین\u200cالمللی.', 'Tullverket',
        ),
        (
            'Tullverket – شناسه گمرکی EORI برای شرکت\u200cها',
            'https://www.tullverket.se/foretag/ansokochdeklarera/tillstandochregistreringar/eori.4.6ac2c843157b7beb007364.html', 'government-service',
            'بررسی نیاز و مسیر درخواست شناسه EORI برای فعالیت گمرکی در اتحادیه اروپا.', 'Tullverket',
        ),
        (
            'PRV – ثبت و حفاظت علامت تجاری',
            'https://www.prv.se/sv/varumarke/fyra-fordelar-med-ett-svenskt-varumarke/', 'guide',
            'راهنمای اداره ثبت اختراع و علائم تجاری سوئد درباره حفاظت از نام و علامت تجاری.', 'PRV',
        ),
    ],
    'culture-leisure': [
        (
            'Libris – جست\u200cوجوی کتابخانه\u200cهای سوئد',
            'https://bibdb.libris.kb.se/', 'online-service',
            'جست\u200cوجوی کتابخانه\u200cها بر اساس نام و شهر و دسترسی به نشانی و اطلاعات تماس.', 'Kungliga biblioteket / Libris',
        ),
        (
            'Världens bibliotek – کتابخانه جهانی؛ کتاب فارسی و دری',
            'https://varldensbibliotek.se/', 'online-service',
            'کتاب\u200cهای الکترونیکی و صوتی به زبان فارسی، دری و زبان\u200cهای دیگر؛ استفاده رایگان با ثبت حساب.', 'Världens bibliotek',
        ),
        (
            'Legimus – کتابخانه دیجیتال دسترس\u200cپذیر',
            'https://www.legimus.se/hjaelp/om-legimus/', 'guide',
            'راهنمای دریافت کتاب گویا و بریل برای افراد دارای ناتوانی مؤثر بر خواندن، از طریق کتابخانه.', 'Legimus',
        ),
        (
            'Stockholms stadsbibliotek – کتابخانه\u200cهای عمومی استکهلم',
            'https://biblioteket.stockholm.se/', 'website',
            'جست\u200cوجوی کتاب، دریافت خدمات کتابخانه و یافتن برنامه\u200cهای فرهنگی در استکهلم.', 'Stockholms stadsbibliotek',
        ),
        (
            'Göteborgs Stad – کتابخانه\u200cهای عمومی گوتنبرگ',
            'https://goteborg.se/wps/portal/start/uppleva-och-gora/bibliotek/hitta-biblioteken', 'government-service',
            'فهرست کتابخانه\u200cهای شهر، ساعات کار، نشانی و خدمات هر شعبه.', 'Göteborgs Stad',
        ),
        (
            'Malmö stad – کتابخانه\u200cهای مالمو',
            'https://malmo.se/biblioteken', 'government-service',
            'یافتن کتابخانه\u200cها، امانت کتاب، برنامه\u200cهای فرهنگی، کتاب الکترونیکی و خدمات مطالعه.', 'Malmö stad',
        ),
        (
            'Minabibliotek – کتابخانه\u200cهای منطقه اومئو',
            'https://minabibliotek.se/', 'online-service',
            'سامانه مشترک کتابخانه\u200cهای اومئو و چند کمون اطراف؛ جست\u200cوجو، تمدید و رزرو کتاب و برنامه\u200cها.', 'Minabibliotek',
        ),
        (
            'Sveriges Museer – فهرست موزه\u200cهای سوئد',
            'https://sverigesmuseer.se/medlemsforteckning/', 'guide',
            'فهرست موزه\u200cهای عضو انجمن سراسری برای یافتن مراکز تاریخی، هنری و علمی در سراسر کشور.', 'Sveriges Museer',
        ),
        (
            'Moderna Museet – موزه هنر مدرن استکهلم و مالمو',
            'https://www.modernamuseet.se/', 'website',
            'نمایشگاه\u200cهای هنر مدرن و معاصر، برنامه\u200cهای آموزشی و اطلاعات بازدید در دو شهر.', 'Moderna Museet',
        ),
        (
            'Nationalmuseum – موزه ملی هنر و طراحی سوئد',
            'https://www.nationalmuseum.se/', 'website',
            'مجموعه\u200cهای هنری و طراحی، نمایشگاه\u200cها، برنامه خانواده و شرایط بازدید در استکهلم.', 'Nationalmuseum',
        ),
        (
            'Världskulturmuseet – موزه فرهنگ\u200cهای جهان در گوتنبرگ',
            'https://www.varldskulturmuseet.se/', 'website',
            'شناخت فرهنگ\u200cها و میراث جهانی، نمایشگاه\u200cها و برنامه\u200cهای فرهنگی برای خانواده\u200cها.', 'Världskulturmuseet',
        ),
        (
            'Göteborgs konstmuseum – موزه هنر گوتنبرگ',
            'https://goteborgskonstmuseum.se/', 'website',
            'مجموعه آثار هنری، نمایشگاه\u200cها و کارگاه\u200cهای هنری، همراه با اطلاعات بازدید.', 'Göteborgs konstmuseum',
        ),
        (
            'Naturhistoriska riksmuseet – موزه ملی تاریخ طبیعی',
            'https://www.nrm.se/', 'website',
            'نمایشگاه\u200cهای طبیعت، جانوران و دایناسورها، برنامه\u200cهای علمی و خانوادگی در استکهلم.', 'Naturhistoriska riksmuseet',
        ),
        (
            'Bildmuseet Umeå – موزه هنر معاصر اومئو',
            'https://www.bildmuseet.umu.se/', 'website',
            'نمایشگاه\u200cهای هنر و فرهنگ دیداری با ورود رایگان؛ برنامه\u200cها و ساعات بازدید را بررسی کنید.', 'Bildmuseet',
        ),
        (
            'Ájtte – موزه فرهنگ سامی و طبیعت کوهستان',
            'https://www.ajtte.com/', 'website',
            'موزه یوکموک برای شناخت زندگی، تاریخ و فرهنگ مردم سامی و محیط کوهستانی شمال سوئد.', 'Ájtte',
        ),
        (
            'Kalmar läns museum – موزه استان کالمار',
            'https://kalmarlansmuseum.se/', 'website',
            'تاریخ و فرهنگ کالمار، نمایشگاه آثار تاریخی و فعالیت\u200cهای متنوع خانوادگی.', 'Kalmar läns museum',
        ),
        (
            'Dalarnas museum – موزه دالارنا در فالون',
            'https://dalarnasmuseum.se/', 'website',
            'آشنایی با میراث فرهنگی، باستان\u200cشناسی، هنر و سنت\u200cهای استان دالارنا.', 'Dalarnas museum',
        ),
        (
            'Kulturhuset Stadsteatern – خانه فرهنگ و تئاتر شهر استکهلم',
            'https://kulturhusetstadsteatern.se/', 'website',
            'برنامه\u200cهای تئاتر، موسیقی، سینما، نمایشگاه و فعالیت\u200cهای ادبی و خانوادگی.', 'Kulturhuset Stadsteatern',
        ),
        (
            'Riksteatern – شبکه تئاتر و هنرهای نمایشی سوئد',
            'https://www.riksteatern.se/', 'website',
            'جست\u200cوجوی نمایش، رقص، کنسرت و برنامه\u200cهای هنری سفرکننده در شهرهای مختلف سوئد.', 'Riksteatern',
        ),
        (
            'Skansen – موزه روباز اسکانسن',
            'https://www.skansen.se/', 'website',
            'آشنایی با تاریخ زندگی، معماری سنتی، حیوانات و جشن\u200cهای فرهنگی سوئد در استکهلم.', 'Skansen',
        ),
        (
            'Fritidsbanken – امانت رایگان وسایل ورزش و تفریح',
            'https://www.fritidsbanken.se/hitta-din-fritidsbank/', 'guide',
            'یافتن مرکز نزدیک برای امانت رایگان وسایل ورزشی و طبیعت\u200cگردی تا ۱۴ روز.', 'Fritidsbanken',
        ),
        (
            'Fritidskortet – کمک\u200cهزینه فعالیت اوقات فراغت کودکان',
            'https://www.fritidskortet.se/foralder/', 'government-service',
            'راهنمای دریافت و استفاده از حمایت مالی برای فعالیت منظم ورزشی، هنری و طبیعت\u200cگردی کودکان و نوجوانان واجد شرایط.', 'Fritidskortet',
        ),
        (
            'Kul i Malmö – فعالیت\u200cهای رایگان کودکان و نوجوانان در مالمو',
            'https://malmo.se/Kul-i-Malmo/', 'government-service',
            'تقویم فعالیت\u200cهای رایگان ورزشی، هنری و تفریحی کودکان و نوجوانان در سراسر مالمو.', 'Malmö stad',
        ),
        (
            'Friluftsfrämjandet – انجمن فعالیت\u200cهای طبیعت\u200cگردی سوئد',
            'https://www.friluftsframjandet.se/', 'website',
            'یافتن برنامه\u200cهای محلی پیاده\u200cروی، اسکی، طبیعت\u200cگردی و فعالیت خانوادگی؛ شرایط عضویت و هزینه هر برنامه متفاوت است.', 'Friluftsfrämjandet',
        ),
        (
            'Sveriges nationalparker – راهنمای پارک\u200cهای ملی سوئد',
            'https://www.sverigesnationalparker.se/sv', 'guide',
            'اطلاعات مسیرها، امکانات، شرایط بازدید و قوانین هر پارک ملی در سراسر سوئد.', 'Sveriges nationalparker',
        ),
        (
            'Naturkartan – نقشه طبیعت و مسیرهای سوئد',
            'https://www.naturkartan.se/sv', 'online-service',
            'نقشه و راهنمای مسیرهای پیاده\u200cروی، دوچرخه\u200cسواری، طبیعت حفاظت\u200cشده و امکانات محلی.', 'Naturkartan',
        ),
        (
            'Naturvårdsverket – حق همگانی دسترسی به طبیعت',
            'https://www.naturvardsverket.se/amnesomraden/allemansratten/', 'guide',
            'راهنمای رسمی درباره حقوق و مسئولیت\u200cها هنگام گردش، کمپینگ و حضور در طبیعت سوئد.', 'Naturvårdsverket',
        ),
        (
            'Fjällsäkerhetsrådet – راهنمای ایمنی کوهستان',
            'https://www.fjallsakerhetsradet.se/', 'guide',
            'توصیه\u200cهای ایمنی برای برنامه\u200cریزی سفر کوهستانی، آگاهی از هوا و شرایط فصلی.', 'Fjällsäkerhetsrådet',
        ),
        (
            'Visit Sweden – راهنمای گردشگری و سفر در سوئد',
            'https://visitsweden.com/', 'guide',
            'مرجع رسمی برای دیدنی\u200cهای فرهنگی و طبیعی، مقصدهای شهرها و مناطق و برنامه\u200cریزی سفر داخلی.', 'Visit Sweden',
        ),
    ],
}


def canonical_url(url):
    """Normalize common URL variants without merging distinct query parameters."""
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        # A malformed legacy URL must not break deployment or be modified.
        return '', url.strip(), ''
    host = (parsed.hostname or '').lower().removeprefix('www.')
    try:
        port = parsed.port
    except ValueError:
        port = None
    if port not in (None, 80, 443):
        host += f':{port}'
    # Case variants commonly occur in the Swedish service URLs; conservatively
    # skip them as duplicates while retaining the original stored URL.
    path = (parsed.path.rstrip('/') or '/').casefold()
    query = urlencode(sorted(
        (key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith('utm_') and key.lower() not in {'fbclid', 'gclid'}
    ))
    return host, path, query


def seed_links(apps, schema_editor):
    Category = apps.get_model('related_links', 'UsefulLinkCategory')
    ResourceType = apps.get_model('related_links', 'UsefulLinkResourceType')
    Link = apps.get_model('related_links', 'RelatedLink')
    db = schema_editor.connection.alias
    categories = Category.objects.using(db)
    links = Link.objects.using(db)
    types = dict(ResourceType.objects.using(db).values_list('slug', 'pk'))
    existing = {canonical_url(url) for url in links.values_list('url', flat=True)}

    for category_slug, rows in LINKS.items():
        category = categories.get(slug=category_slug)
        order = links.filter(category_id=category.pk).aggregate(highest=Max('order'))['highest'] or 0
        for title, url, resource, summary, source in rows:
            canonical = canonical_url(url)
            if canonical in existing:
                continue
            # URL-derived stable slug independent of row/order changes.
            identifier = sha256(repr(canonical).encode('utf-8')).hexdigest()[:14]
            host = canonical[0].replace(':', '-')
            slug = f'{category_slug}-{host.replace(".", "-")}-{identifier}'
            _, created = links.get_or_create(
                slug=slug, defaults={
                    'category_id': category.pk, 'resource_type_id': types[resource],
                    'title': title, 'url': url, 'short_description': summary,
                    'source_name': source, 'order': order + 1, 'is_active': True,
                },
            )
            if created:
                existing.add(canonical)
                order += 1


class Migration(migrations.Migration):
    dependencies = [('related_links', '0011_add_life_resource_categories')]
    operations = [migrations.RunPython(seed_links, migrations.RunPython.noop)]
