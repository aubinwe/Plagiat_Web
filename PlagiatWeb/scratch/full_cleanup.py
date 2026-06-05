import os
import django
import sys

# Ajout du chemin du projet
sys.path.append(r'c:\Users\aubin\OneDrive\Documents\MesAppDjango\LogicielPlagiat\PlagiatWeb')

# Configuration Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'PlagiatWeb.settings')
django.setup()

from plagiat.models import Document, PlagiarismAnalysis, PlagiarismReport, Message, Theme

def cleanup():
    print("--- RÉINITIALISATION COMPLÈTE DE LA BASE ---")
    
    # On garde les thèmes (pour ne pas avoir à les recréer) mais on peut les nettoyer si besoin
    # Ici, on nettoie surtout ce qui bloque les "Pretests" et documents existants.
    
    print(f"Suppression de {PlagiarismReport.objects.count()} rapports...")
    PlagiarismReport.objects.all().delete()
    
    print(f"Suppression de {PlagiarismAnalysis.objects.count()} analyses...")
    PlagiarismAnalysis.objects.all().delete()
    
    # On ne garde que les documents de référence si vous en avez injecté (is_reference=True)
    # Mais le user veut "tout" nettoyer pour recommencer propre.
    docs_to_del = Document.objects.all()
    print(f"Suppression de {docs_to_del.count()} documents physiques et BDD...")
    
    for doc in docs_to_del:
        if doc.fichier and os.path.exists(doc.fichier.path):
            try:
                os.remove(doc.fichier.path)
            except:
                pass
        doc.delete()
        
    print(f"Suppression de {Message.objects.count()} messages...")
    Message.objects.all().delete()
    
    print("--- NETTOYAGE TERMINÉ ---")

if __name__ == "__main__":
    cleanup()
