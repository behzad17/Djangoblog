"""Stable static URLs and responsive Cloudinary delivery for public images."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from cloudinary import CloudinaryResource
from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


def _file_digest(name):
    # The source tree is present in the Heroku slug. Fallback to collected
    # files for deployments which ship only STATIC_ROOT.
    filename = finders.find(name)
    if not filename:
        filename = Path(settings.STATIC_ROOT) / name
    try:
        return sha256(Path(filename).read_bytes()).hexdigest()[:16]
    except OSError:
        return ""


@lru_cache(maxsize=256)
def _production_digest(name):
    return _file_digest(name)


@register.simple_tag
def versioned_static(name):
    """Reuse the URL until the actual file changes (not until the next request)."""
    url = static(name)
    digest = _file_digest(name) if settings.DEBUG else _production_digest(name)
    if not digest:
        return url
    return f"{url}{'&' if '?' in url else '?'}v={digest}"


# The sizes represent the existing CSS layouts, not changes to their dimensions.
IMAGE_PROFILES = {
    "tiny": ((96, 192, 288), "72px", 192),
    "mobile_thumb": ((64, 128, 192), "64px", 128),
    "avatar": ((128, 256, 384), "130px", 256),
    "link": ((120, 240, 360), "112px", 240),
    "home_event": ((240, 360, 540, 810), "(max-width: 349px) 78vw, 272px", 540),
    "home_ad": ((160, 240, 360, 540, 720), "(max-width: 767px) 40vw, (max-width: 1199px) 16vw, 200px", 360),
    "event": ((320, 480, 640, 960), "(max-width: 767px) 90vw, (max-width: 1199px) 28vw, 300px", 640),
    "card": ((240, 360, 540, 810, 1080), "(max-width: 575px) 90vw, (max-width: 991px) 42vw, 300px", 540),
    "post_detail": ((240, 360, 540, 810, 1080), "(max-width: 767px) 90vw, 250px", 540),
    "photo": ((480, 720, 1080, 1440), "(max-width: 767px) 95vw, 900px", 1080),
}


def secure_media_url(value):
    """Upgrade only known Cloudinary delivery URLs; preserve other sources."""
    try:
        url = getattr(value, "url", value)
    except Exception:
        return ""
    if not url:
        return ""
    url = str(url)
    try:
        parts = urlsplit(url)
        if parts.scheme == "http" and parts.hostname == "res.cloudinary.com":
            return urlunsplit(parts._replace(scheme="https"))
    except ValueError:
        pass
    return url


def _optimized(value, width):
    if not isinstance(value, CloudinaryResource):
        return ""
    # Do not synthesize URLs for private/authenticated or non-image resources.
    if value.type not in (None, "upload") or value.resource_type not in (None, "image"):
        return ""
    try:
        return value.build_url(
            secure=True, crop="scale", width=width,
            fetch_format="auto", quality="auto",
        )
    except Exception:
        return ""


@register.simple_tag
def responsive_image_attrs(value, profile="card"):
    """Emit src, srcset and sizes while keeping non-Cloudinary/local fallback."""
    original = secure_media_url(value)
    widths, sizes, default_width = IMAGE_PROFILES[profile]
    default = _optimized(value, default_width)
    if not default:
        return format_html('src="{}"', original or static("images/default.jpg"))
    candidates = [(width, _optimized(value, width)) for width in widths]
    if not all(url for _, url in candidates):
        return format_html('src="{}"', default)
    srcset = ", ".join(f"{url} {width}w" for width, url in candidates)
    return format_html('src="{}" srcset="{}" sizes="{}"', default, srcset, sizes)
