from django.db import models
from django.contrib.auth.models import User
from cloudinary.models import CloudinaryField
from django.utils import timezone
from .event_schedule import EVENT_TYPES, EVENT_LANGUAGES, EVENT_COSTS, validate_sessions, sessions_for
from django.core.exceptions import ValidationError


# Create your models here.
STATUS = ((0, "Draft"), (1, "Published"))
# Note: Status 0 (Draft) is also used for PENDING_REVIEW after edits


class UserProfile(models.Model):
    """
    Extended user profile with expert publishing permissions.
    
    This model extends the Django User model to add expert access control.
    Expert users can publish posts without admin approval.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
        help_text="The user account associated with this profile"
    )
    can_publish_without_approval = models.BooleanField(
        default=False,
        help_text="If True, user's posts will be published automatically without admin approval."
    )
    expert_since = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When expert access was granted"
    )
    is_site_verified = models.BooleanField(
        default=False,
        help_text="Whether the user has completed site-level verification (terms acceptance, profile completion). Required for write actions."
    )
    site_verified_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When site verification was completed"
    )
    terms_accepted_version = models.CharField(max_length=32, blank=True, default="")
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    welcome_email_sent = models.BooleanField(
        default=False,
        help_text="Whether the welcome email has been sent to this user"
    )
    
    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"
        ordering = ['-expert_since']
    
    def __str__(self):
        expert_status = "Expert" if self.can_publish_without_approval else "Regular"
        return f"{self.user.username} - {expert_status}"
    
    def save(self, *args, **kwargs):
        """Set expert_since when access is granted for the first time."""
        if self.can_publish_without_approval and not self.expert_since:
            self.expert_since = timezone.now()
        elif not self.can_publish_without_approval:
            self.expert_since = None
        super().save(*args, **kwargs)


class Category(models.Model):
    """
    A model representing a blog post category.
    
    Categories help organize posts and allow users to filter content
    by topic or theme.
    """
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    display_order = models.IntegerField(default=0)
    created_on = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        """Meta options for Category model."""
        verbose_name_plural = "Categories"
        ordering = ['name']
    
    def __str__(self):
        """Returns a string representation of the category."""
        return self.name
    
    def get_absolute_url(self):
        """Returns the URL for filtering posts by this category."""
        from django.urls import reverse
        return reverse('category_posts', kwargs={'category_slug': self.slug})
    
    def post_count(self):
        """Returns the number of published posts in this category."""
        return self.posts.filter(status=1, is_deleted=False).count()


class Post(models.Model):
    """
    A model representing a blog post.
    
    This model stores all the information about a blog post including its title,
    content, author, and publication status. It also handles the featured image
    using Cloudinary for image storage.
    """
    # Titles may repeat. Slugs are retained for older links and action URLs.
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="blog_posts"
    )
    featured_image = CloudinaryField('image', default='placeholder')
    excerpt = models.TextField(blank=True)
    updated_on = models.DateTimeField(auto_now=True)
    content = models.TextField()
    created_on = models.DateTimeField(auto_now_add=True)
    status = models.IntegerField(choices=STATUS, default=0)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='posts'
    )
    external_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text="Optional external URL for this post. Must be approved by admin to be displayed."
    )
    url_approved = models.BooleanField(
        default=False,
        help_text="Whether the external URL has been approved by admin to be displayed."
    )
    pinned = models.BooleanField(
        default=False,
        help_text="Admins can pin a post to appear in the second slot of each row on the homepage."
    )
    pinned_row = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Optional: Choose the target row (1-based) on the homepage where this post should appear in the second slot. Leave blank to auto-place."
    )
    # Event-specific fields (optional, only for Events category)
    event_start_date = models.DateField(
        null=True,
        blank=True,
        help_text="Start date for Events category posts only"
    )
    event_end_date = models.DateField(
        null=True,
        blank=True,
        help_text="End date for Events category posts only"
    )
    event_city = models.CharField(
        max_length=100,
        blank=True,
        help_text="City only, shown on homepage event cards. Keep venue/address in location."
    )
    event_location = models.CharField(
        max_length=200,
        blank=True,
        help_text="Optional location for Events category posts (city, venue, or online)."
    )
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES, blank=True, default="")
    event_language = models.CharField(max_length=20, choices=EVENT_LANGUAGES, blank=True, default="")
    event_cost = models.CharField(max_length=10, choices=EVENT_COSTS, blank=True, default="")
    event_price = models.CharField(max_length=120, blank=True, default="")
    event_sessions = models.JSONField(default=list, blank=True, validators=[validate_sessions],
        help_text="Exact sessions in Swedish local time; optional for legacy events.")
    # Optional extra images (used primarily for photo-gallery category)
    extra_image_1 = CloudinaryField('image', blank=True, null=True)
    extra_image_2 = CloudinaryField('image', blank=True, null=True)
    
    # Soft delete fields
    is_deleted = models.BooleanField(
        default=False,
        help_text="Soft delete flag. If True, post is hidden from public views."
    )
    deleted_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this post was soft-deleted."
    )
    deleted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deleted_posts",
        help_text="User who soft-deleted this post."
    )

    class Meta:
        """Meta options for Post model."""
        ordering = ['-created_on']

    def __str__(self):
        """Returns a string representation of the post."""
        return self.title

    def clean(self):
        super().clean()
        if self.event_sessions:
            validate_sessions(self.event_sessions)
            if not self.event_start_date or not self.event_end_date:
                raise ValidationError({"event_sessions": "بازه کلی شروع و پایان را وارد کنید."})
            if any(start.date() < self.event_start_date or end.date() > self.event_end_date
                   for start, end in sessions_for(self)):
                raise ValidationError({"event_sessions": "تمام نوبت‌ها باید در بازه تاریخ شروع و پایان باشند."})
    
    def save(self, *args, **kwargs):
        """
        Override save to auto-generate slug from title if slug is empty.
        Handles Persian/Farsi titles properly.
        Note: We don't auto-update slug when title changes to preserve existing URLs.
        """
        # Only generate slug if it's empty (for new posts)
        # Wrap in try-except to ensure save() never fails
        try:
            if not self.slug and self.title:
                try:
                    # Import here to avoid circular import (utils.py imports from models.py)
                    from .utils import generate_slug_from_persian
                    
                    # Generate base slug from title (handles Persian text)
                    base_slug = generate_slug_from_persian(self.title)
                    
                    # Ensure slug is never empty (fallback)
                    if not base_slug:
                        from django.utils.text import slugify
                        base_slug = slugify(self.title, allow_unicode=True) or f"post-{timezone.now().strftime('%Y%m%d%H%M%S')}"
                    
                    self.slug = self._allocate_unique_slug(base_slug)
                except Exception:
                    # If slug generation fails, use timestamp-based fallback
                    if not self.slug:
                        self.slug = self._allocate_unique_slug(
                            f"post-{timezone.now().strftime('%Y%m%d%H%M%S')}"
                        )
        except Exception:
            # If anything fails, ensure we have a slug before saving
            if not self.slug:
                self.slug = self._allocate_unique_slug(
                    f"post-{timezone.now().strftime('%Y%m%d%H%M%S')}"
                )
        
        # Save the object - let Django handle any errors naturally
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse

        return reverse('post_detail', kwargs={'pk': self.pk})

    def _allocate_unique_slug(self, base_slug: str) -> str:
        """Keep slug unique when titles are allowed to repeat."""
        candidate = (base_slug or '').strip('-')[:200] or (
            f"post-{timezone.now().strftime('%Y%m%d%H%M%S')}"
        )
        qs = Post.objects.all()
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        if not qs.filter(slug=candidate).exists():
            return candidate
        for index in range(2, 1000):
            suffix = f'-{index}'
            trimmed = candidate[: max(1, 200 - len(suffix))].rstrip('-')
            next_slug = f'{trimmed}{suffix}'
            if not qs.filter(slug=next_slug).exists():
                return next_slug
        return f"{candidate[:180]}-{timezone.now().strftime('%Y%m%d%H%M%S')}"

    def favorite_count(self):
        """Returns the number of users who have favorited this post."""
        return Favorite.objects.filter(post=self).count()
    
    def like_count(self):
        """Returns the number of users who have liked this post."""
        return Like.objects.filter(post=self).count()
    
    def view_count(self):
        """
        Get total view count for this post.
        Uses cached count for performance.
        """
        if hasattr(self, 'view_count_cache'):
            return self.view_count_cache.total_views
        return PageView.objects.filter(post=self, is_bot=False).count()
    
    def unique_view_count(self):
        """
        Get unique view count (approximate).
        """
        if hasattr(self, 'view_count_cache'):
            return self.view_count_cache.unique_views
        return PageView.objects.filter(
            post=self, is_bot=False
        ).values('session_key', 'ip_hash', 'user_agent_hash').distinct().count()

class Comment(models.Model):
    """
    A model representing a comment on a blog post.
    
    This model stores user comments on blog posts, including the comment text,
    author, and approval status. Comments are linked to both the post and the user
    who created them.
    """
    MODERATION_REASONS = [
        ('new_user', 'New user (first 5 comments)'),
        ('contains_link', 'Contains link'),
        ('manual_review', 'Manual review'),
    ]
    
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="commenter")
    body = models.TextField()
    created_on = models.DateTimeField(auto_now_add=True)
    approved = models.BooleanField(default=False, help_text="Whether this comment has been approved by admin")
    moderation_reason = models.CharField(
        max_length=50,
        choices=MODERATION_REASONS,
        blank=True,
        null=True,
        help_text="Reason why comment requires moderation"
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_comments',
        help_text="Admin who reviewed this comment"
    )
    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this comment was reviewed"
    )

    class Meta:
        """Meta options for Comment model."""
        ordering = ["created_on"]
        indexes = [
            models.Index(fields=['approved', 'created_on']),
            models.Index(fields=['author', 'approved']),
            models.Index(fields=['moderation_reason', 'approved']),
        ]

    def __str__(self):
        """Returns a string representation of the comment."""
        return f"Comment {self.body} by {self.author}"
           
class Favorite(models.Model):
    """
    A model representing a user's favorite/saved blog post.
    
    This model creates a many-to-many relationship between users and posts,
    allowing users to save posts for later reference. It includes a timestamp
    of when the post was favorited.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE)  
    post = models.ForeignKey(Post, on_delete=models.CASCADE)  
    added_on = models.DateTimeField(auto_now_add=True)  

    class Meta:
        """Meta options for Favorite model."""
        unique_together = ('user', 'post') 

    def __str__(self):
        """Returns a string representation of the favorite."""
        return f"{self.user.username} saved {self.post.title}"


