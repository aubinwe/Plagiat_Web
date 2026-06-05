"""
IBAM Plagiarism Engine v3.0 — Analyse par Chapitre
====================================================
Architecture :
- Détection automatique des chapitres du rapport de stage
- Classification : chapitres STANDARD (présentation, remerciements, etc.)
  vs chapitres CONTENU (analyse, conception, réalisation)
- Score global calculé UNIQUEMENT sur les chapitres contenu
- Les chapitres standard sont analysés et affichés séparément (informatif)
"""

import os
import re
import fitz  # PyMuPDF
import time
from docx import Document as DocxDocument
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import logging
import numpy as np
from sentence_transformers import SentenceTransformer, util
import torch

logger = logging.getLogger(__name__)


# ============================================================
# CLASSIFICATION DES CHAPITRES
# ============================================================
STANDARD_CHAPTER_PATTERNS = [
    r"remerciements?", r"d[ée]dicace", r"avant[- ]propos", r"sommaire",
    r"table\s+des\s+mati[eè]res", r"liste\s+des\s+\w+", r"sigles?\s+et\s+abr[eé]viations?",
    r"figures?\s+et\s+graphiques?", r"bibliographie", r"webographie", r"annexes?",
    r"pr[eé]sentation\s+des\s+structures?", r"cadre\s+institutionnel",
    r"introduction\s+g[eé]n[eé]rale", r"conclusion\s+g[eé]n[eé]rale", r"bilan\s+du\s+stage",
]

# Chapitres qui COMPTENT pour le score officiel
CORE_CONTENT_CHAPTER_PATTERNS = [
    r"(analyse|conception|r[eé]alisation|impl[eé]mentation)",
    r"[eé]tude\s+pr[eé]alable",
    r"expressions?\s+des\s+besoins",
    r"mod[eé]lisation",
    r"d[eé]veloppement",
]

# Autres chapitres de contenu (non comptés si l'utilisateur veut un focus strict sur l'ingénierie)
CONTENT_CHAPTER_PATTERNS = [
    r"chapitre\s+([ivxlcdm]+|\d+)",
    r"partie\s+([ivxlcdm]+|\d+)",
    r"revue\s+de\s+litt[eé]rature",
    r"[eé]tat\s+de\s+l['']art",
]

# Seuils de détection
SEUIL_SUSPICION_CONTENU = 52      # Pour chapitres contenu (plus strict)
SEUIL_SUSPICION_STANDARD = 65     # Pour chapitres standard (très haut = vrai plagiat seulement)
SEUIL_COPIE_DIRECTE = 91
SEUIL_PARAPHRASE = 74
SEUIL_SIMILARITE = 58
MIN_SEGMENT_MOTS = 10
MIN_CHAPITRE_CHARS = 200          # Un chapitre doit avoir au moins 200 chars pour être analysé


class ChapterSegment:
    """Représente un chapitre du rapport."""
    def __init__(self, titre, texte, is_standard=False, position=0):
        self.titre = titre.strip()
        self.texte = texte.strip()
        self.is_standard = is_standard
        self.position = position

    def __repr__(self):
        t = "STANDARD" if self.is_standard else "CONTENU"
        return f"[{t}] {self.titre[:50]} ({len(self.texte)} chars)"


