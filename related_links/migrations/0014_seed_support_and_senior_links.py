"""Seed curated resources after the three support and senior categories exist.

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
    'volunteer-associations': [
        (
            'Hitta volontäruppdrag – جست\u200cوجوی فرصت\u200cهای داوطلبی',
            'https://www.volontarbyran.org/uppdrag/sok', 'online-service',
            'جست\u200cوجوی فرصت\u200cهای کار داوطلبانه در سراسر سوئد با امکان فیلتر بر اساس مکان، نوع فعالیت و علاقه\u200cمندی.', 'Volontärbyrån',
        ),
        (
            'Stöd för ideella organisationer – حمایت از انجمن\u200cها در جذب داوطلب',
            'https://www.volontarbyran.org/for-organisationer', 'guide',
            'راهنمای انتشار فراخوان داوطلب، آموزش هماهنگ\u200cکنندگان و ابزارهای توسعه کار داوطلبانه برای سازمان\u200cها.', 'Volontärbyrån',
        ),
        (
            'Bli volontär – داوطلبی در صلیب سرخ سوئد',
            'https://www.rodakorset.se/bli-volontar/', 'guide',
            'یافتن فرصت\u200cهای داوطلبی در شهر محل زندگی، از کمک به سالمندان و آموزش زبان تا خدمات اجتماعی.', 'Svenska Röda Korset',
        ),
        (
            'Bli volontär i kris – داوطلبی برای کمک در بحران',
            'https://www.rodakorset.se/bli-volontar/bli-spontanfrivillig/', 'online-service',
            'ثبت علاقه\u200cمندی برای همکاری داوطلبانه در بحران\u200cهای محلی و دریافت اطلاع از نیازهای هماهنگ\u200cشده.', 'Svenska Röda Korset',
        ),
        (
            'Rädda Barnen – داوطلبی برای حقوق کودکان',
            'https://www.raddabarnen.se/medlem-och-volontar/bli-volontar/', 'guide',
            'راهنمای همکاری در حمایت از کودکان، کمک درسی و فعالیت\u200cهای اجتماعی؛ شامل شرایط، آموزش و بررسی سوابق لازم.', 'Rädda Barnen',
        ),
        (
            'IM – داوطلبی در سازمان کمک انسانی',
            'https://www.imsweden.org/engagera-dig/bli-volontar/', 'guide',
            'فرصت مشارکت در ادغام اجتماعی، کافه زبان، کمک درسی، فعالیت\u200cهای محلی و عدالت اجتماعی.', 'IM Individuell Människohjälp',
        ),
        (
            'I din stad – یافتن انجمن محلی IM',
            'https://www.imsweden.org/engagera-dig/i-din-stad/', 'guide',
            'فهرست گروه\u200cها و انجمن\u200cهای محلی IM در شهرهای مختلف، راه ارتباط و شرکت در برنامه\u200cهای محلی.', 'IM Individuell Människohjälp',
        ),
        (
            'Mentor Sverige – داوطلبی برای راهنمایی جوانان',
            'https://www.mentor.se/volontar/', 'guide',
            'اطلاعات برنامه\u200cهای منتورینگ حضوری و دیجیتال و روش مشارکت بزرگسالان در رشد و اعتمادبه\u200cنفس جوانان.', 'Mentor Sverige',
        ),
        (
            'Kompis Sverige – داوطلبی برای ایجاد پیوند اجتماعی',
            'https://kompissverige.se/volontararbete/', 'guide',
            'فرصت همراهی تازه\u200cواردان، برگزاری کافه زبان و فعالیت گروهی برای ایجاد ارتباط میان افراد با فرهنگ\u200cهای مختلف.', 'Kompis Sverige',
        ),
        (
            'Bli mattecoach – داوطلب آموزش ریاضی به نوجوانان',
            'https://www.mattecentrum.se/for-vuxna/bli-mattecoach', 'online-service',
            'معرفی و ثبت\u200cنام برای کمک داوطلبانه به یادگیری ریاضی کودکان و جوانان، حضوری یا دیجیتال بسته به برنامه.', 'Mattecentrum',
        ),
        (
            'Äldrekontakt – داوطلبی برای همراهی سالمندان',
            'https://www.aldrekontakt.se/volontar', 'guide',
            'کمک به کاهش تنهایی سالمندان از طریق همراهی، میزبانی دورهمی یا رانندگی؛ شرایط درخواست توضیح داده شده است.', 'Äldrekontakt',
        ),
        (
            'Frälsningsarmén – همکاری داوطلبانه با ارتش رستگاری',
            'https://www.fralsningsarmen.se/jobb/volontar-i-fralsningsarmen/', 'guide',
            'فرصت\u200cهای همکاری در خدمات انسانی این سازمان مسیحی و شرایط ثبت علاقه\u200cمندی برای فعالیت بلندمدت.', 'Frälsningsarmén',
        ),
        (
            'Erikshjälpen – داوطلبی در فروشگاه\u200cهای خیریه',
            'https://erikshjalpen.se/ge-av-din-tid/bli-volontar-pa-erikshjalpen-second-hand/', 'guide',
            'همکاری در فروشگاه\u200cهای دست\u200cدوم برای حمایت از حقوق کودکان و استفاده مجدد از کالاها؛ انتخاب زمان با هماهنگی فروشگاه.', 'Erikshjälpen',
        ),
        (
            'Naturskyddsföreningen – انجمن\u200cهای محلی حفاظت از طبیعت',
            'https://www.naturskyddsforeningen.se/engagera-dig/pa-din-ort/din-lokala-forening/', 'online-service',
            'یافتن گروه\u200cهای محیط زیستی در شهرها و استان\u200cها و مشارکت در فعالیت\u200cهای حفاظت از طبیعت و اقلیم.', 'Naturskyddsföreningen',
        ),
        (
            'Håll Sverige Rent – پاک\u200cسازی طبیعت و محیط شهری',
            'https://hsr.se/plocka-skrap', 'guide',
            'پیشنهادها و راهنمای فعالیت فردی یا گروهی برای جمع\u200cآوری زباله و کاهش آلودگی محیط زیست.', 'Håll Sverige Rent',
        ),
        (
            'Amnesty – مشارکت داوطلبانه در حقوق بشر',
            'https://amnesty.se/medlemmar/engagera-dig/', 'guide',
            'آشنایی با گروه\u200cهای محلی و شبکه\u200cهای حقوق بشری و امکان همکاری در فعالیت\u200cهای داوطلبانه.', 'Amnesty Sverige',
        ),
        (
            'Missing People – همکاری داوطلبانه در جست\u200cوجوی افراد مفقود',
            'https://www.missingpeople.se/engagera-dig/', 'guide',
            'روش مشارکت در جست\u200cوجوهای هماهنگ\u200cشده و پشتیبانی از سازمان غیرانتفاعی جست\u200cوجوی افراد مفقود؛ شرایط هر نقش را بررسی کنید.', 'Missing People Sweden',
        ),
        (
            'Maskrosbarn – مشارکت در حمایت از کودکان در شرایط دشوار خانوادگی',
            'https://maskrosbarn.org/for-vuxna/engagera-dig/', 'guide',
            'راه\u200cهای آشنایی با حمایت از کودکان در خانواده\u200cهای دارای مشکلات جدی و مشارکت، آموزش یا شبکه\u200cسازی برای بزرگسالان.', 'Maskrosbarn',
        ),
        (
            'Stockholms Stadsmission – داوطلبی در خدمات اجتماعی استکهلم',
            'https://www.stadsmissionen.se/engagemang/bli-volontar', 'guide',
            'فرصت همکاری در مراکز ملاقات، خدمات حمایتی، آموزش و فعالیت\u200cهای اجتماعی برای افراد آسیب\u200cپذیر.', 'Stockholms Stadsmission',
        ),
        (
            'Göteborgs Stadsmission – داوطلبی در خدمات اجتماعی گوتنبرگ',
            'https://www.stadsmissionen.org/ge-stod/bli-volontar/', 'guide',
            'همکاری منظم یا موردی بر اساس نیازهای محلی؛ اطلاعات ثبت علاقه\u200cمندی، مصاحبه و آموزش داوطلبان.', 'Göteborgs Stadsmission',
        ),
        (
            'Skåne Stadsmission – داوطلبی در خدمات اجتماعی اسکونه',
            'https://www.skanestadsmission.se/ge-stod/bli-volontar/', 'guide',
            'فرصت فعالیت در مراکز اجتماعی، توزیع غذا، فروشگاه\u200cهای خیریه و کارگاه\u200cهای خلاق در شهرهای اسکونه.', 'Skåne Stadsmission',
        ),
        (
            'Umeå Stadsmission – داوطلبی در خدمات اجتماعی اومئو',
            'https://umeastadsmission.se/bli-volontar/', 'guide',
            'راهنمای اعلام علاقه به همکاری در توزیع غذا، پشتیبانی عملی و فعالیت\u200cهای اجتماعی در اومئو.', 'Umeå Stadsmission',
        ),
        (
            'Uppsala Stadsmission – داوطلبی در خدمات اجتماعی اوپسالا',
            'https://uppsalastadsmission.se/ge-stod/volontar/', 'guide',
            'روش همکاری با خدمات اجتماعی اوپسالا بر اساس علاقه، تجربه و مهارت شخصی و آموزش داوطلبان.', 'Uppsala Stadsmission',
        ),
        (
            'Helsingborg – فرصت\u200cهای داوطلبی هلسینگبوری',
            'https://helsingborg.se/omsorg-och-stod/engagera-dig-som-volontar-i-helsingborg/', 'government-service',
            'سامانه رسمی کمون برای یافتن فرصت\u200cهای داوطلبی در فعالیت\u200cهای شهری و انجمن\u200cهای محلی.', 'Helsingborgs stad',
        ),
        (
            'Starta en ideell förening – راهنمای تأسیس انجمن غیرانتفاعی',
            'https://www.skatteverket.se/foreningar/driva/ideellforening/startaenideellforening.4.70ac421612e2a997f85800028338.html', 'government-service',
            'راهنمای رسمی تشکیل انجمن، تنظیم اساسنامه و صورت\u200cجلسه و درخواست شماره سازمانی در صورت نیاز.', 'Skatteverket',
        ),
        (
            'MUCF – کمک\u200cهزینه دولتی به انجمن\u200cها و طرح\u200cهای اجتماعی',
            'https://www.mucf.se/bidrag/statsbidrag', 'government-service',
            'اطلاعات کمک\u200cهزینه سازمانی و پروژه\u200cای برای انجمن\u200cهای واجد شرایط فعال در حوزه جوانان و جامعه مدنی.', 'MUCF',
        ),
        (
            'Allmänna arvsfonden – درخواست حمایت مالی صندوق میراث عمومی',
            'https://www.arvsfonden.se/ansok', 'government-service',
            'معرفی حمایت\u200cهای پروژه و مکان برای فعالیت\u200cهای مرتبط با کودکان، جوانان، سالمندان و افراد دارای معلولیت؛ شرایط را بررسی کنید.', 'Allmänna arvsfonden',
        ),
        (
            'Ideella Sverige – فهرست شبکه\u200cهای سازمان\u200cهای غیرانتفاعی',
            'https://www.ideellasverige.se/vara-medlemmar/', 'guide',
            'معرفی سازمان\u200cهای عضو برای ارتباط، شناخت انجمن\u200cهای جامعه مدنی و یافتن زمینه\u200cهای همکاری.', 'Ideella Sverige',
        ),
        (
            'Borås Stad – راهنمای انجمن\u200cها در بوروس',
            'https://www.boras.se/upplevaochgora/foreningsliv.4.461763c21582ce0434bb2b4.html', 'government-service',
            'راهنمای تأسیس و یافتن انجمن\u200cهای محلی، مقررات و دسترسی به حمایت\u200cها و خدمات شهرداری.', 'Borås Stad',
        ),
        (
            'Luleå – درخواست کمک\u200cهزینه انجمن\u200cها در لولئو',
            'https://sjalvservice.lulea.se/oversikt/overview/1014', 'government-service',
            'سامانه رسمی درخواست و پیگیری کمک\u200cهزینه انجمن\u200cهای کمون لولئو، همراه با الزامات ثبت و مدارک.', 'Luleå kommun',
        ),
    ],
    'social-support': [
        (
            'Om socialtjänsten – آشنایی با اداره خدمات اجتماعی سوئد',
            'https://www.socialstyrelsen.se/stod-i-livet/om-socialtjansten/', 'guide',
            'وظایف خدمات اجتماعی شهرداری، انواع حمایت و شیوه درخواست کمک یا مترجم.', 'Socialstyrelsen',
        ),
        (
            'Ekonomiskt stöd – کمک مالی و معیشتی شهرداری',
            'https://www.socialstyrelsen.se/stod-i-livet/ekonomiskt-stod/', 'guide',
            'شرایط عمومی درخواست کمک\u200cهزینه معیشت از شهرداری و مراحل رسیدگی.', 'Socialstyrelsen',
        ),
        (
            'Barn och familj – حمایت خدمات اجتماعی از کودک و خانواده',
            'https://www.socialstyrelsen.se/stod-i-livet/barn-och-familj', 'guide',
            'آشنایی با حمایت خانوادگی، مسئولیت\u200cهای خدمات اجتماعی، گزارش نگرانی و حق مترجم.', 'Socialstyrelsen',
        ),
        (
            'Funktionsnedsättning – خدمات اجتماعی برای افراد دارای معلولیت',
            'https://www.socialstyrelsen.se/stod-i-livet/funktionsnedsattning/', 'guide',
            'انواع خدمات شهرداری و حمایت\u200cهای مربوط به معلولیت طبق قوانین LSS و SoL.', 'Socialstyrelsen',
        ),
        (
            'Våldsutsatta i nära relation – حمایت از قربانیان خشونت خانوادگی',
            'https://www.socialstyrelsen.se/stod-i-livet/valdsutsatta/', 'guide',
            'نحوه دریافت حفاظت، اسکان امن و حمایت عملی و عاطفی از خدمات اجتماعی.', 'Socialstyrelsen',
        ),
        (
            'Vad gör socialtjänsten? – اداره خدمات اجتماعی چه کاری انجام می\u200cدهد؟ (فارسی)',
            'https://www.informationsverige.se/fa/om-sverige/att-bilda-familj-och-leva-med-barn-i-sverige/vad-gor-socialtjansten.html', 'guide',
            'توضیح فارسی وظایف خدمات اجتماعی، حقوق والدین و حمایت از کودک.', 'Länsstyrelserna / Informationsverige.se',
        ),
        (
            'Social service i din vardag – خدمات اجتماعی در زندگی روزمره به فارسی',
            'https://www.informationsverige.se/fa/om-sverige/att-forsorja-sig-och-utvecklas-i-sverige/social-service-i-din-vardag.html', 'guide',
            'راهنمای فارسی حمایت\u200cهای اجتماعی، خدمات رفاهی و کمک افراد دارای معلولیت.', 'Länsstyrelserna / Informationsverige.se',
        ),
        (
            'Om familjen behöver stöd – اگر خانواده نیاز به حمایت دارد (فارسی)',
            'https://www.informationsverige.se/fa/om-sverige/att-bilda-familj-och-leva-med-barn-i-sverige/om-familjen-behover-stod.html', 'guide',
            'معرفی کمک\u200cها و امکانات حمایتی خانواده و والدین به زبان فارسی.', 'Länsstyrelserna / Informationsverige.se',
        ),
        (
            'Kommuner, lista – فهرست شهرداری\u200cهای سوئد',
            'https://skr.se/kommunerochregioner/kommunerlista.8288.html', 'website',
            'یافتن وب\u200cسایت شهرداری محل سکونت برای تماس با واحد خدمات اجتماعی یا حمایت محلی.', 'SKR',
        ),
        (
            'MFoF – راهنمای حمایت از والدین هنگام جدایی',
            'https://www.mfof.se/familjeratt/stod-och-vagledning/information-for-foraldrar-vid-separation', 'guide',
            'آشنایی با گفت\u200cوگوی همکاری والدین، خدمات مشاوره خانواده و تماس با شهرداری.', 'MFoF',
        ),
        (
            'Prata med Bris – گفت\u200cوگوی حمایتی برای کودکان و نوجوانان',
            'https://www.bris.se/for-barn-och-unga/prata-med-oss/', 'online-service',
            'تماس رایگان و امکان گفت\u200cوگوی ناشناس با مشاوران برای افراد زیر ۱۸ سال.', 'Bris',
        ),
        (
            'Bris – خط حمایت والدین و بزرگسالان درباره کودکان',
            'https://www.bris.se/for-vuxna/bris-stodlinjer-for-vuxna-om-barn/', 'website',
            'دریافت راهنمایی برای نگرانی\u200cهای مرتبط با کودک و موقعیت\u200cهای دشوار خانواده.', 'Bris',
        ),
        (
            'Oberoende barnombud – نماینده مستقل برای حمایت از کودکان',
            'https://www.bris.se/for-barn-och-unga/prata-med-oss/barnombud/', 'online-service',
            'کمک به کودک برای شناخت حقوق و ارتباط با مدرسه، خدمات اجتماعی یا مراکز حمایتی.', 'Bris',
        ),
        (
            'Gruppstöd – گروه\u200cهای حمایتی کودکان و نوجوانان',
            'https://www.bris.se/for-barn-och-unga/prata-med-oss/gruppstod/', 'online-service',
            'معرفی گروه\u200cهای حمایتی کودکان و نوجوانان، از جمله افراد دارای تجربه جنگ و مهاجرت اجباری.', 'Bris',
        ),
        (
            'Majblomman – درخواست کمک\u200cهزینه کودکان از مجبلومان',
            'https://majblomman.se/sok-stod/sok-har/', 'online-service',
            'درخواست حمایت از هزینه\u200cهای مورد نیاز کودک در خانواده\u200cهایی با شرایط مالی دشوار.', 'Majblomman',
        ),
        (
            'Omvårdnadsbidrag – کمک\u200cهزینه مراقبت از کودک دارای معلولیت',
            'https://www.forsakringskassan.se/privatperson/familj-och-barn/barn-med-funktionsnedsattning-eller-behov-av-extra-stod/omvardnadsbidrag', 'government-service',
            'توضیح شرایط و مراحل درخواست کمک برای نیازهای اضافی مراقبت و نظارت بر کودک.', 'Försäkringskassan',
        ),
        (
            'Assistansersättning – کمک\u200cهزینه دستیار شخصی بزرگسالان',
            'https://www.forsakringskassan.se/privatperson/vuxen-med-funktionsnedsattning/assistansersattning/assistansersattning-for-vuxna', 'government-service',
            'راهنمای شرایط درخواست حمایت مالی دستیار شخصی برای افراد واجد شرایط.', 'Försäkringskassan',
        ),
        (
            'Anhöriglinjen – خط حمایت از مراقبان و بستگان',
            'https://anhorigasriksforbund.se/anhoriglinjen/', 'website',
            'حمایت و راهنمایی برای افرادی که از بیمار، سالمند یا فرد دارای معلولیت مراقبت می\u200cکنند.', 'Anhörigas Riksförbund',
        ),
        (
            'Kvinnofridslinjen – خط ملی حمایت از زنان خشونت\u200cدیده',
            'https://kvinnofridslinjen.se/', 'online-service',
            'تماس و چت حمایتی رایگان برای قربانیان خشونت و افراد نزدیک به آنان؛ اطلاعات تماس را در وب\u200cسایت بررسی کنید.', 'NCK / Uppsala universitet',
        ),
        (
            'Rätt att välja – حمایت در برابر خشونت و فشار ناموسی',
            'https://rattattvalja.se/fa-stod/', 'online-service',
            'گفت\u200cوگوی حمایتی برای هر فرد در معرض تهدید، کنترل یا خشونت به نام آبرو؛ امکان درخواست مترجم.', 'NCK / Uppsala universitet',
        ),
        (
            'Stödlinjen för män – خط حمایت از مردان خشونت\u200cدیده',
            'https://stodlinjenforman.se/', 'online-service',
            'پشتیبانی تلفنی و چت برای مردان قربانی خشونت در روابط نزدیک یا خشونت جنسی.', 'NCK / Uppsala universitet',
        ),
        (
            'Stödlinjen för transpersoner – حمایت افراد ترنس و غیردودویی خشونت\u200cدیده',
            'https://stodlinjenfortranspersoner.se/fa-stod/', 'online-service',
            'پشتیبانی تخصصی قربانیان خشونت، تهدید و آزار جنسی، همچنین راهنمایی نزدیکان.', 'NCK / Uppsala universitet',
        ),
        (
            'Hitta stöd – یافتن مراکز حمایت و اسکان امن',
            'https://www.unizonjourer.se/hitta-stod/', 'online-service',
            'جست\u200cوجوی مراکز محلی و خدمات حمایتی، با فیلترهای دسترسی و زبان مورد نیاز.', 'Unizon',
        ),
        (
            'Fempowerment – حمایت چندزبانه از زنان خشونت\u200cدیده',
            'https://www.unizonjourer.se/fempowerment/', 'website',
            'حمایت از زنان، دختران و افراد غیردودویی قربانی خشونت، با امکان کمک به زبان فارسی.', 'Fempowerment / Unizon',
        ),
        (
            'Ungarelationer.se – چت حمایتی جوانان درباره خشونت در رابطه',
            'https://ungarelationer.se/stod/chatt', 'online-service',
            'گفت\u200cوگوی تخصصی و ناشناس برای افراد تا ۲۵ سال درباره کنترل، تهدید و خشونت در روابط.', '1000 Möjligheter',
        ),
        (
            'Sveriges Stadsmissioner – یافتن کمک اجتماعی سازمان\u200cهای استادمیشن',
            'https://sverigesstadsmissioner.se/fa-stod/', 'website',
            'یافتن سازمان محلی برای کمک به افراد بی\u200cخانمان، کم\u200cدرآمد و دچار تنهایی یا مشکلات اجتماعی.', 'Sveriges Stadsmissioner',
        ),
        (
            'Röda Korset – فعالیت\u200cها و همبستگی اجتماعی صلیب سرخ',
            'https://www.rodakorset.se/var-hjalp-i-sverige/aktiviteter-och-gemenskap/', 'website',
            'یافتن فعالیت\u200cهای محلی، تمرین زبان، کمک درسی و راه\u200cهای ارتباط با دیگران.', 'Röda Korset',
        ),
        (
            'Trygga Barnen – حمایت کودکان خانواده\u200cهای درگیر اعتیاد',
            'https://www.tryggabarnen.org/', 'website',
            'حمایت کودکان و جوانان ۷ تا ۲۵ سال که در خانواده\u200cای با مشکل اعتیاد زندگی کرده\u200cاند.', 'Trygga Barnen',
        ),
        (
            'Viktiga telefonnummer – شماره\u200c تلفن\u200cهای مهم و اضطراری به فارسی',
            'https://www.krisinformation.se/information-pa-andra-sprak/persiska/viktiga-telefonnummer/', 'guide',
            'توضیح فارسی شماره\u200cهای ضروری و تفاوت شماره اضطراری با خدمات راهنمایی و اطلاع\u200cرسانی.', 'Myndigheten för civilt försvar / Krisinformation.se',
        ),
        (
            'Roks – جست\u200cوجوی مراکز حمایتی زنان و دختران',
            'https://roks.se/fa-stod/hitta-en-jour', 'online-service',
            'جست\u200cوجوی مراکز حمایت محلی از زنان، دختران و کودکان خشونت\u200cدیده.', 'Roks',
        ),
        (
            'ECPAT Vuxenstöd – راهنمای بزرگسالان برای مقابله با آزار جنسی آنلاین کودکان',
            'https://ecpat.se/vuxenstod/ecpat-vuxenstod-ger-rad-och-stod/', 'website',
            'دریافت راهنمایی درباره حمایت از کودکان در برابر آزار جنسی و انتشار تصاویر خصوصی.', 'ECPAT Sverige',
        ),
        (
            'Informationsverige – راهنمای دریافت کمک در برابر تهدید و خشونت به فارسی',
            'https://www.informationsverige.se/fa/jag-har-fatt-uppehallstillstand/hjalp-for-dig-som-har-varit-utsatt-for-hot-och-vald.html', 'guide',
            'مسیرهای کمک و حمایت برای قربانیان خشونت و تهدید به زبان فارسی.', 'Informationsverige.se',
        ),
    ],
    'retirement-seniors': [
        (
            'Så fungerar pensionssystemet – نظام بازنشستگی سوئد',
            'https://www.pensionsmyndigheten.se/forsta-din-pension/om-pensionssystemet/mer-om-pensionssystemet', 'guide',
            'آشنایی با ساختار بازنشستگی عمومی سوئد، شیوه محاسبه و عوامل مؤثر بر میزان مستمری.', 'Pensionsmyndigheten',
        ),
        (
            'Riktålder för allmän pension – سن مرجع بازنشستگی',
            'https://www.pensionsmyndigheten.se/ga-i-pension/planera-din-pension/pensionsaldrar-och-riktalder', 'guide',
            'محدوده سنی آغاز دریافت انواع مستمری و مزایای مرتبط بر اساس سال تولد.', 'Pensionsmyndigheten',
        ),
        (
            'Ansök om allmän pension – درخواست مستمری بازنشستگی',
            'https://www.pensionsmyndigheten.se/ga-i-pension/ansok-om-pension/ansok-om-allman-pension', 'government-service',
            'راهنما و مسیر رسمی ثبت درخواست دریافت بازنشستگی عمومی سوئد.', 'Pensionsmyndigheten',
        ),
        (
            'minPension – راهنمای پیش\u200cبینی مستمری بازنشستگی',
            'https://www.minpension.se/allt-om-pensioner/pensionsprognos/vad-ar-en-prognos', 'guide',
            'توضیح نحوه تفسیر پیش\u200cبینی میزان مستمری بازنشستگی و عوامل مؤثر بر آن.', 'minPension',
        ),
        (
            'Planera inför din pension – برنامه\u200cریزی بازنشستگی',
            'https://www.pensionsmyndigheten.se/ga-i-pension/planera-din-pension/planera-infor-din-pension', 'guide',
            'راهنمای تصمیم\u200cگیری درباره زمان و شیوه آغاز دریافت مستمری و برنامه\u200cریزی مالی پیش از بازنشستگی.', 'Pensionsmyndigheten',
        ),
        (
            'Garantipension – مستمری تضمینی',
            'https://www.pensionsmyndigheten.se/forsta-din-pension/sa-fungerar-pensionen/garantipension', 'guide',
            'توضیح شرایط برخورداری از مستمری تضمینی برای افراد واجد شرایط با سابقه درآمد بازنشستگی اندک.', 'Pensionsmyndigheten',
        ),
        (
            'Ansök om bostadstillägg – کمک\u200cهزینه مسکن بازنشستگان',
            'https://www.pensionsmyndigheten.se/for-pensionarer/ekonomiskt-stod/sa-fungerar-bostadstillagg/ansok-om-bostadstillagg', 'government-service',
            'شرایط و مسیر درخواست کمک\u200cهزینه مسکن از اداره بازنشستگی؛ با توجه به وضعیت اقامت، درآمد و دارایی.', 'Pensionsmyndigheten',
        ),
        (
            'Äldreförsörjningsstöd – کمک\u200cهزینه معیشت سالمندان',
            'https://www.pensionsmyndigheten.se/for-pensionarer/ekonomiskt-stod/ansok-om-aldreforsorjningsstod', 'government-service',
            'اطلاعات و مسیر درخواست کمک\u200cهزینه معیشتی برای سالمندان واجد شرایط با درآمد ناکافی.', 'Pensionsmyndigheten',
        ),
        (
            'När betalas din pension ut? – زمان پرداخت مستمری',
            'https://www.pensionsmyndigheten.se/for-pensionarer/nar-far-jag-mina-utbetalningar/nar-betalas-din-pension-ut', 'guide',
            'تقویم پرداخت مستمری، روش بررسی فیش پرداخت و اطلاعات حساب بانکی.', 'Pensionsmyndigheten',
        ),
        (
            'Så beskattas din pension – مالیات حقوق بازنشستگی',
            'https://www.skatteverket.se/privat/skatter/arbeteochinkomst/sabeskattasdinpension', 'guide',
            'راهنمای رسمی مالیات مستمری و ترکیب درآمد کار با بازنشستگی، از جمله مستمری دریافتی از خارج.', 'Skatteverket',
        ),
        (
            'Om du tidigare bott i ett annat land – سابقه زندگی یا کار خارج از سوئد',
            'https://www.pensionsmyndigheten.se/ga-i-pension/planera-din-pension/om-du-tidigare-bott-i-ett-annat-land-an-sverige', 'guide',
            'راهنمای درخواست مستمری کسانی که پیش\u200cتر در کشور دیگری زندگی یا کار کرده\u200cاند؛ شرایط بسته به کشور متفاوت است.', 'Pensionsmyndigheten',
        ),
        (
            'Pension utanför Sverige – دریافت مستمری هنگام اقامت خارج',
            'https://www.pensionsmyndigheten.se/for-pensionarer/pensionar-utanfor-sverige/du-som-ar-bosatt-utanfor-sverige', 'guide',
            'اطلاعات درباره ادامه پرداخت بخش\u200cهای مستمری در خارج از سوئد و شرایط وابسته به نوع مزایا و کشور محل اقامت.', 'Pensionsmyndigheten',
        ),
        (
            'Ansök om allmän pension när du bor utomlands – درخواست بازنشستگی از خارج',
            'https://www.pensionsmyndigheten.se/ga-i-pension/ansok-om-pension/ansok-om-svensk-allman-pension-nar-du-bor-i-ett-annat-land', 'government-service',
            'نحوه درخواست بازنشستگی عمومی سوئد برای افراد مقیم خارج از کشور.', 'Pensionsmyndigheten',
        ),
        (
            'Levnadsintyg – گواهی حیات بازنشستگان خارج از سوئد',
            'https://www.pensionsmyndigheten.se/for-pensionarer/pensionar-utanfor-sverige/levnadsintyg', 'government-service',
            'راهنمای ارائه گواهی حیات از خارج از سوئد برای تداوم پرداخت مزایای مشمول این الزام.', 'Pensionsmyndigheten',
        ),
        (
            'Avtalat – بازنشستگی شغلی بخش خصوصی',
            'https://www.avtalat.se/din-tjanstepension/', 'guide',
            'راهنمای بازنشستگی شغلی قراردادی بخش خصوصی، از جمله ITP و SAF-LO.', 'Avtalat',
        ),
        (
            'SPV – بازنشستگی شغلی کارکنان دولت',
            'https://www.spv.se/privatperson/statlig-tjanstepension/', 'website',
            'مرجع اطلاعات بازنشستگی شغلی کارکنان دولتی و گزینه\u200cهای مرتبط با دریافت آن.', 'SPV',
        ),
        (
            'KPA Pension – بازنشستگی شغلی شهرداری\u200cها و مناطق',
            'https://www.kpa.se/privatperson/', 'website',
            'اطلاعات و خدمات مستمری شغلی کارکنان شهرداری\u200cها و مناطق تحت پوشش این شرکت.', 'KPA Pension',
        ),
        (
            'Socialstyrelsen – خدمات اجتماعی سالمندان',
            'https://www.socialstyrelsen.se/stod-i-livet/aldre/', 'guide',
            'راهنمای ملی خدمات حمایتی، مراقبت در منزل، امنیت زندگی مستقل و حمایت از نزدیکان سالمند.', 'Socialstyrelsen',
        ),
        (
            'Äldreguiden – مقایسه خدمات مراقبت سالمندان',
            'https://aldreguiden.se/aldreguiden-soksida/', 'online-service',
            'ابزار مقایسه خدمات مراقبت در منزل و مراکز اقامتی سالمندان در کمون\u200cهای مختلف سوئد.', 'Socialstyrelsen',
        ),
        (
            '1177 Äldreomsorg – انواع خدمات نگهداری سالمندان',
            'https://www.1177.se/sa-fungerar-varden/olika-vardformer/aldreomsorg/', 'guide',
            'راهنمای انواع مراقبت در منزل، محل اقامت مخصوص سالمندان، هزینه و شیوه اعتراض به تصمیم شهرداری.', '1177',
        ),
        (
            'Bostadsanpassningsbidrag – کمک\u200cهزینه مناسب\u200cسازی منزل',
            'https://www.boverket.se/sv/babhandboken/for-dig-som-soker/vad-ar-bostadsanpassningsbidrag/', 'guide',
            'راهنمای کمک\u200cهزینه شهرداری برای تغییرات ضروری در منزل به دلیل محدودیت عملکردی یا معلولیت.', 'Boverket',
        ),
        (
            'Göteborgs Stad – مراکز دیدار سالمندان در گوتنبرگ',
            'https://goteborg.se/wps/portal/start/omsorg-och-stod/aldre/socialt-liv-och-aktiviteter/hitta-motesplatser-for-seniorer?serviceUrl=5704', 'website',
            'فهرست مراکز دیدار و فعالیت\u200cهای اجتماعی سالمندان در گوتنبرگ.', 'Göteborgs Stad',
        ),
        (
            'Stockholms stad – درخواست خدمات سالمندان در استکهلم',
            'https://aldreomsorg.stockholm/ansok-om-aldreomsorg', 'government-service',
            'مسیر رسمی ثبت درخواست کمک در منزل، خدمات مراقبتی و اقامت سالمندان در شهر استکهلم.', 'Stockholms stad',
        ),
        (
            'Göteborgs Stad – درخواست خدمات سالمندان در گوتنبرگ',
            'https://goteborg.se/wps/portal/start/omsorg-och-stod/aldre/vilket-stod-kan-du-fa/sa-ansoker-du-om-aldreomsorg', 'government-service',
            'راهنمای تماس با کارشناس شهرداری و تقاضای انواع حمایت و مراقبت سالمندان در گوتنبرگ.', 'Göteborgs Stad',
        ),
        (
            'Malmö stad Hemtjänst – کمک در منزل در مالمو',
            'https://malmo.se/Bo-och-leva/Stod-och-omsorg/Stod-i-hemmet/Hemtjanst.html', 'government-service',
            'اطلاعات کمک به سالمندان در نظافت، خرید، غذا، مراقبت شخصی و مسیر درخواست خدمات در مالمو.', 'Malmö stad',
        ),
        (
            'Polisen – پیشگیری از جرم و کلاهبرداری علیه سالمندان',
            'https://polisen.se/utsatt-for-brott/skydda-dig-mot-brott/brott-mot-aldre-och-personer-med-funktionsnedsattning/', 'guide',
            'توصیه\u200cهای رسمی پلیس برای محافظت سالمندان و افراد دارای معلولیت از کلاهبرداری، سرقت و شیوه گزارش جرم.', 'Polisen',
        ),
        (
            'Folkhälsomyndigheten – فعالیت بدنی در سالمندی',
            'https://www.folkhalsomyndigheten.se/vara-amnesomraden/fysisk-aktivitet-och-stillasittande/om-fysisk-aktivitet-och-stillasittande/varfor-ska-vi-framja-rorelse/fysisk-aktivitet-bland-aldre-personer/', 'guide',
            'اطلاعات علمی و توصیه\u200cهای عمومی درباره تحرک، تعادل و حفظ استقلال در سالمندی.', 'Folkhälsomyndigheten',
        ),
        (
            'PRO – انجمن سراسری بازنشستگان',
            'https://pro.se/', 'website',
            'سازمان مستقل بازنشستگان با انجمن\u200cهای محلی، فعالیت فرهنگی، دوره\u200cهای آموزشی و پیگیری حقوق سالمندان.', 'Pensionärernas riksorganisation',
        ),
        (
            'SPF Seniorerna – انجمن سالمندان سوئد',
            'https://www.spfseniorerna.se/', 'website',
            'انجمن ملی و محلی سالمندان برای فعالیت اجتماعی، ورزشی و پیگیری مسائل مرتبط با سالمندی.', 'SPF Seniorerna',
        ),
        (
            'SKPF Pensionärerna – شبکه انجمن\u200cهای بازنشستگان',
            'https://www.skpf.se/', 'website',
            'انجمنی مستقل و فراگیر برای بازنشستگان، با فعالیت\u200cهای محلی و حمایت از حقوق سالمندان.', 'SKPF Pensionärerna',
        ),
        (
            'SeniorNet Sweden – آموزش فناوری دیجیتال برای سالمندان',
            'https://seniornet.se/om-foreningar/', 'website',
            'فهرست انجمن\u200cهای محلی برای آموزش استفاده مطمئن از تلفن هوشمند، رایانه و خدمات دیجیتال.', 'SeniorNet Sweden',
        ),
        (
            'Mind Äldrelinjen – حمایت گفت\u200cوگویی سالمندان',
            'https://mind.se/stod-kunskap/prata-eller-chatta-med-volontar/aldrelinjen/', 'website',
            'اطلاعات تماس با خط حمایتی و گفت\u200cوگوی ناشناس برای سالمندانی که احساس تنهایی یا نیاز به هم\u200cصحبتی دارند.', 'Mind',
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
    dependencies = [('related_links', '0013_add_support_and_senior_categories')]
    operations = [migrations.RunPython(seed_links, migrations.RunPython.noop)]
