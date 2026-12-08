from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("hujjatlar/", views.document_list_page, name="document-list-page"),
    path("qidiruv-haqida/", views.about, name="about"),
    path("api/documents/", views.document_list, name="document-list"),
    path("api/documents/upload/", views.upload_document, name="document-upload"),
    path("api/documents/<int:document_id>/", views.document_detail, name="document-detail"),
    path("api/documents/<int:document_id>/status/", views.document_status, name="document-status"),
    path("api/documents/<int:document_id>/retry/", views.document_detail, name="document-retry"),
    path("api/search/", views.search_api, name="search-api"),
]
