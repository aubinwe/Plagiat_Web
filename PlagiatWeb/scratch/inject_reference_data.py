import os
import django
import sys

# Ajout du chemin du projet
sys.path.append(r'c:\Users\aubin\OneDrive\Documents\MesAppDjango\LogicielPlagiat\PlagiatWeb')

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'PlagiatWeb.settings')
django.setup()

from plagiat.models import Document
from utilisateurs.models import Personne
from django.core.files.base import ContentFile

def inject():
    print("--- INJECTION DE DOCUMENTS DE RÉFÉRENCE ---")
    
    # On récupère n'importe quel utilisateur pour être l'auteur
    admin = Personne.objects.first()
    if not admin:
        print("Erreur: aucun utilisateur trouvé dans la base.")
        return

    references = [
        {
            "titre": "Guide Méthodologique de Stage IBAM",
            "contenu": """Le stage de fin d'études constitue une étape cruciale dans la formation de l'étudiant à l'IBAM. 
            L'étudiant doit démontrer ses capacités d'analyse, de conception et de réalisation d'un système informatique.
            Le rapport doit obligatoirement comporter une introduction générale, une présentation de la structure d'accueil,
            une analyse des besoins, une modélisation UML et une implémentation technique. 
            Le plagiat est strictement interdit et passible de sanctions disciplinaires devant le conseil de l'université."""
        },
        {
            "titre": "Introduction au développement Web et Mobile",
            "contenu": """Le développement Web repose sur l'utilisation du protocole HTTP et des langages HTML, CSS et JavaScript.
            Django est un framework web Python de haut niveau qui encourage un développement rapide et une conception propre.
            Les applications mobiles peuvent être développées de manière native ou hybride. La gestion des API REST
            permet de faire communiquer le backend avec les interfaces frontend de manière asynchrone."""
        }
    ]

    for ref in references:
        if not Document.objects.filter(titre=ref['titre']).exists():
            doc = Document(
                titre=ref['titre'],
                auteur=admin,
                code_doc=f"REF-{ref['titre'][:3].upper()}-001",
                is_reference=True,
                is_test=False,
                texte_extrait=ref['contenu']
            )
            # On crée un faux fichier vide pour que le modèle soit content
            doc.fichier.save(f"{ref['titre']}.txt", ContentFile(ref['contenu']))
            doc.save()
            print(f"Injecté: {ref['titre']}")
    
    print("Injection terminée. L'IA a maintenant une base de comparaison.")

if __name__ == "__main__":
    inject()
