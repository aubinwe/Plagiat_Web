from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Theme, Document, PlagiarismAnalysis, PlagiarismReport, Message
from utilisateurs.models import Personne
from .nlp_engine import PlagiarismEngine
from django.contrib.auth.hashers import make_password
from .forms import ThemeForm, DocumentForm, PersonneForm
import uuid
import logging
from django.db.models import Q, Avg

logger = logging.getLogger(__name__)

# --- ETUDIANT ---
@login_required
def etudiant_dashboard(request):
    if request.user.role != 'ETUDIANT': return redirect('home')
    theme_form = ThemeForm()
    doc_form = DocumentForm(user=request.user)
    if request.method == 'POST':
        if 'btn_theme' in request.POST:
            theme_form = ThemeForm(request.POST)
            if theme_form.is_valid():
                theme = theme_form.save(commit=False)
                theme.etudiant = request.user
                theme.code_theme = f"THM-{uuid.uuid4().hex[:6].upper()}"
                theme.save()
                messages.success(request, "Thème soumis.")
                return redirect('etudiant_dashboard')
        elif 'btn_document' in request.POST:
            doc_form = DocumentForm(request.POST, request.FILES, user=request.user)
            if doc_form.is_valid():
                doc = doc_form.save(commit=False)
                doc.auteur = request.user
                doc.code_doc = f"DOC-{uuid.uuid4().hex[:6].upper()}"
                doc.save() # Extraction auto
                
                # VRAI PLAGIAT : On cherche si le même contenu existe chez quelqu'un d'autre
                if doc.texte_extrait:
                    dupe = Document.objects.exclude(auteur=request.user).filter(texte_extrait=doc.texte_extrait).first()
                    if dupe:
                        owner = dupe.auteur.get_full_name() or dupe.auteur.username
                        doc.delete() # On supprime le doublon frauduleux
                        messages.error(request, f"Dépôt refusé : Ce contenu appartient déjà à un autre auteur ({owner}).")
                        return redirect('etudiant_dashboard')

                messages.success(request, "Document déposé avec succès.")
                return redirect('etudiant_dashboard')
        elif 'btn_test' in request.POST and 'fichier' in request.FILES:
            fichier = request.FILES['fichier']
            titre_test = f"Test: {fichier.name}"
            # Pour les tests, on crée un document temporaire
            doc = Document.objects.create(
                titre=titre_test, fichier=fichier, auteur=request.user,
                code_doc=f"TEST-{uuid.uuid4().hex[:6].upper()}", is_test=True, statut_decision='SCANNED'
            )
            
            # Forcer extraction
            if not doc.texte_extrait:
                doc.texte_extrait = PlagiarismEngine.extract_text(doc.fichier.path)
                doc.save()

            text_cible = doc.texte_extrait
            if text_cible:
                # VERSION FINALE EXPERT : Exclusion de soi-même (ID) et de son auteur (Auteur)
                docs_base = Document.objects.filter(
                    Q(is_reference=True) | 
                    Q(is_test=False)
                ).exclude(id=doc.id).exclude(auteur=doc.auteur, is_reference=False)
                
                corpus = [{'title': d.titre, 'text': d.texte_extrait} for d in docs_base if d.texte_extrait]
                
                if not corpus:
                    messages.warning(request, "Base de données vide. Score 0% par défaut.")
                else:
                    res = PlagiarismEngine.analyze_document_against_corpus(text_cible, corpus)
                    PlagiarismReport.objects.create(
                        analyse=PlagiarismAnalysis.objects.create(
                            code_analyse=f"AUTO-{uuid.uuid4().hex[:6].upper()}", 
                            document_cible=doc, statut='TERMINE', effectue_par_etudiant=request.user
                        ), 
                        code_rapport=f"REP-{uuid.uuid4().hex[:6].upper()}", 
                        taux_global=res['resume_global']['score'], 
                        details_json=res
                    )
                    messages.success(request, f"Scan privé terminé. Score : {res['resume_global']['score']}%")
            else:
                doc.delete()
                messages.error(request, "Lecture du fichier impossible.")
            return redirect('etudiant_dashboard')
    
    themes = Theme.objects.filter(etudiant=request.user)
    theme_approuve = themes.filter(statut='APPROUVE').first()
    documents = Document.objects.filter(auteur=request.user)
    traitements = PlagiarismAnalysis.objects.filter(document_cible__in=documents).order_by('-date_analyse')
    from django.db.models import Avg
    moyennes = PlagiarismReport.objects.filter(analyse__document_cible__auteur=request.user, analyse__document_cible__is_test=False).aggregate(Avg('taux_global'))['taux_global__avg'] or 0
    
    msgs = Message.objects.filter(destinataire=request.user).order_by('-date_creation')
    nb_msgs = msgs.count()
    
    return render(request, 'plagiat/dashboard_etudiant.html', {
        'themes': themes, 'documents': documents, 'traitements': traitements,
        'theme_form': theme_form, 'doc_form': doc_form, 'theme_approuve': theme_approuve, 'moyennes': moyennes,
        'msgs': msgs, 'nb_msgs': nb_msgs
    })

