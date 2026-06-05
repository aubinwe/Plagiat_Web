from plagiat.models import Document
from django.conf import settings
import os

def cleanup_orphaned_files():
    # Set the media documents path
    media_docs_path = os.path.join(settings.MEDIA_ROOT, 'documents')
    
    if not os.path.exists(media_docs_path):
        print(f"Directory {media_docs_path} does not exist.")
        return
        
    # Get all valid file paths from DB
    valid_files = set()
    for doc in Document.objects.exclude(fichier=''):
        try:
            # We store the absolute path to compare
            valid_files.add(os.path.normpath(doc.fichier.path))
        except ValueError:
            pass

    deleted_count = 0
    # Walk through the media/documents directory
    for root, dirs, files in os.walk(media_docs_path):
        for filename in files:
            file_path = os.path.normpath(os.path.join(root, filename))
            
            # If physical file is not tracked in the Database
            if file_path not in valid_files:
                try:
                    os.remove(file_path)
                    print(f"Deleted orphaned file: {filename}")
                    deleted_count += 1
                except Exception as e:
                    print(f"Error deleting file {filename}: {e}")

    print(f"\nCleanup complete. Eliminated {deleted_count} orphaned duplicate files.")

cleanup_orphaned_files()
