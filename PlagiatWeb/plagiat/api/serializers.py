from rest_framework import serializers
from ..models import Document, Theme, PlagiarismAnalysis, PlagiarismReport
from utilisateurs.models import Personne

class PersonneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Personne
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'role', 'matricule']

class ThemeSerializer(serializers.ModelSerializer):
    etudiant_details = PersonneSerializer(source='etudiant', read_only=True)
    class Meta:
        model = Theme
        fields = '__all__'

class DocumentSerializer(serializers.ModelSerializer):
    auteur_details = PersonneSerializer(source='auteur', read_only=True)
    class Meta:
        model = Document
        fields = '__all__'

class PlagiarismReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlagiarismReport
        fields = '__all__'

class PlagiarismAnalysisSerializer(serializers.ModelSerializer):
    rapport = PlagiarismReportSerializer(read_only=True)
    document_cible_details = DocumentSerializer(source='document_cible', read_only=True)
    class Meta:
        model = PlagiarismAnalysis
        fields = '__all__'