@login_required
def lancer_test_libre(request, doc_id):
    document = get_object_or_404(Document, pk=doc_id, auteur=request.user)
    analyse = PlagiarismAnalysis.objects.create(code_analyse=f"IA-{uuid.uuid4().hex[:6].upper()}", document_cible=document, statut='TERMINE')
    
    # Utilisation du texte extrait (cache DB)
    text_cible = document.texte_extrait or PlagiarismEngine.extract_text(document.fichier.path)
    # VERSION FINALE EXPERT : Exclusion de soi-même (ID) et de son auteur (Auteur)
    docs_base = Document.objects.filter(
        Q(is_reference=True) | 
        Q(is_test=False)
    ).exclude(id=document.id).exclude(auteur=document.auteur, is_reference=False)
    
    corpus = [
        {'title': d.titre, 'text': d.texte_extrait} 
        for d in docs_base if d.texte_extrait
    ]
    
    res = PlagiarismEngine.analyze_document_against_corpus(text_cible, corpus)
    report = PlagiarismReport.objects.create(
        analyse=analyse, 
        code_rapport=f"REP-{uuid.uuid4().hex[:6].upper()}", 
        taux_global=res['resume_global']['score'], 
        details_json=res
    )
    return redirect('resultat_scan_cordo', report_id=report.id)

# --- COORDONNATEUR ---
@login_required
def cordo_dashboard(request):
    if request.user.role != 'CORDONATEUR': return redirect('home')
    
    if request.method == 'POST':
        if 'btn_test' in request.POST and 'fichier' in request.FILES:
            fichier = request.FILES['fichier']
            # Création d'un document temporaire de test (Audit libre)
            doc = Document.objects.create(
                titre=f"Audit Expert: {fichier.name}",
                fichier=fichier,
                auteur=request.user,
                code_doc=f"EXP-{uuid.uuid4().hex[:6].upper()}",
                is_test=True,
                statut_decision='SCANNED'
            )
            
            # Vérification duplication contenu même pour les tests
            if doc.texte_extrait and Document.objects.exclude(id=doc.id).filter(texte_extrait=doc.texte_extrait).exists():
                doc.delete()
                messages.error(request, "Ce fichier a déjà été scanné (contenu identique détecté).")
                return redirect(f"{reverse('cordo_dashboard')}?tab=v-pills-lab")
            
            # Initialisation de l'analyse
            analyse = PlagiarismAnalysis.objects.create(
                code_analyse=f"AUDIT-{uuid.uuid4().hex[:6].upper()}", 
                document_cible=doc, 
                statut='TERMINE',
                execute_par=request.user
            )
            
            # Utilise le texte extrait par save()
            text_cible = doc.texte_extrait
            if text_cible:
                # VERSION FINALE EXPERT : Exclusion de soi-même (ID) et de son auteur (Auteur)
                docs_base = Document.objects.filter(
                    Q(is_reference=True) | 
                    Q(is_test=False)
                ).exclude(id=doc.id).exclude(auteur=doc.auteur, is_reference=False)
                
                corpus = [
                    {'title': d.titre, 'text': d.texte_extrait} 
                    for d in docs_base if d.texte_extrait
                ]
                
                if not corpus:
                    messages.warning(request, "Base de comparaison vide. Score 0%.")
                else:
                    res = PlagiarismEngine.analyze_document_against_corpus(text_cible, corpus)
                    PlagiarismReport.objects.create(
                        analyse=analyse, 
                        code_rapport=f"REP-{uuid.uuid4().hex[:6].upper()}", 
                        taux_global=res['resume_global']['score'], 
                        details_json=res
                    )
                messages.success(request, f"Audit expert terminé. Score de similarité : {res['resume_global']['score']}%")
            else:
                messages.error(request, "Impossible d'extraire le texte du document.")
            
            return redirect(f"{reverse('cordo_dashboard')}?tab=v-pills-lab")

    docs = Document.objects.filter(is_test=False, is_reference=False).exclude(statut_decision='VALIDE').order_by('-id')
    traitements = PlagiarismAnalysis.objects.all().order_by('-date_analyse')
    themes = Theme.objects.all().order_by('-id')
    tous_docs = Document.objects.all().order_by('titre')
    return render(request, 'plagiat/dashboard_cordo.html', {
        'documents_a_scanner': docs, 
        'traitements': traitements, 
        'themes': themes,
        'tous_les_documents': tous_docs
    })

