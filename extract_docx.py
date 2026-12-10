import zipfile, xml.etree.ElementTree as ET
from pathlib import Path

p = Path('GOURITY_GUDIYA_Complete_Technical_Blueprint.docx')
print('DOCX_EXISTS', p.exists())
with zipfile.ZipFile(p) as z:
    names = [n for n in z.namelist() if n.endswith('document.xml')]
    if not names:
        print('NO_DOCUMENT_XML')
    else:
        data = z.read(names[0])
        root = ET.fromstring(data)
        ns = {'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        texts=[]
        for para in root.findall('.//w:p', ns):
            pieces=[]
            for t in para.findall('.//w:t', ns):
                text = t.text or ''
                pieces.append(text)
            para_text = ''.join(pieces)
            if para_text.strip():
                texts.append(para_text)
        print('\n'.join(texts[:150]))
