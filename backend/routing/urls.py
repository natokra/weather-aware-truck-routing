from django.urls import path

from . import views

urlpatterns = [
    path("geocode", views.geocode),
    path("analyze", views.analyze),
    path("heatmap", views.heatmap),
]