@login_required
def lancer_detection(request, doc_id):
    document = get_object_or_404(Document, pk=doc_id)
    analyse = PlagiarismAnalysis.objects.create(code_analyse=f"AUDIT-{uuid.uuid4().hex[:6].upper()}", document_cible=document, execute_par=request.user, statut='TERMINE')
    
    # Cache DB ultra-rapide
    text_cible = document.texte_extrait or PlagiarismEngine.extract_text(document.fichier.path)
    docs_base = Document.objects.exclude(id=document.id)
    corpus = [
        {'title': d.titre, 'text': d.texte_extrait} 
        for d in docs_base if d.texte_extrait
    ]
    
    res = PlagiarismEngine.analyze_document_against_corpus(text_cible, corpus)
    report = PlagiarismReport.objects.create(
        analyse=analyse, 
        code_rapport=f"REP-{uuid.uuid4().hex[:6].upper()}", 
        taux_global=res['resume_global']['score'], 
        details_json=res
    )
    document.statut_decision = 'SCANNED'
    document.save()
    return redirect('resultat_scan_cordo', report_id=report.id)

@login_required
def approuver_theme(request, theme_id):
    theme = get_object_or_404(Theme, pk=theme_id)
    theme.statut = 'APPROUVE'
    theme.save()
    
    # Notification Masterclass
    Message.objects.create(
        destinataire=theme.etudiant,
        sujet="Thème Approuvé",
        contenu=f"Félicitations ! Votre thème '{theme.titre}' a été approuvé par le Coordonnateur. Vous pouvez maintenant déposer votre rapport."
    )
    
    messages.success(request, "Thème approuvé et étudiant notifié.")
    return redirect('cordo_dashboard')

@login_required
def rejeter_theme(request, theme_id):
    theme = get_object_or_404(Theme, pk=theme_id)
    theme.statut = 'REJETE'
    theme.save()
    
    # Notification Masterclass
    Message.objects.create(
        destinataire=theme.etudiant,
        sujet="Thème Rejeté",
        contenu=f"Désolé, votre thème '{theme.titre}' a été rejeté. Veuillez contacter votre coordonnateur pour plus de détails ou soumettre un nouveau thème."
    )
    
    messages.warning(request, "Thème rejeté et étudiant notifié.")
    return redirect('cordo_dashboard')

@login_required
def imputer_da(request, doc_id):
    document = get_object_or_404(Document, pk=doc_id)
    document.statut_decision = 'IMPUTE_DA'
    
    custom_message = ""
    if request.method == 'POST':
        custom_message = request.POST.get('message_da', '').strip()
        if custom_message:
            document.observation_da = custom_message
            
    document.save()
    
    # Notifier tous les DA
    das = Personne.objects.filter(role='DA')
    for da in das:
        msg_contenu = f"Le coordonnateur a validé le rapport '{document.titre}' de l'étudiant {document.auteur.get_full_name()}."
        if custom_message:
            msg_contenu += f"\n\nObservation du coordonnateur : {custom_message}"
        Message.objects.create(
            destinataire=da,
            sujet="Nouveau rapport à valider",
            contenu=msg_contenu
        )

    messages.success(request, "Dossier transmis au DA et notifié.")
    return redirect('cordo_dashboard')

