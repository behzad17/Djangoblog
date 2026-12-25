from . import views
from . import views_search
from .site_search import site_search
from .event_calendar import event_calendar
from .my_events import my_events, set_event_saved
from django.urls import path

urlpatterns = [
    path('', views.PostList.as_view(), name='home'),
    path('site-search/', site_search, name='site_search'),
    path('search/', views_search.search_posts, name='search'),
    path('posts/categories/', views.user_post_categories, name='user_post_categories'),
    path('category/<slug:category_slug>/', views.category_posts, name='category_posts'),
    path('create-post/', views.create_post, name='create_post'),
    path('my-events/', my_events, name='my_events'),
    path('my-events/<int:pk>/save/', set_event_saved, name='set_event_saved'),
    path('favorites/', views.favorite_posts, name='favorites'),
    path('add-to-favorites/<int:post_id>/', views.add_to_favorites, name='add_to_favorites'),
    path('remove-from-favorites/<int:post_id>/', views.remove_from_favorites, name='remove_from_favorites'),
    path('like-post/<int:post_id>/', views.like_post, name='like_post'),
    path('complete-setup/', views.complete_setup, name='complete_setup'),
    path('this-week/', views.weekly_highlights, name='weekly_highlights'),
    path('p/<int:pk>/calendar.ics', event_calendar, name='event_calendar'),
    path('p/<int:pk>/', views.post_detail, name='post_detail'),
    # Use str instead of slug to allow Unicode characters (Persian/Farsi)
    path('<str:slug>/', views.post_detail, name='legacy_post_detail'),
    path('<str:slug>/edit/', views.edit_post, name='edit_post'),
    path('<str:slug>/delete/', views.delete_post, name='delete_post'),
    path('<str:slug>/edit_comment/<int:comment_id>/', views.comment_edit, name='comment_edit'),
    path('<str:slug>/delete_comment/<int:comment_id>', views.comment_delete, name='comment_delete'),
]
