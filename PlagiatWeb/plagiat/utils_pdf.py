import os
from io import BytesIO
from django.template.loader import get_template
from xhtml2pdf import pisa
from django.conf import settings

def render_to_pdf(template_src, context_dict={}):
    template = get_template(template_src)
    html  = template.render(context_dict)
    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
    if not pdf.err:
        return result.getvalue()
    return None

def save_certificate_pdf(document):
    from datetime import datetime
    context = {
        'document': document,
        'today': datetime.now(),
    }
    pdf_content = render_to_pdf('plagiat/certificat_pdf.html', context)
    if pdf_content:
        # Créer le répertoire si besoin
        folder = os.path.join(settings.MEDIA_ROOT, 'notifications')
        if not os.path.exists(folder):
            os.makedirs(folder)
            
        filename = f"Certificat_{document.code_doc}.pdf"
        filepath = os.path.join(folder, filename)
        with open(filepath, 'wb') as f:
            f.write(pdf_content)
        
        # Retourne le chemin relatif pour FileField
        return os.path.join('notifications', filename)
    return None
