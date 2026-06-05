from django.db import models
from django.conf import settings

class Theme(models.Model):
    STATUS_CHOICES = (
        ('EN_ATTENTE', 'En attente de validation'),
        ('APPROUVE', 'Approuvé'),
        ('REJETE', 'Rejeté'),
    )
    code_theme = models.CharField(max_length=50, unique=True)
    titre = models.CharField(max_length=255)
    statut = models.CharField(max_length=50, choices=STATUS_CHOICES, default='EN_ATTENTE')
    etudiant = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='theme_etudiant')
    date_soumission = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titre

class Document(models.Model):
    code_doc = models.CharField(max_length=50, unique=True)
    titre = models.CharField(max_length=255)
    fichier = models.FileField(upload_to='documents/')
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='documents_soumis')
    theme = models.ForeignKey(Theme, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents')
    
    valide_par_da = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='documents_valides')
    est_valide = models.BooleanField(default=False)
    is_reference = models.BooleanField(default=False, verbose_name="Est un document de référence")
    is_test = models.BooleanField(default=False, verbose_name="Est un document d'auto-test")
    justification = models.TextField(null=True, blank=True, verbose_name="Justification de l'étudiant")
    date_chargement = models.DateTimeField(auto_now_add=True)
    
    DECISION_CHOICES = (
        ('NON_DEFINI', 'Non défini'),
        ('EN_ATTENTE', 'En attente de scan'),
        ('SCANNED', 'Scan Terminé (En attente de notification)'),
        ('IMPUTE_DA', 'Imputé au DA (En attente)'),
        ('VALIDE', 'Validé (Conforme)'),
        ('SUSPECT', 'Suspect (A vérifier)'),
        ('REJETE', 'Rejeté (Fraude)'),
    )
    statut_decision = models.CharField(max_length=20, choices=DECISION_CHOICES, default='NON_DEFINI')
    texte_extrait = models.TextField(null=True, blank=True, verbose_name="Texte extrait pour analyse")
    observation_da = models.TextField(null=True, blank=True)

    def save(self, *args, **kwargs):
        # Extraction automatique du texte si le texte est vide
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        if (is_new or not self.texte_extrait) and self.fichier:
            try:
                from .nlp_engine import PlagiarismEngine
                text = PlagiarismEngine.extract_text(self.fichier.path)
                if text:
                    Document.objects.filter(pk=self.pk).update(texte_extrait=text)
                    self.texte_extrait = text
            except Exception as e:
                print(f"Erreur extraction auto: {e}")

    def __str__(self):
        return self.titre

class PlagiarismAnalysis(models.Model):
    STATUS_CHOICES = (
        ('EN_COURS', 'Analyse en cours...'),
        ('TERMINE', 'Analyse terminée'),
        ('ERREUR', 'Erreur lors du traitement'),
    )
    code_analyse = models.CharField(max_length=50, unique=True)
    date_analyse = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=50, choices=STATUS_CHOICES, default='EN_COURS')
    
    # Le document principal soumis par l'étudiant
    document_cible = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='analyses_subies')
    
    # Documents du corpus utilisés pour la comparaison (ManyToMany pour scalabilité)
    documents_comparaison = models.ManyToManyField(Document, related_name='analyses_references', blank=True)
    
    execute_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='analyses_coordonees')
    effectue_par_etudiant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='auto_analyses')

    def __str__(self):
        return f"Analyse {self.code_analyse} - {self.document_cible.titre}"

class PlagiarismReport(models.Model):
    analyse = models.OneToOneField(PlagiarismAnalysis, on_delete=models.CASCADE, related_name='rapport')
    code_rapport = models.CharField(max_length=50, unique=True)
    
    taux_global = models.FloatField(default=0.0)
    fraud_density = models.FloatField(default=0.0, verbose_name="Densité de fraude")
    auto_plagiarism_rate = models.FloatField(default=0.0, verbose_name="Taux d'auto-plagiat")
    
    details_json = models.JSONField(null=True, blank=True)
    pdf_report = models.FileField(upload_to='rapports_pdf/', null=True, blank=True)
    
    date_generation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Rapport {self.code_rapport} - {self.taux_global}%"

class Message(models.Model):
    destinataire = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='messages')
    sujet = models.CharField(max_length=255, default='Notification')
    contenu = models.TextField()
    date_creation = models.DateTimeField(auto_now_add=True)
    lu = models.BooleanField(default=False)
    fichier_joint = models.FileField(upload_to='notifications/', null=True, blank=True)

    def __str__(self):
        return f"Message à {self.destinataire.username} - {self.sujet}"
