"""Replace the unused Public Figures directory with a curated Swedish housing directory.

The URLs were checked against first-party site search results on 2026-12-23.
No network requests are made during migrations. Preserve any legacy records.
"""

from django.db import migrations


# slug, display title, source URL, resource type, Persian summary, source name
HOUSING_LINKS = [
    (
        "housing-boplats-vast", "Boplats Väst",
        "https://boplats.se/", "online-service",
        "صف و جست‌وجوی مسکن اجاره‌ای در گوتنبرگ و مناطق غرب سوئد.", "Boplats Väst",
    ),
    (
        "housing-stockholm-bostadsformedling", "Bostadsförmedlingen i Stockholm",
        "https://bostad.stockholm.se/sa-gar-det-till/vagen-till-en-bostad/sok-bostad/", "online-service",
        "سامانه جست‌وجو و ثبت علاقه‌مندی برای مسکن اجاره‌ای در منطقه استکهلم.", "Bostadsförmedlingen i Stockholm",
    ),
    (
        "housing-boplats-syd", "Boplats Syd",
        "https://www.boplatssyd.se/sa-fungerar-det", "online-service",
        "راهنمای ثبت‌نام در صف و جست‌وجوی مسکن اجاره‌ای در جنوب سوئد.", "Boplats Syd",
    ),
    (
        "housing-uppsala-bostadsformedling", "Uppsala Bostadsförmedling",
        "https://www.bostad.uppsala.se/", "online-service",
        "صف مسکن و آگهی‌های آپارتمان‌های اجاره‌ای در اوپسالا.", "Uppsala Bostadsförmedling",
    ),
    (
        "housing-homeq", "HomeQ",
        "https://www.homeq.se/", "online-service",
        "جست‌وجوی قراردادهای اجاره مستقیم از موجران مختلف در سراسر سوئد.", "HomeQ",
    ),
    (
        "housing-qasa", "Qasa",
        "https://qasa.com/se/sv", "online-service",
        "بازار آنلاین اجاره و واگذاری مسکن، از جمله اجاره دست‌دوم.", "Qasa",
    ),
    (
        "housing-bostadsportal", "BostadsPortal",
        "https://bostadsportal.se/", "online-service",
        "جست‌وجوی خانه، آپارتمان و اتاق اجاره‌ای در شهرهای مختلف سوئد.", "BostadsPortal",
    ),
    (
        "housing-samtrygg", "Samtrygg",
        "https://www.s.samtrygg.se/hitta-bostad/", "online-service",
        "سامانه یافتن مسکن اجاره‌ای و اجاره دست‌دوم؛ شرایط و هزینه‌های خدمات را بررسی کنید.", "Samtrygg",
    ),
    (
        "housing-hyresgastforeningen-directory", "Hyresgästföreningen – فهرست موجران",
        "https://www.hyresgastforeningen.se/om-oss/hyresvardar/hyresvardar/", "guide",
        "فهرست موجران خصوصی و شهری برای یافتن شرکت‌های مسکن در شهر مورد نظر.", "Hyresgästföreningen",
    ),
    (
        "housing-hyresgastforeningen-legal", "Hyresgästföreningen – حقوق مستأجران",
        "https://www.hyresgastforeningen.se/om-oss/vad-vi-gor/hyresjuridisk-radgivning_och_bitrade/", "guide",
        "اطلاعات درباره مشاوره حقوقی اتحادیه مستأجران و حمایت در اختلاف‌های مربوط به اجاره.", "Hyresgästföreningen",
    ),
    (
        "housing-domstol-andrahand", "Sveriges Domstolar – اجاره دست‌دوم",
        "https://www.domstol.se/amnen/hyra-bostadsratt-och-arrende/hyra-av-bostad-och-lokal/hyra-i-andra-hand/hyra-ut-bostad-i-andra-hand/", "guide",
        "راهنمای رسمی درباره واگذاری مسکن اجاره‌ای به شخص دیگر و دریافت مجوز.", "Sveriges Domstolar",
    ),
    (
        "housing-domstol-skalig-hyra", "Sveriges Domstolar – اجاره‌بهای معقول",
        "https://www.domstol.se/amnen/hyra-bostadsratt-och-arrende/hyra-av-bostad-och-lokal/hyra-i-andra-hand/skalig-hyra-vid-uthyrning-av-bostad/", "guide",
        "اطلاعات رسمی درباره قواعد تعیین اجاره‌بها در اجاره دست‌دوم.", "Sveriges Domstolar",
    ),
    (
        "housing-informationsverige", "Informationsverige – راهنمای مسکن",
        "https://www.informationsverige.se/sv/om-sverige/att-bo-i-sverige/hur-bor-manniskor.html", "guide",
        "آشنایی با انواع مسکن در سوئد و روش‌های پیدا کردن محل سکونت.", "Informationsverige.se",
    ),
    (
        "housing-forsakringskassan", "Försäkringskassan – کمک‌هزینه مسکن",
        "https://www.forsakringskassan.se/privatperson/rakna-pa-bostadsbidrag", "government-service",
        "ابزار رسمی محاسبه تقریبی کمک‌هزینه مسکن و بررسی شرایط آن.", "Försäkringskassan",
    ),
    (
        "housing-ssf-housing-fraud", "SSF – پیشگیری از کلاهبرداری مسکن",
        "https://www.stoldskyddsforeningen.se/privat/sakerhetsguider/bedrageri/bostadsbedragerier/", "guide",
        "توصیه‌های انجمن پیشگیری از سرقت برای شناسایی و جلوگیری از کلاهبرداری در اجاره مسکن.", "SSF Stöldskyddsföreningen",
    ),
    (
        "housing-sveriges-allmannytta", "Sveriges Allmännytta",
        "https://www.sverigesallmannytta.se/medlemmar/", "guide",
        "فهرست اعضای سازمان شرکت‌های مسکن عمومی سوئد؛ راهی برای شناسایی موجران محلی.", "Sveriges Allmännytta",
    ),
    (
        "housing-boverket", "Boverket",
        "https://www.boverket.se/sv/samhallsplanering/bostadsmarknad/bostadsmarknaden/bostadsmarknadsenkaten/kommunernas-verktyg/bostadsformedling-och-fortur/", "government-service",
        "اطلاعات اداره ملی مسکن درباره سامانه‌های واگذاری مسکن، خدمات و ابزارهای شهرداری‌ها.", "Boverket",
    ),
    (
        "housing-hemnet", "Hemnet",
        "https://www.hemnet.se/", "online-service",
        "سایت جست‌وجوی خانه و آپارتمان برای خرید و مشاهده قیمت‌های معامله‌شده.", "Hemnet",
    ),
    (
        "housing-booli", "Booli",
        "https://www.booli.se/sok/till-salu", "online-service",
        "جست‌وجوی املاک برای فروش و آشنایی با بازار مسکن سوئد.", "Booli",
    ),
    (
        "housing-konsumentverket-house", "Konsumentverket – خرید خانه",
        "https://www.konsumentverket.se/varor-och-tjanster/kopa-hus-tips/", "guide",
        "راهنمای رسمی مصرف‌کنندگان برای نکات مهم هنگام خرید خانه.", "Konsumentverket",
    ),
    (
        "housing-konsumentverket-apartment", "Konsumentverket – خرید Bostadsrätt",
        "https://www.konsumentverket.se/varor-och-tjanster/kopa-bostadsratt-tips/", "guide",
        "راهنمای خرید حق سکونت در آپارتمان تعاونی (Bostadsrätt) و مواردی که باید بررسی شوند.", "Konsumentverket",
    ),
    (
        "housing-lantmateriet", "Lantmäteriet – ثبت مالکیت",
        "https://www.lantmateriet.se/sv/fastighet-och-mark/kopa-aga-salja-eller-ge-bort/ansok-om-lagfart", "government-service",
        "اطلاعات رسمی و درخواست ثبت مالکیت ملک (Lagfart).", "Lantmäteriet",
    ),
    (
        "housing-boras-bostader", "Bostäder i Borås – بوروس",
        "https://www.bostaderiboras.se/sok-ledigt/lagenheter/", "online-service",
        "جست‌وجوی آپارتمان‌های اجاره‌ای شرکت مسکن بوروس.", "Bostäder i Borås",
    ),
    (
        "housing-bostadsbolaget", "Bostadsbolaget – گوتنبرگ",
        "https://bostadsbolaget.se/uthyrning/sa-har-soker-du-lagenhet/", "website",
        "راهنمای درخواست آپارتمان‌های اجاره‌ای این شرکت مسکن گوتنبرگ.", "Bostadsbolaget",
    ),
    (
        "housing-molndalsbostader", "Mölndalsbostäder – مولندال",
        "https://molndalsbostader.se/kundservice/sok-ledigt/att-soka-bostad", "website",
        "اطلاعات پیدا کردن و درخواست مسکن اجاره‌ای در مولندال.", "Mölndalsbostäder",
    ),
    (
        "housing-partillebo", "Partillebo – پارتیله",
        "https://www.partillebo.se/sok-ledigt/soka-bostad/", "website",
        "راهنمای جست‌وجوی مسکن اجاره‌ای شرکت مسکن پارتیله.", "Partillebo",
    ),
    (
        "housing-eidar", "Eidar – ترولهتان",
        "https://www.eidar.se/bostad/jag-soker-ledigt/sa-har-soker-du-bostad/", "website",
        "راهنمای درخواست مسکن از شرکت Eidar در ترولهتان.", "Eidar",
    ),
    (
        "housing-obo", "ÖBO – اوربرو",
        "https://www.obo.se/sok-ledigt/", "online-service",
        "جست‌وجوی خانه و آپارتمان اجاره‌ای شرکت مسکن اوربرو.", "ÖBO",
    ),
    (
        "housing-bostaden-umea", "Bostaden – اومئو",
        "https://www.bostaden.umea.se/sok-ledigt/", "online-service",
        "فهرست و جست‌وجوی مسکن اجاره‌ای شرکت Bostaden در اومئو.", "Bostaden i Umeå",
    ),
    (
        "housing-mimer", "Mimer – وستروس",
        "https://www.mimer.nu/", "website",
        "وب‌سایت شرکت مسکن وستروس و خدمات یافتن مسکن اجاره‌ای.", "Mimer",
    ),
    (
        "housing-stangastaden", "Stångåstaden – لینشوپینگ",
        "https://www.stangastaden.se/sokledigt/", "online-service",
        "مشاهده آپارتمان‌های اجاره‌ای و اطلاعات درخواست مسکن در لینشوپینگ.", "Stångåstaden",
    ),
    (
        "housing-hyresbostader", "Hyresbostäder – نورشوپینگ",
        "https://hyresbostader.se/", "website",
        "وب‌سایت شرکت مسکن اجاره‌ای نورشوپینگ و آگهی‌های موجود.", "Hyresbostäder i Norrköping",
    ),
    (
        "housing-helsingborgshem", "Helsingborgshem – هلسینگبوری",
        "https://helsingborgshem.se/ledigt/lagenhet", "online-service",
        "جست‌وجوی خانه‌های اجاره‌ای شرکت مسکن هلسینگبوری.", "Helsingborgshem",
    ),
    (
        "housing-lkf", "LKF – لوند",
        "https://www.lkf.se/ledigt/lagenhet", "online-service",
        "فهرست آپارتمان‌های اجاره‌ای شرکت مسکن شهری لوند.", "LKF",
    ),
    (
        "housing-hfab", "HFAB – هالمستاد",
        "https://www.hfab.se/hitta-ledigt/", "online-service",
        "یافتن مسکن اجاره‌ای و آشنایی با صف مسکن در هالمستاد.", "HFAB",
    ),
    (
        "housing-gavlegardarna", "Gavlegårdarna – یوله",
        "https://www.gavlegardarna.se/sok-ledigt/", "online-service",
        "سامانه جست‌وجوی مسکن اجاره‌ای در یوله.", "Gavlegårdarna",
    ),
    (
        "housing-vatterhem", "Vätterhem – یونشوپینگ",
        "https://www.vatterhem.se/fraagor-och-svar/foer-dig-som-soeker-bostad/var-hittar-jag-lediga-laegenheter", "website",
        "راهنمای یافتن آپارتمان‌های اجاره‌ای شرکت مسکن یونشوپینگ.", "Vätterhem",
    ),
    (
        "housing-lulebo", "Lulebo – لولئو",
        "https://www.lulebo.se/artikel/gor-intesseanmalan", "website",
        "راهنمای ثبت علاقه‌مندی برای مسکن اجاره‌ای در لولئو.", "Lulebo",
    ),
    (
        "housing-mitthem", "Mitthem – سوندسوال",
        "https://www.mitthem.se/ledigt/lagenhet", "online-service",
        "فهرست آپارتمان‌های اجاره‌ای شرکت مسکن سوندسوال.", "Mitthem",
    ),
    (
        "housing-svenska-bostader", "Svenska Bostäder – استکهلم",
        "https://www.svenskabostader.se/uthyres/hyra-bostad/", "website",
        "اطلاعات اجاره مسکن از یکی از شرکت‌های مسکن استکهلم.", "Svenska Bostäder",
    ),
    (
        "housing-mkb", "MKB – مالمو",
        "https://www.mkbfastighet.se/", "website",
        "وب‌سایت شرکت مسکن شهری مالمو، با اطلاعات مناطق و مسکن‌های اجاره‌ای.", "MKB Fastighet",
    ),
    (
        "housing-sgs", "SGS Studentbostäder – گوتنبرگ",
        "https://sgs.se/soka-bostad/", "online-service",
        "ثبت‌نام و راهنمای درخواست مسکن دانشجویی در گوتنبرگ.", "SGS Studentbostäder",
    ),
    (
        "housing-sssb", "SSSB – استکهلم",
        "https://www.sssb.se/hitta-din-studentbostad-i-stockholm/", "online-service",
        "اطلاعات و جست‌وجوی مسکن دانشجویی در استکهلم.", "Stockholms studentbostäder",
    ),
    (
        "housing-af-bostader", "AF Bostäder – لوند",
        "https://www.afbostader.se/lediga-bostader/", "online-service",
        "جست‌وجوی مسکن دانشجویی در لوند.", "AF Bostäder",
    ),
    (
        "housing-rikshem", "Rikshem",
        "https://www.rikshem.se/bo-hos-oss/vara-omraden/", "website",
        "اطلاعات مناطق و مسکن‌های اجاره‌ای شرکت Rikshem در شهرهای مختلف سوئد.", "Rikshem",
    ),
    (
        "housing-heimstaden", "Heimstaden",
        "https://heimstaden.com/se/har-finns-vara-lagenheter/", "website",
        "اطلاعات شهرها و خانه‌های اجاره‌ای ارائه‌شده توسط Heimstaden.", "Heimstaden",
    ),
    (
        "housing-stena-fastigheter", "Stena Fastigheter – مالمو",
        "https://www.stenafastigheter.se/bostader/hyra-bostad/hyra-lagenhet-malmo/", "website",
        "راهنمای یافتن مسکن اجاره‌ای این شرکت در مالمو و مناطق اطراف.", "Stena Fastigheter",
    ),
]


