from django.urls import path

from . import views

urlpatterns = [
    path("api/partners/me", views.MeView.as_view(), name="me"),
    path("api/login/redeem", views.LoginRedeemView.as_view(), name="login-redeem"),
    path("api/logout", views.LogoutView.as_view(), name="logout"),
    path("api/settings", views.SettingsView.as_view(), name="settings"),
    path("api/authors", views.AuthorsView.as_view(), name="authors"),
    path("api/partners", views.PartnersView.as_view(), name="partners"),
    path("api/partners/move", views.PartnerMoveView.as_view(), name="partner-move"),
    path("api/partners/upload", views.UploadView.as_view(), name="upload"),
    path("api/partners/<str:pk>", views.PartnerDetailView.as_view(), name="partner-detail"),
    path("api/emoji", views.EmojiView.as_view(), name="emoji"),
    path("api/t", views.TrackView.as_view(), name="track"),
]
