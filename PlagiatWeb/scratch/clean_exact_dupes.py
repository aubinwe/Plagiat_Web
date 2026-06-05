import os
import sys
sys.path.append(r'c:\Users\aubin\OneDrive\Documents\MesAppDjango\LogicielPlagiat\PlagiatWeb')
import django
import hashlib

# Configuration de l'environnement Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'PlagiatWeb.settings')
django.setup()

from plagiat.models import Document, PlagiarismAnalysis, PlagiarismReport

def run():
    print("Démarrage du nettoyage intensif des doublons...")
    docs = Document.objects.all().order_by('id')
    print(f"Total des documents avant nettoyage : {docs.count()}")
    
    # Stratégie 1 : Hash du texte extrait
    # Si deux documents ont exactement le même contenu texte (même hash), on garde le plus ancien.
    text_hashes = {}
    dupes_to_delete = []
    
    for doc in docs:
        # S'il n'a pas de texte extrait, on gère son nom de fichier
        if doc.texte_extrait and len(doc.texte_extrait.strip()) > 50:
            # On prend un sample du texte (jusqu'à 10000 chars) pour hacher rapidement
            content_hash = hashlib.md5(doc.texte_extrait[:10000].encode('utf-8')).hexdigest()
        else:
            # S'il n'y a pas de texte extrait, on hache juste le nom du document
            content_hash = hashlib.md5(doc.titre.encode('utf-8')).hexdigest()
            
        if content_hash in text_hashes:
            print(f"Doublon identifié: Document ID {doc.id} ('{doc.titre}') est un clone de l'ID {text_hashes[content_hash]}")
            dupes_to_delete.append(doc)
        else:
            text_hashes[content_hash] = doc.id
            
    print(f"\n{len(dupes_to_delete)} doublons parfaits trouvés.")
    
    # Suppression des doublons et de leurs analyses associées (Cascade)
    for dup in dupes_to_delete:
        # Log détaillé
        print(f"Suppression du doublon : {dup.titre} (Auteur: {dup.auteur.username})")
        # On supprime le physique (fichier)
        if dup.fichier and os.path.exists(dup.fichier.path):
            try:
                os.remove(dup.fichier.path)
            except Exception as e:
                pass
        
        # Django gère la suppression en cascade des PlagiarismAnalysis et Reports si on_delete=CASCADE.
        dup.delete()
        
    # Vérification finale
    print(f"\nNettoyage terminé. Total des documents restants : {Document.objects.count()}")

if __name__ == "__main__":
    run()