@login_required
def rejeter_document_cordo(request, doc_id):
    document = get_object_or_404(Document, pk=doc_id)
    document.statut_decision = 'REJETE'
    document.save()
    
    base_msg = f"Votre rapport '{document.titre}' a été rejeté par le Coordonnateur après analyse. Veuillez consulter les détails du scan et soumettre une version révisée."
    
    if request.method == 'POST':
        custom_message = request.POST.get('message_etudiant', '').strip()
        if custom_message:
            base_msg += f"\n\nMessage du coordonnateur : {custom_message}"

    # Notification Masterclass
    Message.objects.create(
        destinataire=document.auteur,
        sujet="Rapport Rejeté",
        contenu=base_msg
    )
    
    messages.warning(request, "Document rejeté et étudiant notifié.")
    return redirect('cordo_dashboard')

# --- DA ---
@login_required
def da_dashboard(request):
    if request.user.role != 'DA': return redirect('home')
    
    user_form = PersonneForm()
    doc_form = DocumentForm()
    
    if request.method == 'POST':
        if 'btn_upload_existant' in request.POST:
            doc_form = DocumentForm(request.POST, request.FILES)
            if doc_form.is_valid():
                titre_val = doc_form.cleaned_data.get('titre')
                if Document.objects.filter(is_reference=True, titre__iexact=titre_val).exists():
                    messages.error(request, f"Un document de référence nommé '{titre_val}' existe déjà dans le corpus.")
                    return redirect('da_dashboard')
                    
                doc = doc_form.save(commit=False)
                doc.auteur = request.user
                doc.is_reference = True
                doc.code_doc = f"REF-{uuid.uuid4().hex[:6].upper()}"
                doc.save()
                messages.success(request, f"Document '{doc.titre}' injecté avec succès au corpus de référence.")
                return redirect('da_dashboard')
            else:
                messages.error(request, "Erreur lors de l'injection du document.")
                
        elif 'btn_creer_user' in request.POST:
            user_form = PersonneForm(request.POST)
            if user_form.is_valid():
                user = user_form.save(commit=False)
                # Mot de passe par défaut pour les nouveaux comptes
                pwd = "IbamPassword2024"
                user.password = make_password(pwd)
                user.save()
                messages.success(request, f"Compte créé pour {user.get_full_name()}. Mot de passe provisoire : {pwd}")
                return redirect('da_dashboard')
            else:
                messages.error(request, "Erreur lors de la création du compte.")

    docs_da = Document.objects.filter(statut_decision__in=['IMPUTE_DA', 'VALIDE'])
    rapports = PlagiarismReport.objects.filter(analyse__document_cible__in=docs_da).order_by('-date_generation')
    utilisateurs = Personne.objects.all()
    documents_corpus = Document.objects.filter(is_reference=True).order_by('-date_chargement')
    
    return render(request, 'plagiat/dashboard_da.html', {
        'traitements': rapports, 
        'utilisateurs': utilisateurs, 
        'user_form': user_form,
        'doc_form': doc_form,
        'documents': documents_corpus
    })

@login_required
def valider_rapport(request, doc_id):
    document = get_object_or_404(Document, pk=doc_id)
    document.est_valide = True
    document.statut_decision = 'VALIDE'
    document.save()
    import datetime
    date_val = datetime.datetime.now().strftime('%d/%m/%Y à %H:%M')
    
    from .utils_pdf import save_certificate_pdf
    pdf_path = save_certificate_pdf(document)

    msg_text = (
        f"Félicitations {document.auteur.first_name} !\n\n"
        f"Votre rapport intitulé '{document.titre}' a été officiellement VALIDÉ par la Direction Académique.\n"
        f"Vous trouverez ci-joint votre Certificat de Conformité au format PDF, signé par le Docteur Lucien Zaongo.\n\n"
        f"Ce document est requis pour votre passage en soutenance.\n"
        f"Cordialement,\nL'administration IBAM."
    )

    # Notification avec le fichier joint
    Message.objects.create(
        destinataire=document.auteur,
        sujet="Certificat Officiel de Soutenance - IBAM",
        contenu=msg_text,
        fichier_joint=pdf_path if pdf_path else None
    )
    
    messages.success(request, "Rapport validé. Le certificat PDF a été généré et envoyé à l'étudiant.")
    return redirect('da_dashboard')

