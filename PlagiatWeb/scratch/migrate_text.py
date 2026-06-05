import os
import django
import sys

# Configuration de l'environnement Django
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'PlagiatWeb.settings')
django.setup()

from plagiat.models import Document
from plagiat.nlp_engine import PlagiarismEngine

def migrate_text():
    docs = Document.objects.filter(texte_extrait__isnull=True) | Document.objects.filter(texte_extrait='')
    total = docs.count()
    print(f"Extraction du texte pour {total} documents...")
    
    for i, doc in enumerate(docs):
        if doc.fichier:
            try:
                print(f"[{i+1}/{total}] Extraction: {doc.titre}...")
                text = PlagiarismEngine.extract_text(doc.fichier.path)
                if text:
                    doc.texte_extrait = text
                    doc.save()
                    print(f"   Success ({len(text)} chars)")
                else:
                    print(f"   Notice: Aucun texte extrait.")
            except Exception as e:
                print(f"   Error extract {doc.titre}: {e}")

if __name__ == "__main__":
    migrate_text()
