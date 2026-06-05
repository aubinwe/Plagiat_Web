import io
from django.template.loader import get_template
from xhtml2pdf import pisa
from django.core.files.base import ContentFile

class PDFGenerator:
    """
    Service Masterclass de génération de certificats d'intégrité académique.
    """
    
    @staticmethod
    def generate_plagiarism_report(report_obj):
        """
        Génère un PDF certifié pour un objet PlagiarismReport.
        """
        template = get_template('plagiat/pdf/rapport_certifie.html')
        context = {
            'report': report_obj,
            'analysis': report_obj.analyse,
            'document': report_obj.analyse.document_cible,
            'details': report_obj.details_json
        }
        
        html = template.render(context)
        result = io.BytesIO()
        
        # Création du PDF
        pisa_status = pisa.CreatePDF(io.BytesIO(html.encode("utf-8")), dest=result)
        
        if pisa_status.err:
            return None
            
        # Sauvegarde dans le modèle
        filename = f"Certificat_{report_obj.code_rapport}.pdf"
        report_obj.pdf_report.save(filename, ContentFile(result.getvalue()), save=True)
        return report_obj.pdf_report.url
