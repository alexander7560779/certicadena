"""Diseno UBI para certificados nuevos. Los PDF emitidos no se modifican."""
from io import BytesIO
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth

ASSETS = Path(__file__).resolve().parent / 'static' / 'certificados'
NAVY = HexColor('#073574')
INK = HexColor('#122D55')
GOLD = HexColor('#EBC444')
GRAY = HexColor('#58667A')


def crear_pdf(codigo, alumno, curso, direccion):
    output = BytesIO()
    c = canvas.Canvas(output, pagesize=(842, 595), invariant=1)
    c.setTitle('Certificado de participación - '+codigo)
    c.setAuthor('CertiCadena - Proyecto académico')
    c.setFillColor(HexColor('#FCFBF7')); c.rect(0,0,842,595,fill=1,stroke=0)
    c.setFillColor(NAVY); c.rect(0,0,112,595,fill=1,stroke=0)
    c.saveState(); c.setFillAlpha(.10)
    for y in (75,190,305):
        c.drawImage(ImageReader(str(ASSETS/'ubi_identidad.jpg')),0,y,112,112)
    c.restoreState()
    c.drawImage(ImageReader(str(ASSETS/'ubi_identidad.jpg')),12,463,88,88)
    c.setFillColor(GOLD); c.rect(110,0,3,595,fill=1,stroke=0)
    c.setFillColor(HexColor('#FFFFFF')); c.setFont('Helvetica-Bold',10)
    c.drawCentredString(56,443,'UBI LA PAZ')
    c.saveState();c.translate(57,110);c.rotate(90);c.setFont('Helvetica',8)
    c.drawString(0,0,'CONOCIMIENTO  /  TECNOLOGÍA  /  INTEGRIDAD');c.restoreState()
    # Líneas de composición; el contenido tiene un área independiente del fondo.
    c.setStrokeColor(GOLD);c.setLineWidth(.65);c.rect(133,84,687,489,stroke=1,fill=0)
    c.setStrokeColor(HexColor('#E4E8ED'));c.setLineWidth(.5);c.rect(139,90,675,477,stroke=1,fill=0)
    c.setFillColor(INK);c.setFont('Helvetica-Bold',14)
    c.drawString(157,541,'UNIVERSIDAD BOLIVIANA')
    c.drawString(157,521,'DE INFORMÁTICA')
    c.setFillColor(GRAY);c.setFont('Helvetica',9);c.drawString(157,501,'LA PAZ  |  FORMACIÓN Y TECNOLOGÍA')
    c.setFillColor(INK);c.setFont('Times-Bold',43);c.drawString(157,439,'CERTIFICADO')
    c.setFont('Helvetica',15);c.drawString(160,414,'D E   P A R T I C I P A C I Ó N')
    c.setFillColor(GOLD);c.rect(157,397,630,2,fill=1,stroke=0)
    # Marca institucional tenue que nunca oculta la identidad del participante.
    c.saveState();c.setFillAlpha(.035)
    c.drawImage(ImageReader(str(ASSETS/'ubi_identidad.jpg')),388,208,170,170)
    c.restoreState()
    def center(text,y,size=12,font='Helvetica',color=INK):
        c.setFillColor(color);c.setFont(font,size);c.drawCentredString(475,y,text)
    def block(text,y,size,font,max_width=610):
        words=' '.join(str(text).split()).split(' '); lines=[]; line=''
        for word in words:
            candidate=(line+' '+word).strip()
            if stringWidth(candidate,font,size)>max_width and line:
                lines.append(line);line=word
            else:line=candidate
        if line:lines.append(line)
        if len(lines)>2 or any(stringWidth(x,font,size)>max_width for x in lines):
            size=min(size,max_width/max(stringWidth(x,font,1) for x in lines))
            lines=[' '.join(words)]
            size=min(size,max_width/max(stringWidth(lines[0],font,1),1))
        for i,line in enumerate(lines):center(line,y+(len(lines)-1)*size*.54-i*size*1.08,size,font)
    center('Se otorga el presente certificado a',372,12,'Helvetica',GRAY)
    name=' '.join((alumno['nombres']+' '+alumno['apellidos']).split()).title()
    block(name,330,29,'Times-Bold')
    c.setStrokeColor(GOLD);c.setLineWidth(.7);c.line(276,304,674,304)
    center('Por su participación en el curso',282,12,'Helvetica',GRAY)
    block(curso['nombre'],252,21,'Helvetica-Bold')
    c.setFillColor(HexColor('#EFF3F9'));c.roundRect(371,200,208,28,14,fill=1,stroke=0)
    center(str(curso['horas'])+' HORAS ACADÉMICAS',210,10,'Helvetica-Bold')
    c.setStrokeColor(HexColor('#D5DDE8'));c.line(157,180,787,180)
    c.setFillColor(INK);c.setFont('Helvetica-Bold',10);c.drawString(157,157,'REGISTRO DIGITAL VERIFICABLE')
    c.setFont('Helvetica',9);c.setFillColor(GRAY)
    c.drawString(157,141,'La huella SHA-256 del PDF se registra en el contrato inteligente.')
    c.drawString(157,127,'Comprueba el archivo original y su código en CertiCadena.')
    c.setFont('Helvetica',8);c.drawString(157,106,'Proyecto académico · Diseño institucional de referencia · CertiCadena')
    c.setStrokeColor(GOLD);c.setLineWidth(1.3);c.circle(752,140,25,stroke=1,fill=0)
    c.setFillColor(INK);c.setFont('Helvetica-Bold',10);c.drawCentredString(752,143,'SHA')
    c.setFont('Helvetica',10);c.drawCentredString(752,130,'256')
    c.setFillColor(NAVY);c.rect(112,0,730,65,fill=1,stroke=0)
    c.setFillColor(GOLD);c.setFont('Helvetica-Bold',7.5);c.drawString(157,45,'CÓDIGO DE CERTIFICADO')
    c.setFillColor(HexColor('#FFFFFF'));c.setFont('Helvetica',8);c.drawString(285,45,codigo)
    c.setFont('Helvetica',7.5);c.drawString(157,29,'BILLETERA DEL EMISOR: '+direccion)
    c.setFillColor(HexColor('#C8D6EC'));c.setFont('Helvetica',7)
    c.drawString(157,15,'Conserva el PDF original. Cualquier modificación cambia su huella digital.')
    c.save()
    return output.getvalue()
