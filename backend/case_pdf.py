from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.pagesizes import A4
def render(row):
    buf=BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=A4,title='Return investigation',leftMargin=46,rightMargin=46,topMargin=44,bottomMargin=44)
    styles=getSampleStyleSheet()
    styles['Heading2'].textColor='#5546bf'
    items=[]
    def para(value,kind='BodyText'):
        items.append(Paragraph(escape(str(value)),styles[kind]))
    r=row['response']
    p=r['prediction']
    para('ReturnEase   /   '+row['_id'],'Heading1')
    para(row['created']+'   |   '+row['status'])
    para('Internal investigation · Synthetic data · No automatic decision')
    para('Claim','Heading2')
    para('  ·  '.join(k.replace('_',' ')+' = '+str(v) for k,v in row['request']['claim'].items()))
    para(row['request']['question'])
    para('Model assessment','Heading2')
    para(p['predicted_class']+'   /   '+p['model'])
    para('  ·  '.join(f'{k} {v:.2%}' for k,v in p['scores'].items()))
    para(f"SHAP, percentage points from {p['base']:.2%}  |  "+'  ·  '.join(f"{k.replace('_',' ')} {v*100:+.2f}" for k,v in p['shap'].items()))
    para('Review guidance','Heading2')
    para(r['internal_action'])
    para(r['answer'])
    para('Source notes','Heading2')
    for v in r['citations']:
        para(v['code']+'   '+v['section']+'   |   '+v['url'])
    if not r['citations']:
        para('No verified passage. Check the applicable policy manually.')
    if r['draft']:
        para('Buyer draft for review','Heading2')
        para(r['draft'])
    para('Tools  /  '+' > '.join(r['tools'])+'   |   '+r['engine'])
    doc.build(items)
    return buf.getvalue()
