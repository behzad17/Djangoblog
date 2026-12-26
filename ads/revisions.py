from datetime import date
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import Ad, AdRevision, AdRevisionImage, AdGalleryImage
from .gallery import MAX_GALLERY_IMAGES, validate_uploaded_image
from .forms import AdForm

def ids_from_post(value):
    return list(dict.fromkeys(int(item) for item in value.split(",") if item.strip().isdigit()))

@transaction.atomic
def stage_revision(ad, form, post, files):
    live = Ad.objects.select_for_update().get(pk=ad.pk)
    if live.revisions.filter(status="pending").exists():
        raise ValidationError("یک ویرایش در انتظار بررسی دارید. لطفاً منتظر نتیجه بمانید.")
    existing = set(live.gallery_images.values_list("id", flat=True))
    deleted = [i for i in ids_from_post(post.get("gallery_delete", "")) if i in existing]
    order = [i for i in ids_from_post(post.get("gallery_order", "")) if i in existing and i not in deleted]
    uploads = files.getlist("gallery_images")
    if len(existing - set(deleted)) + len(uploads) > MAX_GALLERY_IMAGES:
        raise ValidationError("حداکثر ۱۰ تصویر گالری مجاز است.")
    for uploaded in uploads:
        validate_uploaded_image(uploaded)
    data = {}
    for field in AdForm.Meta.fields:
        if field == "image":
            continue
        value = getattr(ad, field)
        if field == "category":
            value = ad.category_id
        elif isinstance(value, date):
            value = value.isoformat()
        data[field] = value
    revision = AdRevision.objects.create(ad=live, data=data, image=files.get("image"), gallery_order=order, gallery_delete=deleted)
    for uploaded in uploads:
        AdRevisionImage.objects.create(revision=revision, image=uploaded)
    from django.conf import settings
    from django.core.mail import send_mail
    from django.urls import reverse
    from django.contrib.sites.models import Site
    if getattr(settings, "ADMIN_NOTIFICATION_ENABLED", True) and getattr(settings, "ADVERTISING_EMAIL", None):
        def notify_admin():
            domain = Site.objects.get_current().domain
            url = f"https://{domain}{reverse('admin:ads_adrevision_change', args=[revision.pk])}"
            send_mail("Peyvand: pending ad revision", f"{live.title}\n{url}", settings.DEFAULT_FROM_EMAIL, [settings.ADVERTISING_EMAIL], fail_silently=True)
        transaction.on_commit(notify_admin)
    return revision

@transaction.atomic
def approve_revision(revision_id):
    revision = AdRevision.objects.select_for_update().get(pk=revision_id)
    if revision.status != "pending":
        return False
    ad = Ad.objects.select_for_update().get(pk=revision.ad_id)
    for field, value in revision.data.items():
        if field not in AdForm.Meta.fields or field == "image":
            continue
        if field == "category":
            ad.category_id = value
        elif field in ("start_date", "end_date"):
            setattr(ad, field, date.fromisoformat(value) if value else None)
        else:
            setattr(ad, field, value)
    if revision.image:
        ad.image = revision.image
    # Administrator explicitly approves the proposed content and links.
    ad.is_approved = True
    ad.url_approved = True
    ad.social_urls_approved = True
    ad.last_reviewed_at = timezone.now()
    ad.full_clean()
    ad.save()
    remaining = list(ad.gallery_images.exclude(pk__in=revision.gallery_delete).values_list("pk", flat=True))
    uploads = list(revision.uploads.order_by("pk"))
    if len(remaining) + len(uploads) > MAX_GALLERY_IMAGES:
        raise ValidationError("Gallery changed after submission; review the images again.")
    ad.gallery_images.filter(pk__in=revision.gallery_delete).delete()
    order = [i for i in revision.gallery_order if i in remaining]
    order += [i for i in remaining if i not in order]
    for index, image_id in enumerate(order):
        ad.gallery_images.filter(pk=image_id).update(sort_order=index)
    for index, uploaded in enumerate(uploads, start=len(order)):
        AdGalleryImage.objects.create(ad=ad, image=uploaded.image, sort_order=index)
    revision.status = "approved"
    revision.save(update_fields=["status"])
    return True