class PlagiarismEngine:
    _model = None
    _corpus_cache = {}  # { 'hash': { 'embeddings': tensor, 'vectorizer': obj, ... } }
    _last_corpus_hash = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            # Utilisation du modèle multilingue optimisé pour la performance (MiniLM)
            cls._model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        return cls._model

    @staticmethod
    def extract_text(file_path):
        if not file_path or not os.path.exists(file_path):
            return ""
        ext = file_path.lower().split('.')[-1]
        text = ""
        try:
            if ext == 'pdf':
                # Utilisation de PyMuPDF (fitz) beaucoup plus rapide que PyPDF2
                doc = fitz.open(file_path)
                for page in doc:
                    text += page.get_text() + "\n"
                doc.close()
            elif ext in ['doc', 'docx']:
                doc = DocxDocument(file_path)
                for para in doc.paragraphs:
                    text += para.text + "\n"
            else:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    text = f.read()
            return text.strip()
        except Exception as e:
            logger.error(f"Erreur extraction ({ext}): {e}")
            return ""

    @staticmethod
    def _detect_chapters(text: str) -> list:
        text = re.sub(r'\r\n', '\n', text)
        text = re.sub(r'\n{3,}', '\n\n', text)

        chapter_splitter = re.compile(
            r'\n\s*(?:'
            r'(chapitre\s+(?:[ivxlcdm]+|\d+)[^\n]*)'
            r'|(partie\s+(?:[ivxlcdm]+|\d+)[^\n]*)'
            r'|(section\s+(?:[ivxlcdm]+|\d+)[^\n]*)'
            r'|([IVXLCDM]{1,6}[\s\.\-]+[A-ZÀ-Ü][^\n]{3,60})'
            r'|((?:remerciements?|d[ée]dicace|avant[- ]propos|sommaire|table\s+des\s+mati[eè]res'
            r'|liste\s+des\s+\w+|r[ée]sum[ée]|abstract|bibliographie|webographie|annexes?'
            r'|conclusion\s+g[eé]n[eé]rale|introduction\s+g[eé]n[eé]rale|glossaire)[^\n]*)'
            r')\s*\n',
            re.IGNORECASE
        )

        splits = []
        for m in chapter_splitter.finditer(text):
            titre = m.group(0).strip()
            if titre:
                splits.append((m.start(), titre))

        if not splits:
            return [ChapterSegment("Document complet", text, is_standard=False, position=0)]

        chapters = []
        for i, (start, titre) in enumerate(splits):
            end = splits[i + 1][0] if i + 1 < len(splits) else len(text)
            contenu = text[start:end].strip()
            if len(contenu) < MIN_CHAPITRE_CHARS: continue
            is_std = PlagiarismEngine._is_standard_chapter(titre)
            chapters.append(ChapterSegment(titre, contenu, is_standard=is_std, position=i))

        return chapters if chapters else [ChapterSegment("Document complet", text, is_standard=False, position=0)]

    @staticmethod
    def _is_core_chapter(titre: str) -> bool:
        t = titre.lower().strip()
        for pattern in CORE_CONTENT_CHAPTER_PATTERNS:
            if re.search(pattern, t, re.IGNORECASE): return True
        return False

    @staticmethod
    def _is_standard_chapter(titre: str) -> bool:
        t = titre.lower().strip()
        for pattern in STANDARD_CHAPTER_PATTERNS:
            if re.search(pattern, t, re.IGNORECASE): return True
        return False

    @staticmethod
    def _analyze_batch_optimized(sentences, corpus_embeddings, corpus_items, tfidf_global, seuil: int) -> dict:
        """Version batchée pour analyser plusieurs phrases d'un coup."""
        if not sentences:
            return {"score": 0, "tfidf_score": round(tfidf_global, 1), "segments_analyses": 0, "segments_suspects": 0, "details": []}

        try:
            model = PlagiarismEngine.get_model()
            # Encodage par batch des phrases
            sent_embeddings = model.encode(sentences, convert_to_tensor=True, show_progress_bar=False, batch_size=32)
            
            # Similarité cosinus matricielle
            all_cos_scores = util.cos_sim(sent_embeddings, corpus_embeddings)
            
            suspects = []
            total_sbert = 0
            suspect_count = 0
            
            # Conversion en numpy pour traitement rapide
            scores_np = all_cos_scores.cpu().numpy()
            
            for i, sent in enumerate(sentences):
                scores_row = scores_np[i]
                best_idx = np.argmax(scores_row)
                best_score = float(scores_row[best_idx]) * 100
                
                if best_score > seuil:
                    suspect_count += 1
                    total_sbert += best_score
                    if best_score > SEUIL_COPIE_DIRECTE: ptype, justif = "Copie Directe", "Texte identique."
                    elif best_score > SEUIL_PARAPHRASE: ptype, justif = "Paraphrase", "Reformulation proche."
                    else: ptype, justif = "Similarité", "Idées similaires."
                    
                    suspects.append({
                        "extrait": sent, 
                        "source": corpus_items[best_idx]['title'], 
                        "score": round(best_score, 1), 
                        "type": ptype, 
                        "justification": justif
                    })
            
            n = len(sentences)
            avg_sbert = (total_sbert / n) if n > 0 else 0
            final_score = min(100, (tfidf_global * 0.35) + (avg_sbert * 0.65))
            
            return {
                "score": round(final_score, 1), 
                "tfidf_score": round(tfidf_global, 1), 
                "segments_analyses": n, 
                "segments_suspects": suspect_count, 
                "fraud_density": round((suspect_count/n)*100 if n>0 else 0, 1), 
                "details": suspects
            }
        except Exception as e:
            logger.error(f"Erreur Batch SBERT: {e}")
            return {"score": 0, "segments_suspects": 0, "segments_analyses": len(sentences), "tfidf_score": round(tfidf_global, 1)}

    @staticmethod
    def analyze_document_against_corpus(target_text, corpus_items, **kwargs):
        if not target_text or not corpus_items: return PlagiarismEngine._generate_empty_report()
        
        start_time = time.time()
        # 1. Gestion du Corpus et Cache (Hachage plus robuste)
        corpus_hash = f"{len(corpus_items)}_{sum(len(item['text']) for item in corpus_items[:10])}_{corpus_items[0]['title'] if corpus_items else ''}"
        model = PlagiarismEngine.get_model()
        
        if PlagiarismEngine._last_corpus_hash != corpus_hash:
            logger.info("--- MASTERCLASS: Recalcul des embeddings du corpus ---")
            corpus_texts = [item['text'] for item in corpus_items]
            # Encodage du corpus
            corpus_embeddings = model.encode(corpus_texts, convert_to_tensor=True, show_progress_bar=False, batch_size=16)
            
            # Liste experte de stop-words français pour ignorer le "bruit" académique
            french_sw = [
                'le', 'la', 'les', 'de', 'du', 'des', 'un', 'une', 'et', 'en', 'ce', 'ces', 'est', 'au', 'aux',
                'par', 'sur', 'pour', 'que', 'qui', 'dans', 'une', 'mon', 'ma', 'votre', 'notre', 'nos', 
                'avec', 'été', 'être', 'avoir', 'fait', 'faire', 'mais', 'ou', 'donc', 'car', 'ni', 'or',
                'université', 'institut', 'rapport', 'stage', 'étudiant', 'présentation', 'remerciements',
                'dans', 'sous', 'vers', 'chez', 'cette', 'depuis', 'pendant', 'alors', 'ainsi', 'entre'
            ]
            
            # Utilisation de n-grammes (1, 2) pour détecter des séquences de mots et non plus des mots isolés
            vectorizer = TfidfVectorizer(
                ngram_range=(1, 2), 
                stop_words=french_sw,
                min_df=1, 
                max_features=12000,
                sublinear_tf=True # Lissage pour éviter que la répétition d'un mot n'explose le score
            )
            tfidf_matrix = vectorizer.fit_transform(corpus_texts)
            
            PlagiarismEngine._corpus_cache = {
                'embeddings': corpus_embeddings,
                'vectorizer': vectorizer,
                'tfidf_matrix': tfidf_matrix
            }
            PlagiarismEngine._last_corpus_hash = corpus_hash
            logger.info(f"--- Corpus encodé en {time.time() - start_time:.2f}s ---")
        
        cached = PlagiarismEngine._corpus_cache
        c_embeddings = cached['embeddings']
        c_vectorizer = cached['vectorizer']
        c_tfidf_matrix = cached['tfidf_matrix']

        # 2. Découpage en chapitres et collecte de TOUTES les phrases
        chapters = PlagiarismEngine._detect_chapters(target_text)
        
        all_sentences = []
        chapter_map = [] # [(chapter_idx, sentence_in_chap_idx), ...]
        
        def get_sentences(text):
            return [
                s.strip() for s in re.split(r'(?<=[.!?])\s+', text)
                if len(s.strip()) > 20 and len(s.strip().split()) >= MIN_SEGMENT_MOTS
            ]

        for i, ch in enumerate(chapters):
            sentences = get_sentences(ch.texte)
            for j, sent in enumerate(sentences):
                all_sentences.append(sent)
                chapter_map.append(i)

        if not all_sentences:
            return PlagiarismEngine._generate_empty_report()

        # 3. Optimisation TF-IDF par phrase (Filtrage)
        t_tfidf = time.time()
        
        # TF-IDF global pour le score
        document_tfidf = c_vectorizer.transform([target_text])
        tfidf_sims = cosine_similarity(document_tfidf, c_tfidf_matrix).flatten()
        tfidf_global = float(np.max(tfidf_sims)) * 100 if len(tfidf_sims) > 0 else 0
        
        # Au lieu de tout encoder dans SBERT, si all_sentences > 350, on pré-filtre avec TF-IDF
        MAX_SENTENCES = 350
        filtered_indices = list(range(len(all_sentences)))
        
        if len(all_sentences) > MAX_SENTENCES:
            sentences_tfidf = c_vectorizer.transform(all_sentences)
            sim_matrix = cosine_similarity(sentences_tfidf, c_tfidf_matrix)
            max_sims = np.max(sim_matrix, axis=1)
            filtered_indices = np.argsort(-max_sims)[:MAX_SENTENCES].tolist()
            filtered_indices.sort()
            
        sentences_to_encode = [all_sentences[i] for i in filtered_indices]
        
        logger.info(f"--- Pré-filtrage TF-IDF calculé en {time.time() - t_tfidf:.2f}s. {len(sentences_to_encode)} phrases gardées/{len(all_sentences)} ---")

        # 4. ENCODAGE MASSIF SBERT sur les phrases filtrées
        t_sbert = time.time()
        all_embeddings = model.encode(sentences_to_encode, convert_to_tensor=True, show_progress_bar=False, batch_size=32)
        
        all_cos_scores = util.cos_sim(all_embeddings, c_embeddings).cpu().numpy()
        logger.info(f"--- SBERT Massive Batch terminé en {time.time() - t_sbert:.2f}s pour {len(sentences_to_encode)} phrases ---")

        # 5. Redistribution et Agrégation
        num_chapters = len(chapters)
        chapter_results = [
            {"score_sbert_sum": 0, "suspect_count": 0, "sent_count": 0, "details": [], "titre": ch.titre, "is_core": PlagiarismEngine._is_core_chapter(ch.titre)} 
            for ch in chapters
        ]

        # Attribution initale (bruit de fond sémantique normal ~12% pour les phrases non analysées)
        for c_idx in chapter_map:
            chapter_results[c_idx]["sent_count"] += 1
            chapter_results[c_idx]["score_sbert_sum"] += 12.0

        for enum_idx, filter_idx in enumerate(filtered_indices):
            chap_idx = chapter_map[filter_idx]
            score_row = all_cos_scores[enum_idx]
            best_corpus_idx = np.argmax(score_row)
            best_score = float(score_row[best_corpus_idx]) * 100
            
            cres = chapter_results[chap_idx]
            # Replace background baseline with true score
            cres["score_sbert_sum"] += (best_score - 12.0)
            
            seuil = SEUIL_SUSPICION_CONTENU if cres["is_core"] else SEUIL_SUSPICION_STANDARD
            
            if best_score > seuil:
                cres["suspect_count"] += 1
                
                if best_score > SEUIL_COPIE_DIRECTE: ptype, justif = "Copie Directe", "Texte identique."
                elif best_score > SEUIL_PARAPHRASE: ptype, justif = "Paraphrase", "Reformulation proche."
                else: ptype, justif = "Similarité", "Idées similaires."
                
                cres["details"].append({
                    "extrait": all_sentences[filter_idx],
                    "source": corpus_items[best_corpus_idx]['title'],
                    "score": round(best_score, 1),
                    "type": ptype,
                    "justification": justif
                })

        # 6. Calcul des scores finaux par chapitre
        final_chapters_res = []
        for cres in chapter_results:
            n = cres["sent_count"]
            avg_sbert = (cres["score_sbert_sum"] / n) if n > 0 else 0
            
            # CALCUL EXPERT : On pondère le score par la densité de segments suspects
            # Si beaucoup de phrases sont plagiées, le score doit grimper même si la moyenne sémantique est basse.
            density_boost = (cres["suspect_count"] / n * 100) if n > 0 else 0
            
            # Formule Maître : 20% TF-IDF Lexical, 50% Moyenne Sémantique SBERT, 30% Densité de Fraude
            # Cela permet de sanctionner sévèrement les blocs de texte copiés.
            f_score = (tfidf_global * 0.20) + (avg_sbert * 0.50) + (density_boost * 0.30)
            f_score = min(100, f_score) if n > 0 else 0
            
            final_chapters_res.append({
                "titre": cres["titre"],
                "type": "CORE" if cres["is_core"] else "STANDARD",
                "inclus_score": cres["is_core"],
                "score": round(f_score, 1),
                "tfidf_score": round(tfidf_global, 1),
                "segments_analyses": n,
                "segments_suspects": cres["suspect_count"],
                "fraud_density": round((cres["suspect_count"]/n)*100 if n>0 else 0, 1),
                "details": sorted(cres["details"], key=lambda x: -x['score'])[:20]
            })

        # 7. Résumé Global
        core_res = [r for r in final_chapters_res if r["inclus_score"]]
        if core_res:
            score_global = round(sum(r["score"] for r in core_res) / len(core_res), 1)
            total_seg = sum(r["segments_analyses"] for r in core_res)
            total_sus = sum(r["segments_suspects"] for r in core_res)
        else:
            score_global = round(sum(r["score"] for r in final_chapters_res)/len(final_chapters_res), 1)
            total_seg = sum(r["segments_analyses"] for r in final_chapters_res)
            total_sus = sum(r["segments_suspects"] for r in final_chapters_res)

        logger.info(f"--- Analyse terminée en {time.time() - start_time:.2f}s. Score Global: {score_global}% ---")

        return {
            "resume_global": {
                "score": score_global, 
                "niveau_risque": "CRITIQUE" if score_global > 50 else ("ÉLEVÉ" if score_global > 30 else ("MODÉRÉ" if score_global > 15 else "FAIBLE")), 
                "fraud_density": round((total_sus/total_seg*100) if total_seg>0 else 0, 1), 
                "segments_analyses": total_seg, 
                "segments_suspects": total_sus, 
                "nb_chapitres_contenu": len(core_res), 
                "nb_chapitres_standard": len(final_chapters_res) - len(core_res)
            },
            "analyse_par_chapitre": final_chapters_res,
            "analyse_detaillee": sorted([d for r in final_chapters_res for d in r['details']], key=lambda x: -x['score'])[:50],
            "tfidf_insight": round(tfidf_global, 1),
            "diagnostic": {
                "methode": "Masterclass Batch Engine v4.0",
                "temps_execution": f"{time.time() - start_time:.1f}s"
            }
        }

    @staticmethod
    def _generate_empty_report():
        return {
            "resume_global": {"score": 0, "niveau_risque": "NUL", "fraud_density": 0, "segments_analyses": 0, "segments_suspects": 0}, 
            "analyse_par_chapitre": [], 
            "analyse_detaillee": [], 
            "diagnostic": {"methode": "Aucun texte trouvé."}
        }
