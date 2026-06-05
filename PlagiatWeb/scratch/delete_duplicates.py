from plagiat.models import Document
import os

def delete_duplicates():
    docs = Document.objects.all().order_by('id')
    seen = {}
    deleted_count = 0

    print("Checking for duplicate documents (same title and same author)...")

    for doc in docs:
        key = (doc.titre.strip().lower(), doc.auteur_id)
        if key in seen:
            print(f"Deleting duplicate document ID {doc.id} ('{doc.titre}') by author {doc.auteur_id}")
            if doc.fichier:
                try:
                    if os.path.isfile(doc.fichier.path):
                        os.remove(doc.fichier.path)
                except Exception as e:
                    pass
            doc.delete()
            deleted_count += 1
        else:
            seen[key] = doc.id
            
    print(f"Deleted {deleted_count} duplicate documents.")

delete_duplicates()
