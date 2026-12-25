"""Common Swedish place names and their Persian spellings."""

from .search_text import normalize_search_text

CITY_ALIASES = {
    'umeå': ('Umeå', 'Umea', 'اومئو'),
    'karlstad': ('Karlstad', 'کارلستاد'),
    'solna': ('Solna', 'سولنا'),
    'saltsjöbaden': ('Saltsjöbaden', 'Saltsjobaden', 'سالتشوبادن'),
    'nacka': ('Nacka', 'ناکا'),
    'skara': ('Skara', 'اسکارا'),
    'online': ('آنلاین', 'Online', 'آن لاین'),
    'stockholm': ('Stockholm', 'استکهلم', 'استاکهلم'),
    'göteborg': ('Göteborg', 'Goteborg', 'Gothenburg', 'گوتنبرگ', 'یوتبوری', 'گوتنبورگ'),
    'malmö': ('Malmö', 'Malmo', 'مالمو', 'مالموئه'),
    'borås': ('Borås', 'Boras', 'بوروس', 'بوراس', 'بورُس'),
    'helsingborg': ('Helsingborg', 'هلسینگبورگ', 'هلسینبورگ', 'هلسینگبوری'),
    'linköping': ('Linköping', 'Linkoping', 'لینشوپینگ', 'لینکوپینگ'),
    'lund': ('Lund', 'لوند', 'لند'),
    'uppsala': ('Uppsala', 'اوپسالا', 'اپسالا', 'آپ‌سالا', 'اوپ‌سالا'),
    'västerås': ('Västerås', 'Vasteras', 'وستروس', 'وستراس'),
    'örebro': ('Örebro', 'Orebro', 'اوربرو', 'اوره‌برو', 'اُربرو'),
}
CITY_KEYS = {
    normalize_search_text(name): key
    for key, names in CITY_ALIASES.items()
    for name in names
}
