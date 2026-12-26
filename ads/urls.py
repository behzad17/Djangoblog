from django.urls import path
from . import views

app_name = "ads"

urlpatterns = [
    path("", views.ad_category_list, name="ads_home"),
    path("advertise/", views.advertising_landing, name="advertising_landing"),
    path("advertise/order/<int:package_id>/", views.advertising_order, name="advertising_order"),
    path("pro/", views.pro_ads_landing, name="pro_landing"),
    path("category/<slug:category_slug>/", views.ad_list_by_category, name="ads_by_category"),
    path("ad/<slug:slug>/", views.ad_detail, name="ad_detail"),
    # User ad management
    path("create/", views.create_ad, name="create_ad"),
    path("my-ads/", views.my_ads, name="my_ads"),
    path("edit/<slug:slug>/", views.edit_ad, name="edit_ad"),
    path("delete/<slug:slug>/", views.delete_ad, name="delete_ad"),
    # Favorites
    path("add-to-favorites/<int:ad_id>/", views.add_ad_to_favorites, name="add_ad_to_favorites"),
    path("remove-from-favorites/<int:ad_id>/", views.remove_ad_from_favorites, name="remove_ad_from_favorites"),
    # Comments
    path("ad/<slug:slug>/comment/<int:comment_id>/delete/", views.delete_ad_comment, name="delete_ad_comment"),
]