def seed_housing_category(apps, schema_editor):
    Category = apps.get_model("related_links", "UsefulLinkCategory")
    ResourceType = apps.get_model("related_links", "UsefulLinkResourceType")
    Link = apps.get_model("related_links", "RelatedLink")
    db = schema_editor.connection.alias
    categories = Category.objects.using(db)
    links = Link.objects.using(db)

    previous = categories.filter(slug="public-figures").first()
    category, _ = categories.get_or_create(
        slug="housing",
        defaults={
            "name_en": "Housing & Rentals",
            "name_fa": "مسکن و اجاره‌خانه",
            "icon": "bi-house-door",
            "description": (
                "منابع کاربردی برای جست‌وجوی مسکن، صف‌های مسکن، اجاره مستقیم و دست‌دوم، "
                "مسکن دانشجویی، خرید خانه و حقوق مستأجران در سوئد."
            ),
            "display_order": previous.display_order if previous else 12,
            "is_active": True,
        },
    )
    # Do not destroy or repurpose any existing Public Figures link.
    categories.filter(slug="public-figures").update(is_active=False)
    categories.filter(pk=category.pk).update(is_active=True)

    resource_types = {
        row.slug: row.pk for row in ResourceType.objects.using(db).filter(
            slug__in={item[3] for item in HOUSING_LINKS}
        )
    }

    for order, (slug, title, url, resource, summary, source) in enumerate(HOUSING_LINKS, 1):
        # Preserve any existing editorial records rather than overwriting them.
        if links.filter(category_id=category.pk, url=url).exists():
            continue
        links.get_or_create(
            slug=slug,
            defaults={
                "category_id": category.pk,
                "resource_type_id": resource_types[resource],
                "title": title,
                "url": url,
                "short_description": summary,
                "source_name": source,
                "order": order,
                "is_active": True,
            },
        )


def restore_public_figures(apps, schema_editor):
    # Reversing restores the old card without deleting any housing links
    # or changing links that editors may have added since the migration.
    categories = apps.get_model("related_links", "UsefulLinkCategory").objects.using(
        schema_editor.connection.alias
    )
    categories.filter(slug="housing").update(is_active=False)
    categories.filter(slug="public-figures").update(is_active=True)


class Migration(migrations.Migration):
    dependencies = [
        ("related_links", "0009_increase_short_description_length"),
    ]

    operations = [
        migrations.RunPython(seed_housing_category, restore_public_figures),
    ]
