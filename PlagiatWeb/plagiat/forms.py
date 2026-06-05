from django import forms
from .models import Theme, Document
from utilisateurs.models import Personne

class PersonneForm(forms.ModelForm):
    class Meta:
        model = Personne
        fields = ['first_name', 'last_name', 'email', 'role', 'matricule']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-select'}),
            'matricule': forms.TextInput(attrs={'class': 'form-control'}),
        }

class ThemeForm(forms.ModelForm):
    class Meta:
        model = Theme
        fields = ['titre']
        widgets = {
            'titre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Titre complet du thème'}),
        }

class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['titre', 'fichier', 'theme', 'justification']
        widgets = {
            'titre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Titre du rapport'}),
            'fichier': forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,.doc,.docx'}),
            'theme': forms.Select(attrs={'class': 'form-select'}),
            'justification': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Expliquez ici les similarités détectées (ex: citations longues, annexes, etc.)'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super(DocumentForm, self).__init__(*args, **kwargs)
        if user:
            # L'étudiant ne peut associer le document qu'à son propre thème
            self.fields['theme'].queryset = Theme.objects.filter(etudiant=user)
