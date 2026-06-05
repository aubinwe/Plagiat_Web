from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ThemeViewSet, DocumentViewSet, PlagiarismAnalysisViewSet

router = DefaultRouter()
router.register(r'themes', ThemeViewSet)
router.register(r'documents', DocumentViewSet)
router.register(r'analyses', PlagiarismAnalysisViewSet)

urlpatterns = [
    path('', include(router.urls)),
]
