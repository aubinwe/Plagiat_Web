from django.urls import path, include
from . import views

urlpatterns = [
    # Etudiant
    path('etudiant/', views.etudiant_dashboard, name='etudiant_dashboard'),
    
    # Système de Test Libre (Audit IA)
    path('test-libre/<int:doc_id>/', views.lancer_test_libre, name='lancer_test_libre'),
    
    # Cordonnateur
    path('cordo/', views.cordo_dashboard, name='cordo_dashboard'),
    path('cordo/lancer-detection/<int:doc_id>/', views.lancer_detection, name='lancer_detection'),
    path('cordo/theme/approuver/<int:theme_id>/', views.approuver_theme, name='approuver_theme'),
    path('cordo/theme/rejeter/<int:theme_id>/', views.rejeter_theme, name='rejeter_theme'),
    
    # DA
    path('da/', views.da_dashboard, name='da_dashboard'),
    path('da/valider-rapport/<int:doc_id>/', views.valider_rapport, name='valider_rapport'),
    path('da/editer-user/<int:user_id>/', views.da_editer_user, name='da_editer_user'),
    path('da/supprimer-user/<int:user_id>/', views.da_supprimer_user, name='da_supprimer_user'),
    
    # Rapport, Justification & Certification
    path('certificat/<int:doc_id>/', views.certificat_conformite, name='certificat_conformite'),
    path('rapport/<int:report_id>/', views.consulter_rapport, name='consulter_rapport'),
    path('scan/resultat/<int:report_id>/', views.resultat_scan_cordo, name='resultat_scan_cordo'),
    path('justifier/<int:doc_id>/', views.enregistrer_justification, name='enregistrer_justification'),
    path('cordo/imputer/<int:doc_id>/', views.imputer_da, name='imputer_da'),
    path('cordo/rejeter/<int:doc_id>/', views.rejeter_document_cordo, name='rejeter_document_cordo'),
    path('cordo/comparer/', views.comparer_documents_view, name='comparer_documents_view'),
    path('justificatifs/', views.consultation_justificatifs, name='consultation_justificatifs'),
    
    # Masterclass API REST
    path('api/', include('plagiat.api.urls')),
]