@login_required
def certificat_conformite(request, doc_id):
    document = get_object_or_404(Document, pk=doc_id)
    # On autorise l'accès uniquement à l'auteur ou au personnel (Cordo/DA)
    if document.auteur != request.user and request.user.role not in ['CORDONATEUR', 'DA']:
        messages.error(request, "Accès refusé.")
        return redirect('home')
        
    if not document.est_valide:
        messages.error(request, "Ce document n'a pas encore été certifié.")
        return redirect('home')
        
    return render(request, 'plagiat/certificat.html', {'document': document})

@login_required
def da_editer_user(request, user_id):
    user = get_object_or_404(Personne, id=user_id)
    return redirect('da_dashboard')

@login_required
def da_supprimer_user(request, user_id):
    user = get_object_or_404(Personne, id=user_id)
    user.delete()
    return redirect('da_dashboard')

# --- AUTRES ---
@login_required
def consulter_rapport(request, report_id):
    rapport = get_object_or_404(PlagiarismReport, pk=report_id)
    
    # Sécurité Masterclass : Un étudiant ne peut voir que ses propres rapports
    if request.user.role == 'ETUDIANT' and rapport.analyse.document_cible.auteur != request.user:
        messages.error(request, "Accès non autorisé : ce rapport ne vous appartient pas.")
        return redirect('etudiant_dashboard')
        
    return render(request, 'plagiat/rapport_detaille.html', {'resultat': rapport})

@login_required
def resultat_scan_cordo(request, report_id):
    rapport = get_object_or_404(PlagiarismReport, pk=report_id)
    return render(request, 'plagiat/resultat_scan_cordo.html', {'rapport': rapport})

@login_required
def enregistrer_justification(request, doc_id):
    document = get_object_or_404(Document, id=doc_id)
    if request.method == 'POST':
        document.justification = request.POST.get('justification')
        document.save()
    return redirect('etudiant_dashboard')

@login_required
def consultation_justificatifs(request):
    docs = Document.objects.exclude(justification__isnull=True)
    return render(request, 'plagiat/justificatifs_liste.html', {'documents': docs})

@login_required
def comparer_documents_view(request):
    if request.method == 'POST':
        doc1_id = request.POST.get('doc1')
        doc2_id = request.POST.get('doc2')
        active_tab = request.POST.get('active_tab', 'v-pills-cross')
        
        if doc1_id and doc2_id and doc1_id != doc2_id:
            doc1 = get_object_or_404(Document, id=doc1_id)
            doc2 = get_object_or_404(Document, id=doc2_id)
            
            try:
                # Utilisation des textes déjà extraits
                text1 = doc1.texte_extrait or PlagiarismEngine.extract_text(doc1.fichier.path)
                text2 = doc2.texte_extrait or PlagiarismEngine.extract_text(doc2.fichier.path)
                
                if text1 and text2:
                    corpus = [{'title': doc2.titre, 'text': text2}]
                    res = PlagiarismEngine.analyze_document_against_corpus(text1, corpus)
                    
                    # Stockage du résultat en session pour affichage sur le dashboard
                    request.session['derniere_comparaison'] = {
                        'doc1_titre': doc1.titre,
                        'doc2_titre': doc2.titre,
                        'score': res['resume_global']['score']
                    }
                    messages.success(request, "Comparaison SBERT terminée.")
                else:
                    messages.error(request, "Impossible d'extraire le texte des documents sélectionnés.")
            except Exception as e:
                messages.error(request, f"Erreur technique lors de la comparaison : {str(e)}")
        elif doc1_id == doc2_id:
            messages.warning(request, "Veuillez sélectionner deux documents différents pour la comparaison.")
            
        return redirect(f"{reverse('cordo_dashboard')}?tab={active_tab}")
    return redirect('cordo_dashboard')
