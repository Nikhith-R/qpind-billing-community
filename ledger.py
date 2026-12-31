import sqlite3, datetime as dt, json, csv, re
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from pathlib import Path

def date(s):
    return dt.date.fromisoformat(str(s)).isoformat()
def q(x):
    try:
        v=Decimal(str(x))
        if not v.is_finite() or abs(v)>Decimal('100000000000'): raise ValueError()
        return v
    except (InvalidOperation,ValueError,TypeError):raise ValueError('Enter a valid numeric amount')
def cents(x):return int((q(x)*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def milli(x):return int((q(x)*1000).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def rounded(x):return int(x.quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def money(i):return f'{i/100:,.2f}'
def qty(i):return f'{i/1000:.3f}'.rstrip('0').rstrip('.')
def clean(s,limit=500):return str(s or '').strip()[:limit]
def cell(x):
    s=str(x if x is not None else '')
    return "'"+s if s.startswith(('=','+','-','@','\t','\r','\n')) else s
def write_csv(path,headers,rows):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(headers);w.writerows([[cell(x) for x in row] for row in rows])
def invoice_line(quantity,rate,disc,tax,mode):
    if mode not in ('none','intra','inter'):raise ValueError('Invalid tax mode')
    units,paise=milli(quantity),cents(rate)
    d,t=cents(disc),cents(tax)
    if units<=0 or paise<0 or not 0<=d<=10000 or not 0<=t<=10000:raise ValueError('Invalid quantity, rate, discount or tax')
    base=rounded(Decimal(units)*paise/1000);discount=rounded(Decimal(base)*d/10000)
    taxable=base-discount;taxamt=rounded(Decimal(taxable)*t/10000) if mode!='none' else 0
    return dict(qty=units,rate=paise,disc=d,tax=t if mode!='none' else 0,base=base,discount=discount,taxable=taxable,cgst=taxamt//2 if mode=='intra' else 0,sgst=taxamt-taxamt//2 if mode=='intra' else 0,igst=taxamt if mode=='inter' else 0,total=taxable+taxamt)
SCHEMA="""
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY,kind TEXT NOT NULL,name TEXT NOT NULL,phone TEXT,email TEXT,gstin TEXT,state TEXT,address TEXT,archived INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,sku TEXT NOT NULL UNIQUE,name TEXT NOT NULL,category TEXT,hsn TEXT,unit TEXT,price INTEGER NOT NULL,cost INTEGER NOT NULL,tax INTEGER NOT NULL,tracked INTEGER NOT NULL,stock INTEGER NOT NULL,low INTEGER NOT NULL,archived INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY,number TEXT NOT NULL UNIQUE,kind TEXT NOT NULL,day TEXT NOT NULL,due TEXT NOT NULL,contact INTEGER NOT NULL REFERENCES contacts(id),party TEXT NOT NULL,supplier TEXT NOT NULL,mode TEXT NOT NULL,notes TEXT,subtotal INTEGER NOT NULL,discount INTEGER NOT NULL,taxable INTEGER NOT NULL,cgst INTEGER NOT NULL,sgst INTEGER NOT NULL,igst INTEGER NOT NULL,total INTEGER NOT NULL,void INTEGER DEFAULT 0,source INTEGER UNIQUE REFERENCES docs(id),created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS lines(id INTEGER PRIMARY KEY,doc INTEGER NOT NULL REFERENCES docs(id),product INTEGER REFERENCES products(id),description TEXT,hsn TEXT,unit TEXT,qty INTEGER,rate INTEGER,disc INTEGER,tax INTEGER,base INTEGER,discount INTEGER,taxable INTEGER,cgst INTEGER,sgst INTEGER,igst INTEGER,total INTEGER,tracked INTEGER);
CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,doc INTEGER NOT NULL REFERENCES docs(id),day TEXT,amount INTEGER,method TEXT,reference TEXT,void INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS expense(id INTEGER PRIMARY KEY,day TEXT,category TEXT,description TEXT,amount INTEGER,method TEXT,reference TEXT,void INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY,product INTEGER REFERENCES products(id),day TEXT,delta INTEGER,reason TEXT,doc INTEGER REFERENCES docs(id));
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at TEXT DEFAULT CURRENT_TIMESTAMP,action TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS sequence(prefix TEXT PRIMARY KEY,next INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS doc_day ON docs(day,kind);
CREATE INDEX IF NOT EXISTS pay_doc ON payments(doc);
"""
class Ledger:
    def __init__(self,path,gate=lambda:None):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.gate=gate
        self.db=sqlite3.connect(self.path);self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON');self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA busy_timeout=5000')
        self.db.executescript(SCHEMA)
    def rows(self,sql,args=()):return [dict(r) for r in self.db.execute(sql,args)]
    def one(self,sql,args=()):
        a=self.db.execute(sql,args).fetchone();return dict(a) if a else None
    def audit(self,action,detail):self.db.execute('INSERT INTO audit(action,detail) VALUES(?,?)',(action,clean(detail,1000)))
    def settings(self):return dict((x['k'],x['v']) for x in self.rows('SELECT * FROM settings'))
    def set_settings(self,d):
        self.gate()
        with self.db:
            for k in ('name','address','phone','email','gstin','state','bank','terms','prefix'):
                if k in d:self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,clean(d[k],1000)))
            self.audit('Settings','Business profile saved')
    def contact(self,d,id=None):
        self.gate();name=clean(d['name'],160);kind=d['kind']
        if not name or kind not in ('Customer','Vendor','Both'):raise ValueError('Name and contact type required')
        vals=[kind,name]+[clean(d.get(k)) for k in ('phone','email','gstin','state','address')]
        with self.db:
            if id:self.db.execute('UPDATE contacts SET kind=?,name=?,phone=?,email=?,gstin=?,state=?,address=? WHERE id=?',(*vals,id))
            else:id=self.db.execute('INSERT INTO contacts(kind,name,phone,email,gstin,state,address) VALUES(?,?,?,?,?,?,?)',vals).lastrowid
            self.audit('Contact saved',name)
        return id
    def product(self,d,id=None):
        self.gate();name=clean(d['name'],160);sku=clean(d['sku'],60);price,cost,tax,low=cents(d['price']),cents(d['cost']),cents(d['tax']),milli(d['low']);tracked=int(d['tracked'])
        if not name or not sku or min(price,cost,tax,low)<0 or tax>10000 or tracked not in (0,1):raise ValueError('Check product details')
        vals=[sku,name,clean(d.get('category')),clean(d.get('hsn')),clean(d.get('unit')) or 'pcs',price,cost,tax,tracked,low]
        with self.db:
            if id:
                old=self.one('SELECT * FROM products WHERE id=?',(id,))
                if old['tracked']!=tracked and (old['stock'] or self.one('SELECT id FROM lines WHERE product=? LIMIT 1',(id,))):raise ValueError('Cannot change stock tracking for a used product')
                self.db.execute('UPDATE products SET sku=?,name=?,category=?,hsn=?,unit=?,price=?,cost=?,tax=?,tracked=?,low=? WHERE id=?',(*vals,id))
            else:
                opening=milli(d.get('opening',0)) if tracked else 0
                if opening<0:raise ValueError('Opening quantity cannot be negative')
                id=self.db.execute('INSERT INTO products(sku,name,category,hsn,unit,price,cost,tax,tracked,low,stock) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(*vals,opening)).lastrowid
                if opening:self.db.execute('INSERT INTO movements(product,day,delta,reason) VALUES(?,?,?,?)',(id,dt.date.today().isoformat(),opening,'Opening stock'))
            self.audit('Product saved',sku+' '+name)
        return id
    def adjust(self,id,delta,reason):
        self.gate();amount=milli(delta);reason=clean(reason)
        if not amount or not reason:raise ValueError('Enter a nonzero adjustment and reason')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self.shift(id,amount,dt.date.today().isoformat(),reason,None);self.audit('Stock adjustment',str(id)+' '+reason)
    def shift(self,id,delta,day,reason,doc):
        p=self.one('SELECT * FROM products WHERE id=?',(id,))
        if not p or not p['tracked'] or p['stock']+delta<0:raise ValueError('Insufficient or unavailable stock: '+(p['name'] if p else str(id)))
        self.db.execute('UPDATE products SET stock=stock+? WHERE id=?',(delta,id))
        self.db.execute('INSERT INTO movements(product,day,delta,reason,doc) VALUES(?,?,?,?,?)',(id,day,delta,reason,doc))
    def archive(self,table,id):
        self.gate()
        if table not in ('contacts','products'):raise ValueError('Invalid record')
        with self.db:
            self.db.execute('UPDATE '+table+' SET archived=1-archived WHERE id=?',(id,));self.audit('Archive toggle',f'{table} {id}')
    def post(self,kind,contact,day,due,mode,items,notes='',source=None):
        self.gate();day=date(day);due=date(due)
        if kind not in ('Invoice','Estimate','Purchase') or due<day or not 1<=len(items)<=250:raise ValueError('Check document dates and items')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            party=self.one('SELECT * FROM contacts WHERE id=? AND archived=0',(contact,))
            if not party or (kind=='Purchase' and party['kind'] not in ('Vendor','Both')) or (kind!='Purchase' and party['kind'] not in ('Customer','Both')):raise ValueError('Select an active matching contact')
            if source:
                orig=self.one("SELECT id,contact FROM docs WHERE id=? AND kind='Estimate' AND void=0",(source,))
                if kind!='Invoice' or not orig or orig['contact']!=contact:raise ValueError('Invalid estimate')
            profile=self.settings()
            prefix={'Invoice':re.sub('[^A-Z0-9-]','',profile.get('prefix','INV').upper())[:12] or 'INV','Estimate':'EST','Purchase':'PUR'}[kind]
            if kind=='Invoice' and prefix in ('EST','PUR'):raise ValueError('Invoice prefix must differ from EST and PUR')
            y=int(day[:4]);fy=y if int(day[5:7])>=4 else y-1;key=f'{prefix}-{fy%100:02d}{(fy+1)%100:02d}'
            seq=self.one('SELECT next FROM sequence WHERE prefix=?',(key,));num=seq['next'] if seq else 1
            self.db.execute('INSERT OR REPLACE INTO sequence VALUES(?,?)',(key,num+1));number=f'{key}-{num:05d}'
            rows=[]
            for it in items:
                pid=it.get('product');p=self.one('SELECT * FROM products WHERE id=? AND archived=0',(pid,)) if pid else None
                if pid and not p:raise ValueError('Product was archived or removed')
                desc=clean(it.get('description'),250)
                if not desc:raise ValueError('Item description is required')
                a=invoice_line(it['quantity'],it['rate'],it['discount'],it['tax'],mode)
                a.update(product=pid,description=desc,hsn=clean(it.get('hsn')),unit=clean(it.get('unit')) or 'pcs',tracked=int(p['tracked']) if p else 0);rows.append(a)
            keys=('base','discount','taxable','cgst','sgst','igst','total')
            totals=[sum(x[k] for x in rows) for k in keys]
            if totals[-1]>10**14:raise ValueError('Document total exceeds limit')
            id=self.db.execute('INSERT INTO docs(number,kind,day,due,contact,party,supplier,mode,notes,subtotal,discount,taxable,cgst,sgst,igst,total,source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(number,kind,day,due,contact,json.dumps(party),json.dumps(profile),mode,clean(notes,2000),*totals,source)).lastrowid
            cols=('product','description','hsn','unit','qty','rate','disc','tax','base','discount','taxable','cgst','sgst','igst','total','tracked')
            for row in rows:
                self.db.execute('INSERT INTO lines(doc,'+','.join(cols)+') VALUES('+','.join('?' for _ in range(len(cols)+1))+')',(id,*[row[k] for k in cols]))
                if row['tracked'] and kind!='Estimate':self.shift(row['product'],row['qty']*(1 if kind=='Purchase' else -1),day,kind,id)
            self.audit('Posted '+kind,number)
        return id
    def payments(self,id):return self.rows('SELECT * FROM payments WHERE doc=? ORDER BY day,id',(id,))
    def paid(self,id):return self.one('SELECT COALESCE(SUM(amount),0) paid FROM payments WHERE doc=? AND void=0',(id,))['paid']
    def pay(self,id,day,amount,method,reference):
        self.gate();day=date(day);amt=cents(amount)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            d=self.one('SELECT * FROM docs WHERE id=?',(id,))
            if not d or d['void'] or d['kind']=='Estimate' or amt<=0 or amt>d['total']-self.paid(id) or day<d['day']:raise ValueError('Invalid payment: check date and outstanding balance')
            pid=self.db.execute('INSERT INTO payments(doc,day,amount,method,reference) VALUES(?,?,?,?,?)',(id,day,amt,clean(method),clean(reference))).lastrowid
            self.audit('Payment recorded',d['number']+' Rs '+money(amt))
        return pid
    def reverse_payment(self,id):
        self.gate()
        with self.db:
            p=self.one('SELECT * FROM payments WHERE id=? AND void=0',(id,))
            if not p:raise ValueError('Payment not found')
            self.db.execute('UPDATE payments SET void=1 WHERE id=?',(id,));self.audit('Payment reversed',str(id))
    def void(self,id):
        self.gate()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            d=self.one('SELECT * FROM docs WHERE id=? AND void=0',(id,))
            if not d or self.paid(id) or self.one('SELECT id FROM docs WHERE source=? AND void=0',(id,)):raise ValueError('Reverse payments or associated invoice before voiding')
            for l in self.lines(id):
                if l['tracked'] and d['kind']!='Estimate':self.shift(l['product'],l['qty']*(-1 if d['kind']=='Purchase' else 1),dt.date.today().isoformat(),'Void '+d['number'],id)
            self.db.execute('UPDATE docs SET void=1 WHERE id=?',(id,));self.audit('Voided',d['number'])
    def lines(self,id):return self.rows('SELECT * FROM lines WHERE doc=? ORDER BY id',(id,))
    def docs(self,kind=None,start=None,end=None):
        sql='SELECT d.*,c.name,COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.doc=d.id AND p.void=0),0) paid FROM docs d JOIN contacts c ON c.id=d.contact WHERE 1=1';args=[]
        if kind:sql+=' AND d.kind=?';args.append(kind)
        if start:sql+=' AND day>=?';args.append(date(start))
        if end:sql+=' AND day<=?';args.append(date(end))
        return self.rows(sql+' ORDER BY day DESC,id DESC',args)
    def expense(self,d):
        self.gate();a=cents(d['amount'])
        if a<=0 or not clean(d['description']) or not clean(d['category']):raise ValueError('Expense amount, category and description required')
        with self.db:
            id=self.db.execute('INSERT INTO expense(day,category,description,amount,method,reference) VALUES(?,?,?,?,?,?)',(date(d['day']),clean(d['category']),clean(d['description']),a,clean(d['method']),clean(d['reference']))).lastrowid
            self.audit('Expense recorded',str(id))
        return id
    def void_expense(self,id):
        self.gate()
        with self.db:self.db.execute('UPDATE expense SET void=1 WHERE id=?',(id,));self.audit('Expense voided',str(id))
    def metrics(self,start,end):
        start,end=date(start),date(end)
        if start>end:raise ValueError('Invalid date range')
        docs=[x for x in self.docs(start=start,end=end) if not x['void']]
        sales=[x for x in docs if x['kind']=='Invoice'];pur=[x for x in docs if x['kind']=='Purchase']
        pay=self.one("SELECT COALESCE(SUM(CASE WHEN d.kind='Invoice' THEN p.amount ELSE 0 END),0) received,COALESCE(SUM(CASE WHEN d.kind='Purchase' THEN p.amount ELSE 0 END),0) paid FROM payments p JOIN docs d ON p.doc=d.id WHERE p.void=0 AND d.void=0 AND p.day BETWEEN ? AND ?",(start,end))
        ex=self.one('SELECT COALESCE(SUM(amount),0) total FROM expense WHERE void=0 AND day BETWEEN ? AND ?',(start,end))['total']
        return dict(sales=sum(x['total'] for x in sales),purchases=sum(x['total'] for x in pur),received=pay['received'],paid=pay['paid'],expenses=ex,cash=pay['received']-pay['paid']-ex,cgst=sum(x['cgst'] for x in sales),sgst=sum(x['sgst'] for x in sales),igst=sum(x['igst'] for x in sales),input_tax=sum(x['cgst']+x['sgst']+x['igst'] for x in pur),receivable=sum(x['total']-x['paid'] for x in self.docs('Invoice') if not x['void']),payable=sum(x['total']-x['paid'] for x in self.docs('Purchase') if not x['void']))
    def backup(self,path):
        if Path(path).resolve()==self.path.resolve():raise ValueError('Choose a different backup file')
        with sqlite3.connect(path) as target:self.db.backup(target)
