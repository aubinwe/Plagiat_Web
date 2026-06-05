from django.contrib import admin
from .models import Theme, Document, PlagiarismAnalysis, PlagiarismReport, Message

@admin.register(Theme)
class ThemeAdmin(admin.ModelAdmin):
    list_display = ('code_theme', 'titre', 'etudiant', 'statut', 'date_soumission')
    list_filter = ('statut',)
    search_fields = ('titre', 'code_theme', 'etudiant__username')

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('code_doc', 'titre', 'auteur', 'statut_decision', 'est_valide', 'is_reference')
    list_filter = ('statut_decision', 'est_valide', 'is_reference')
    search_fields = ('titre', 'code_doc', 'auteur__username')

@admin.register(PlagiarismAnalysis)
class PlagiarismAnalysisAdmin(admin.ModelAdmin):
    list_display = ('code_analyse', 'document_cible', 'statut', 'date_analyse')
    list_filter = ('statut',)

@admin.register(PlagiarismReport)
class PlagiarismReportAdmin(admin.ModelAdmin):
    list_display = ('code_rapport', 'analyse', 'taux_global', 'date_generation')
    search_fields = ('code_rapport',)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('destinataire', 'sujet', 'date_creation', 'lu')
    list_filter = ('lu',)
