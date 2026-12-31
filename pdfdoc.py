"""Compact A4 PDF writer using standard PDF fonts (Latin text)."""
import json,textwrap
from pathlib import Path
from ledger import money,qty
BLUE='0.09 0.18 0.30'; GRAY='0.38 0.43 0.49'; TEAL='0.02 0.42 0.38'
def literal(v):
    s=str(v or '').encode('cp1252','replace').decode('cp1252')
    return s.replace('\\','\\\\').replace('(','\\(').replace(')','\\)').replace('\r',' ').replace('\n',' ')
class PDF:
    def __init__(self):self.pages=[];self.new()
    def new(self):self.ops=[];self.pages.append(self.ops)
    def text(self,x,y,s,size=10,bold=False,color=BLUE):
        self.ops.append(f'BT /F{2 if bold else 1} {size} Tf {color} rg 1 0 0 1 {x} {842-y} Tm ({literal(s)}) Tj ET')
    def line(self,x,y,x2):self.ops.append(f'0.83 0.87 0.90 RG 0.6 w {x} {842-y} m {x2} {842-y} l S')
    def box(self,x,y,w,h,color):self.ops.append(f'{color} rg {x} {842-y-h} {w} {h} re f')
    def save(self,path):
        objs=[b'<< /Type /Catalog /Pages 2 0 R >>',None,b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'];refs=[]
        for ops in self.pages:
            page=len(objs)+1;stream=page+1;refs.append(f'{page} 0 R')
            objs.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {stream} 0 R >>'.encode())
            b='\n'.join(ops).encode('cp1252','replace');objs.append(f'<< /Length {len(b)} >>\nstream\n'.encode()+b+b'\nendstream')
        objs[1]=f'<< /Type /Pages /Kids [{" ".join(refs)}] /Count {len(refs)} >>'.encode()
        out=bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'); offsets=[0]
        for n,b in enumerate(objs,1):offsets.append(len(out));out+=f'{n} 0 obj\n'.encode()+b+b'\nendobj\n'
        xref=len(out);out+=f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode()
        for off in offsets[1:]:out+=f'{off:010d} 00000 n \n'.encode()
        out+=f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode();Path(path).write_bytes(out)
def wrapped(s,width=60):return [a for line in str(s or '').splitlines() for a in textwrap.wrap(line,width=width,break_long_words=True)]
def document(ledger,id,path):
    d=ledger.one('SELECT * FROM docs WHERE id=?',(id,));p=json.loads(d['party']);s=json.loads(d['supplier']);pdf=PDF()
    def heading(first=False):
        pdf.box(0,0,595,8,TEAL);pdf.text(36,45,s.get('name','Business')[:70],19,True)
        pdf.text(36,68,d['kind'].upper()+('  /  VOID' if d['void'] else ''),13,True,TEAL)
        pdf.text(36,86,d['number']+'   |   '+d['day']+'   |   Due: '+d['due'],10,False,GRAY)
        pdf.line(36,99,559)
        if not first:return 122
        pdf.text(36,119,'BUSINESS DETAILS',9,True,GRAY);pdf.text(315,119,'BILL TO / SUPPLIER',9,True,GRAY)
        left=[s.get('name','')]+wrapped(s.get('address'),43)+[x for x in [s.get('phone'),s.get('email'),'GSTIN: '+s['gstin'] if s.get('gstin') else '',s.get('state')] if x]
        right=[p['name']]+wrapped(p.get('address'),43)+[x for x in [p.get('phone'),p.get('email'),'GSTIN: '+p['gstin'] if p.get('gstin') else '',p.get('state')] if x]
        left=left[:9];right=right[:9]
        for x,rows in ((36,left),(315,right)):
            for i,a in enumerate(rows):pdf.text(x,137+i*13,a[:55],9,i==0)
        return 156+max(len(left),len(right))*13
    def table(y):
        pdf.box(36,y,523,25,'0.91 0.94 0.96')
        for x,t in ((42,'ITEM / HSN'),(270,'QTY'),(326,'RATE'),(396,'GST'),(453,'TOTAL (Rs)')):pdf.text(x,y+16,t,9,True)
        return y+41
    y=table(heading(True))
    for l in ledger.lines(id):
        name=wrapped(l['description'],37)[:7];h=15*max(len(name),1)+14
        if y+h>760:pdf.new();y=table(heading())
        for i,n in enumerate(name):pdf.text(42,y+i*14,n,10,i==0)
        if l['hsn'] or l['disc']:pdf.text(42,y+len(name)*14,'HSN '+str(l['hsn'] or '-')+('  ·  Disc '+money(l['disc'])+'%' if l['disc'] else ''),8,False,GRAY);h+=10
        pdf.text(270,y,qty(l['qty'])+' '+l['unit'][:7],9);pdf.text(326,y,money(l['rate']),9);pdf.text(396,y,money(l['tax'])+'%',9);pdf.text(453,y,money(l['total']),9)
        y+=h;pdf.line(36,y-6,559);y+=7
    if y+170>770:pdf.new();y=heading()
    y+=12
    for label,k in [('Gross subtotal','subtotal'),('Discount','discount'),('Taxable value','taxable'),('CGST','cgst'),('SGST','sgst'),('IGST','igst')]:
        if k in ('cgst','sgst','igst','discount') and not d[k]:continue
        pdf.text(315,y,label,10,False,GRAY);pdf.text(453,y,money(d[k]),10);y+=17
    pdf.box(307,y-12,252,27,'0.89 0.95 0.94');pdf.text(315,y+5,'TOTAL (INR)',11,True,TEAL);pdf.text(453,y+5,money(d['total']),11,True,TEAL);y+=33
    if d['kind']!='Estimate':
        paid=ledger.paid(id);pdf.text(315,y,'Recorded payments',10);pdf.text(453,y,money(paid),10);y+=18;pdf.text(315,y,'Outstanding',10,True);pdf.text(453,y,money(d['total']-paid),10,True);y+=20
    for heading_text,content in [('Notes',d.get('notes')),('Terms',s.get('terms')),('Payment instructions',s.get('bank'))]:
        if not content:continue
        if y+45>770:pdf.new();y=heading()
        pdf.text(36,y,heading_text,10,True);y+=17
        for line in wrapped(content,95):
            if y>775:pdf.new();y=heading()
            pdf.text(36,y,line,9);y+=13
        y+=12
    for i,ops in enumerate(pdf.pages):
        pdf.ops=ops;pdf.line(36,799,559);pdf.text(36,816,'Generated with QPIND Billing Community',8,False,GRAY);pdf.text(505,816,f'{i+1} / {len(pdf.pages)}',8,False,GRAY)
    pdf.save(path)
def receipt(ledger,pid,path):
    p=ledger.one('SELECT * FROM payments WHERE id=?',(pid,));d=ledger.one('SELECT * FROM docs WHERE id=?',(p['doc'],));s=json.loads(d['supplier']);party=json.loads(d['party']);pdf=PDF()
    pdf.box(0,0,595,8,TEAL);pdf.text(36,55,s.get('name','Business')[:65],20,True);pdf.text(36,91,'PAYMENT '+('REVERSED' if p['void'] else 'RECEIPT'),16,True,TEAL)
    for i,(a,b) in enumerate([('Reference','PAY-'+str(pid)),('Document',d['number']),('Date',p['day']),('Party',party['name']),('Direction','Received' if d['kind']=='Invoice' else 'Paid'),('Method',p['method']),('Transaction reference',p['reference'])]):
        y=132+i*28;pdf.text(36,y,a,10,False,GRAY);pdf.text(205,y,str(b or '-')[:75],11,True);pdf.line(36,y+9,559)
    pdf.box(36,348,523,54,'0.89 0.95 0.94');pdf.text(50,367,'AMOUNT (INR)',9,True,TEAL);pdf.text(50,390,money(p['amount']),20,True)
    pdf.text(36,440,'Record of a manually entered payment, not a gateway confirmation.',9,False,GRAY);pdf.save(path)
