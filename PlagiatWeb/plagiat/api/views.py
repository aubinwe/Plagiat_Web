from rest_framework import viewsets, permissions
from .serializers import ThemeSerializer, DocumentSerializer, PlagiarismAnalysisSerializer
from ..models import Theme, Document, PlagiarismAnalysis

class ThemeViewSet(viewsets.ModelViewSet):
    queryset = Theme.objects.all().order_by('-date_soumission')
    serializer_class = ThemeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'ETUDIANT':
            return Theme.objects.filter(etudiant=user)
        return Theme.objects.all()

class DocumentViewSet(viewsets.ModelViewSet):
    queryset = Document.objects.all().order_by('-id')
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'ETUDIANT':
            return Document.objects.filter(auteur=user)
        return Document.objects.all()

class PlagiarismAnalysisViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PlagiarismAnalysis.objects.all()
    serializer_class = PlagiarismAnalysisSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'ETUDIANT':
            return PlagiarismAnalysis.objects.filter(document_cible__auteur=user)
        return PlagiarismAnalysis.objects.all()
