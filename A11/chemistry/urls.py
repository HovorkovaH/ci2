from django.urls import path

from . import views


app_name = "chemistry"

urlpatterns = [
    path("", views.home, name="home"),
    path("chembl/", views.chembl_search, name="chembl"),
    path("povray/", views.povray_view, name="povray"),
]