class Like(models.Model):
    """
    A model representing a user's like on a blog post.
    
    This model creates a many-to-many relationship between users and posts,
    allowing users to show appreciation for posts with a quick like.
    """
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        related_name='likes'
    )
    post = models.ForeignKey(
        Post, 
        on_delete=models.CASCADE,
        related_name='likes'
    )
    created_on = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        """Meta options for Like model."""
        unique_together = ('user', 'post')
        ordering = ['-created_on']
    
    def __str__(self):
        """Returns a string representation of the like."""
        return f"{self.user.username} liked {self.post.title}"


class PageView(models.Model):
    """
    Tracks individual page views with deduplication support.
    
    This model records each page view with anonymized data for privacy compliance.
    Uses hashed IP addresses and user agents to prevent storing personal data.
    """
    # What was viewed
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name='page_views',
        null=True,
        blank=True,
        help_text="The post that was viewed (null for non-post pages)"
    )
    url_path = models.CharField(
        max_length=500,
        help_text="Full URL path for non-post pages"
    )
    
    # Who viewed (optional for privacy)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='page_views',
        help_text="User who viewed (if authenticated)"
    )
    
    # Session tracking (for deduplication)
    session_key = models.CharField(
        max_length=40,
        db_index=True,
        help_text="Django session key for session-based deduplication"
    )
    
    # Anonymized tracking (privacy-compliant)
    ip_hash = models.CharField(
        max_length=64,
        db_index=True,
        help_text="SHA256 hash of IP address (anonymized for privacy)"
    )
    user_agent_hash = models.CharField(
        max_length=64,
        db_index=True,
        help_text="SHA256 hash of user agent (anonymized)"
    )
    
    # When viewed
    viewed_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )
    
    # Additional metadata
    referer = models.CharField(
        max_length=500,
        blank=True,
        help_text="HTTP Referer header"
    )
    is_bot = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether this view is from a bot/crawler"
    )
    
    class Meta:
        ordering = ['-viewed_at']
        indexes = [
            models.Index(fields=['post', '-viewed_at']),
            models.Index(fields=['session_key', 'post']),
            models.Index(fields=['ip_hash', 'user_agent_hash', 'post']),
        ]
        verbose_name = "Page View"
        verbose_name_plural = "Page Views"
    
    def __str__(self):
        if self.post:
            return f"View of {self.post.title} at {self.viewed_at}"
        return f"View of {self.url_path} at {self.viewed_at}"


class PostViewCount(models.Model):
    """
    Aggregated view count for posts.
    
    Stores total view counts with atomic updates for performance.
    Updated on each post detail view (with session-based deduplication).
    """
    post = models.OneToOneField(
        Post,
        on_delete=models.CASCADE,
        related_name='view_count_cache',
        unique=True
    )
    total_views = models.PositiveIntegerField(
        default=0,
        help_text="Total number of views"
    )
    last_viewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this post was last viewed"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When the count was last updated"
    )
    
    class Meta:
        verbose_name = "Post View Count"
        verbose_name_plural = "Post View Counts"
        ordering = ['-total_views']
    
    def __str__(self):
        return f"{self.post.title}: {self.total_views} views"


class EventPreference(models.Model):
    """Private event interests, with explicit opt-in to event notifications."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="event_preferences")
    cities = models.JSONField(default=list, blank=True)
    types = models.JSONField(default=list, blank=True)
    reminders_enabled = models.BooleanField(default=False)
    weekend_digest_enabled = models.BooleanField(default=False)
    emails_enabled = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Event preferences for {self.user_id}"
