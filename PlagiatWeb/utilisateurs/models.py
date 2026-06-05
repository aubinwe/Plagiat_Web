from django.db import models
from django.contrib.auth.models import AbstractUser

class Personne(AbstractUser):
    ROLE_CHOICES = (
        ('ETUDIANT', 'Etudiant'),
        ('CORDONATEUR', 'Cordonateur'),
        ('DA', 'Directeur Académique'),
    )

    matricule = models.CharField(max_length=50, unique=True, null=True, blank=True)
    adresse = models.TextField(null=True, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='ETUDIANT')

    @property
    def is_student(self):
        return self.role == 'ETUDIANT'

    @property
    def is_cordo(self):
        return self.role == 'CORDONATEUR'

    @property
    def is_da(self):
        return self.role == 'DA'

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.role})"
