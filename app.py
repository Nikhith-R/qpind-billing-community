import os, sys, json, datetime as dt, tkinter as tk, tkinter.ttk as ttk, traceback
from tkinter import messagebox as mb, filedialog as fd
from pathlib import Path
from community_paths import data_root
from ledger import Ledger,money,qty,invoice_line,write_csv
import pdfdoc

BG='#f2f5f8'; WHITE='#ffffff'; NAV='#14273b'; NAV2='#203952'; INK='#172d41'; MUTED='#63768a'; TEAL='#087f73'; PALE='#e4f3ef'; BORDER='#dce4eb'; ORANGE='#b96b25'; FONT='Segoe UI'
TODAY=lambda:dt.date.today().isoformat()
def text(parent,s,size=11,color=INK,bg=WHITE,bold=False,**kw):
    return tk.Label(parent,text=s,font=(FONT,size,'bold' if bold else 'normal'),fg=color,bg=bg,anchor='w',**kw)
def btn(parent,s,cmd,primary=False):
    return tk.Button(parent,text=s,command=cmd,font=(FONT,10,'bold'),bg=TEAL if primary else WHITE,fg=WHITE if primary else INK,activebackground='#096c63' if primary else PALE,activeforeground=WHITE if primary else INK,relief='flat',bd=0,padx=15,pady=9,cursor='hand2',highlightthickness=1,highlightbackground=TEAL if primary else BORDER)
def panel(parent):return tk.Frame(parent,bg=WHITE,highlightthickness=1,highlightbackground=BORDER)
def status(d):
    if d['void']:return 'Voided'
    if d['kind']=='Estimate':return 'Estimate'
    if d['paid']>=d['total']:return 'Paid'
    if d['due']<TODAY():return 'Overdue'
    return 'Partial' if d['paid'] else 'Unpaid'
def rs(a):return '₹ '+money(a)
def clip(root,s):root.clipboard_clear();root.clipboard_append(s);root.update()
class Dialog(tk.Toplevel):
    def __init__(self,app,title,fields,value=None,action='Save',size='560x640'):
        super().__init__(app.root);self.app=app;self.result=None;self.title(title);self.geometry(size);self.minsize(440,350);self.configure(bg=BG);self.transient(app.root);self.grab_set()
        top=tk.Frame(self,bg=WHITE,padx=24,pady=16);top.pack(fill='x');text(top,title,18,bold=True).pack(fill='x')
        footer=tk.Frame(self,bg=WHITE,padx=20,pady=12);footer.pack(side='bottom',fill='x')
        wrap=tk.Frame(self,bg=BG);wrap.pack(fill='both',expand=True,padx=20,pady=10);canvas=tk.Canvas(wrap,bg=BG,highlightthickness=0);scroll=ttk.Scrollbar(wrap,orient='vertical',command=canvas.yview);canvas.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        body=tk.Frame(canvas,bg=BG);wid=canvas.create_window((0,0),window=body,anchor='nw');body.bind('<Configure>',lambda _:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width));self.entries={}
        for f in fields:
            key,label,default,*opts=f;initial=(value or {}).get(key,default)
            text(body,label,10,bg=BG,bold=True).pack(fill='x',pady=(9,4));v=tk.StringVar(value=str(initial if initial is not None else ''));self.entries[key]=v
            if opts:
                widget=ttk.Combobox(body,textvariable=v,values=opts[0],state='readonly')
            else:widget=ttk.Entry(body,textvariable=v)
            widget.pack(fill='x',ipady=5,padx=(0,6))
        btn(footer,'Cancel',self.destroy).pack(side='right',padx=(8,0));btn(footer,action,self.save,True).pack(side='right')
        self.protocol('WM_DELETE_WINDOW',self.destroy)
    def save(self):self.result={k:v.get() for k,v in self.entries.items()};self.destroy()
class BillingApp:
    def __init__(self,root):
        self.root=root;root.title('QPIND Billing Community');
        try:root.iconbitmap(str(Path(__file__).with_name('QPIND-Billing.ico')))
        except tk.TclError:pass
        root.geometry('1280x820');root.minsize(960,660);root.configure(bg=BG)
        self.rootdir=data_root();self.ledger=Ledger(self.rootdir/'billing.sqlite3');self.nav={};self.page='Dashboard';self.sel=None
        self.style=ttk.Style();self.style.theme_use('clam');self.style.configure('.',font=(FONT,10),background=WHITE,foreground=INK);self.style.configure('Treeview',background=WHITE,fieldbackground=WHITE,foreground=INK,rowheight=34,borderwidth=0,font=(FONT,10));self.style.configure('Treeview.Heading',background='#edf2f7',foreground=MUTED,font=(FONT,9,'bold'),relief='flat',padding=10);self.style.map('Treeview',background=[('selected','#d5eae5')],foreground=[('selected',INK)]);self.style.configure('TEntry',padding=5);self.style.configure('TCombobox',padding=5)
        self.side=tk.Frame(root,bg=NAV,width=224);self.side.pack(side='left',fill='y');self.side.pack_propagate(False)
        brand=tk.Frame(self.side,bg=NAV,padx=16,pady=25);brand.pack(fill='x');logo=tk.Label(brand,text='Q',bg='#0f9f90',fg=WHITE,font=(FONT,19,'bold'),width=2,height=1);logo.pack(side='left',padx=(0,9));b=tk.Frame(brand,bg=NAV);b.pack(side='left');text(b,'QPIND',14,WHITE,NAV,True).pack(anchor='w');text(b,'Billing Community',10,'#abc3d5',NAV).pack(anchor='w')
        for group,items in [('WORKSPACE',[('Dashboard','▦'),('Invoices','▤'),('Estimates','◇'),('Purchases','▣')]),('MANAGEMENT',[('Customers & vendors','◎'),('Inventory','▦'),('Expenses','↗'),('Payments','↔')]),('CONTROL',[('Reports','▥'),('Activity log','≡'),('Settings','⚙')])]:
            text(self.side,group,9,'#91abc1',NAV,True).pack(fill='x',padx=18,pady=(13,6))
            for name,icon in items:
                b=tk.Button(self.side,text=icon+'   '+name,command=lambda n=name:self.go(n),anchor='w',bg=NAV,fg='#e3edf6',activebackground=NAV2,activeforeground=WHITE,font=(FONT,10),relief='flat',bd=0,padx=16,pady=9,cursor='hand2');b.pack(fill='x',padx=7);self.nav[name]=b
        self.sidefoot=tk.Frame(self.side,bg=NAV,padx=15,pady=12);self.sidefoot.pack(side='bottom',fill='x');text(self.sidefoot,'LOCAL WORKSPACE',8,'#90afc1',NAV,True).pack(anchor='w');text(self.sidefoot,'Private on this device',9,'#c3d4e3',NAV).pack(anchor='w');text(self.sidefoot,'Version 1.0.0',8,'#90afc1',NAV).pack(anchor='w')
        right=tk.Frame(root,bg=BG);right.pack(side='left',fill='both',expand=True);self.head=tk.Frame(right,bg=WHITE,padx=24,pady=16,highlightthickness=1,highlightbackground=BORDER);self.head.pack(fill='x');self.crumb=text(self.head,'Workspace / Dashboard',10,MUTED);self.crumb.pack(side='left');self.liclabel=text(self.head,'',10,TEAL,bold=True);self.liclabel.pack(side='right')
        self.body=tk.Frame(right,bg=BG,padx=24,pady=18);self.body.pack(fill='both',expand=True)
        self.go('Dashboard')
        if not self.ledger.settings().get('name'):root.after(250,self.setup)
        root.protocol('WM_DELETE_WINDOW',self.close);root.report_callback_exception=self.callback_error
    def close(self):self.ledger.db.close();self.root.destroy()
    def callback_error(self,*a):mb.showerror('Billing Community',str(a[1]),parent=self.root)
    def safe(self,fn):
        try:return fn()
        except Exception as e:mb.showerror('Billing Community',str(e),parent=self.root);return None
    def edit(self,fn):
        try:return fn()
        except Exception as e:mb.showerror('Billing Community',str(e),parent=self.root)
    def go(self,page):
        self.page=page
        for n,b in self.nav.items():b.configure(bg=NAV2 if n==page else NAV,fg=WHITE if n==page else '#dce8f2')
        for w in self.body.winfo_children():w.destroy()
        self.liclabel.configure(text='Community • Open source',fg=TEAL)
        self.crumb.configure(text=(self.ledger.settings().get('name') or 'Workspace')+'  /  '+page)
        methods={'Dashboard':self.dashboard,'Invoices':lambda:self.documents('Invoice'),'Estimates':lambda:self.documents('Estimate'),'Purchases':lambda:self.documents('Purchase'),'Customers & vendors':self.contacts,'Inventory':self.inventory,'Expenses':self.expenses,'Payments':self.payments,'Reports':self.reports,'Activity log':self.activity,'Settings':self.settings}
        self.safe(methods[page])
    def title(self,name,subtitle,actions=()):
        band=tk.Frame(self.body,bg=BG);band.pack(fill='x',pady=(0,18));left=tk.Frame(band,bg=BG);left.pack(side='left',fill='x',expand=True);text(left,name,25,INK,BG,True).pack(fill='x');text(left,subtitle,10,MUTED,BG).pack(fill='x',pady=(5,0))
        for i,(label,fn) in enumerate(actions):btn(band,label,fn,i==0).pack(side='right',padx=(8,0))
    def form(self,title,fields,value=None,action='Save',size='560x640'):
        d=Dialog(self,title,fields,value,action,size);self.root.wait_window(d);return d.result
    def selected(self,tree):
        sel=tree.selection()
        if not sel:raise ValueError('Select a record first')
        return int(sel[0])
    def grid(self,parent,headers,records,search=True,select=None):
        card=panel(parent);card.pack(fill='both',expand=True);toolbar=tk.Frame(card,bg=WHITE,padx=14,pady=10);toolbar.pack(fill='x')
        q=tk.StringVar();count=text(toolbar,'',10,MUTED);count.pack(side='right')
        if search:text(toolbar,'Search',10,MUTED).pack(side='left',padx=(0,8));ttk.Entry(toolbar,textvariable=q,width=30).pack(side='left')
        cols=[str(i) for i in range(len(headers))];frame=tk.Frame(card,bg=WHITE);frame.pack(fill='both',expand=True,padx=10,pady=(0,10));tree=ttk.Treeview(frame,columns=cols,show='headings',selectmode='browse');ys=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);xs=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);tree.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);ys.pack(side='right',fill='y');xs.pack(side='bottom',fill='x');tree.pack(side='left',fill='both',expand=True)
        for i,(h,w) in enumerate(headers):tree.heading(str(i),text=h);tree.column(str(i),width=w,minwidth=65,anchor='w',stretch=True)
        tree.tag_configure('odd',background='#f7f9fc')
        def load(*_):
            tree.delete(*tree.get_children());t=q.get().casefold();n=0
            for key,row in records:
                if t and t not in ' '.join(map(str,row)).casefold():continue
                tree.insert('','end',iid=str(key),values=row,tags=('odd',) if n%2 else ());n+=1
            count.configure(text=f'{n} records')
        q.trace_add('write',load);load()
        if select:tree.bind('<Double-1>',lambda _:self.safe(lambda:select(self.selected(tree))))
        return tree
    def cards(self,mapping,parent=None):
        row=tk.Frame(parent or self.body,bg=BG);row.pack(fill='x',pady=(0,14))
        for i,(label,val,sub) in enumerate(mapping):
            row.columnconfigure(i,weight=1,uniform='cards');c=panel(row);c.grid(row=0,column=i,sticky='nsew',padx=(0,10 if i<len(mapping)-1 else 0))
            text(c,label,10,MUTED,bold=True).pack(fill='x',padx=15,pady=(13,6));text(c,val,19,INK,bold=True).pack(fill='x',padx=15);text(c,sub,9,TEAL).pack(fill='x',padx=15,pady=(7,14))
    def dashboard(self):
        today=dt.date.today();start=today.replace(day=1).isoformat();m=self.ledger.metrics(start,TODAY())
        self.title('Business overview',today.strftime('%B %Y')+'  •  Live records on this device', [('New invoice',lambda:self.edit(lambda:self.new_doc('Invoice'))),('New customer',lambda:self.edit(lambda:self.contact_form()))])
        self.cards([('Sales this month',rs(m['sales']),'Posted invoices'),('Payments received',rs(m['received']),'Recorded receipts'),('Receivables',rs(m['receivable']),'Total outstanding'),('Cash movement',rs(m['cash']),'Receipts − purchases − expenses')])
        self.cards([('Purchase bills',rs(m['purchases']),'This month'),('Expenses',rs(m['expenses']),'This month'),('Payables',rs(m['payable']),'Total outstanding'),('Low stock',str(len(self.ledger.rows('SELECT id FROM products WHERE tracked=1 AND archived=0 AND stock<=low'))),'At or below reorder level')])
        wrap=tk.Frame(self.body,bg=BG);wrap.pack(fill='x',pady=(0,14));left=panel(wrap);left.pack(side='left',fill='both',expand=True,padx=(0,10));right=panel(wrap);right.pack(side='right',fill='y');text(left,'Collections • last 6 months',12,bold=True).pack(anchor='w',padx=16,pady=(12,0))
        months=[];cur=today.replace(day=1)
        for i in range(6):
            prev=(cur-dt.timedelta(days=1)).replace(day=1);end=(cur.replace(day=28)+dt.timedelta(days=4)).replace(day=1)-dt.timedelta(days=1)
            val=self.ledger.metrics(cur.isoformat(),end.isoformat())['received'];months.append((cur.strftime('%b'),val));cur=prev
        months.reverse();can=tk.Canvas(left,height=132,bg=WHITE,highlightthickness=0);can.pack(fill='x',padx=12,pady=5)
        def redraw(_=None):
            can.delete('all');w=max(can.winfo_width(),300);mx=max([v for _,v in months]+[1]);step=w/6
            for j,(name,v) in enumerate(months):
                h=70*v/mx;x=(j+.5)*step;can.create_rectangle(x-17,102-h,x+17,102,fill=TEAL if j==5 else '#a7d4cd',outline='');can.create_text(x,116,text=name,fill=MUTED,font=(FONT,9));can.create_text(x,max(12,94-h),text=('₹'+str(round(v/100))) if v else '0',fill=INK,font=(FONT,8))
        can.bind('<Configure>',redraw);text(right,'Quick actions',12,bold=True).pack(anchor='w',padx=15,pady=12)
        for name,func in [('Record expense',lambda:self.expense_form()),('Add product',lambda:self.product_form()),('Create estimate',lambda:self.new_doc('Estimate'))]:
            btn(right,name,lambda f=func:self.edit(f)).pack(fill='x',padx=14,pady=(0,8))
        text(self.body,'Recent invoices',13,bg=BG,bold=True).pack(anchor='w',pady=(0,7))
        rec=[(x['id'],(x['number'],x['name'],x['day'],rs(x['total']),status(x))) for x in self.ledger.docs('Invoice')[:12]]
        self.grid(self.body,[('Invoice',160),('Customer',180),('Date',110),('Total',140),('Status',100)],rec,False,self.doc_detail)
    def setup(self):
        d=self.form('Set up your business',[('name','Company name',''),('address','Business address',''),('gstin','GSTIN (optional)',''),('state','State / place of supply','')],action='Start workspace',size='540x440')
        if d:
            def run():
                if not d['name'].strip():raise ValueError('Company name is required')
                self.ledger.set_settings(d);self.go('Dashboard')
            self.safe(run)
    def contacts(self):
        self.title('Customers & vendors','Manage parties, GST details and contact information.',[('Add contact',lambda:self.edit(self.contact_form)),('Export CSV',lambda:self.export('contacts')),('Import CSV',lambda:self.edit(lambda:self.import_csv('contacts')))])
        rows=self.ledger.rows('SELECT * FROM contacts ORDER BY archived,name');self.tree=self.grid(self.body,[('Name',200),('Type',100),('Phone',130),('Email',200),('GSTIN',150),('Status',100)],[(x['id'],(x['name'],x['kind'],x['phone'],x['email'],x['gstin'],'Archived' if x['archived'] else 'Active')) for x in rows],select=lambda i:self.edit(lambda:self.contact_form(i)))
        footer=tk.Frame(self.body,bg=BG);footer.pack(fill='x',pady=10);btn(footer,'Edit selected',lambda:self.edit(lambda:self.contact_form(self.selected(self.tree)))).pack(side='left');btn(footer,'Archive / restore',lambda:self.edit(lambda:(self.ledger.archive('contacts',self.selected(self.tree)),self.go(self.page)))).pack(side='left',padx=8);btn(footer,'Party statement',lambda:self.safe(self.party_statement)).pack(side='left')
    def party_statement(self):
        id=self.selected(self.tree);p=self.ledger.one('SELECT * FROM contacts WHERE id=?',(id,));docs=[d for d in self.ledger.docs() if d['contact']==id and d['kind']!='Estimate' and not d['void']]
        receivable=sum(d['total']-d['paid'] for d in docs if d['kind']=='Invoice');payable=sum(d['total']-d['paid'] for d in docs if d['kind']=='Purchase')
        w=tk.Toplevel(self.root);w.title('Party statement • '+p['name']);w.geometry('900x600');w.configure(bg=BG);self.cards([('Receivable',rs(receivable),'All open invoices'),('Payable',rs(payable),'All open purchases')],w)
        rows=[(d['id'],(d['number'],d['kind'],d['day'],money(d['total']),money(d['paid']),money(d['total']-d['paid']))) for d in docs]
        self.grid(w,[('Document',150),('Type',100),('Date',110),('Total ₹',120),('Paid ₹',120),('Balance ₹',120)],rows,select=self.doc_detail)
        def export():
            path=fd.asksaveasfilename(initialfile='party-statement.csv',defaultextension='.csv',filetypes=[('CSV','*.csv')],parent=w)
            if path:write_csv(path,['Document','Type','Date','Total INR','Paid INR','Balance INR'],[r for _,r in rows])
        btn(w,'Export statement',export,True).pack(side='bottom',anchor='w',padx=12,pady=10)
    def contact_form(self,id=None):
        old=self.ledger.one('SELECT * FROM contacts WHERE id=?',(id,)) if id else None
        fields=[('kind','Contact type','Customer',['Customer','Vendor','Both']),('name','Business / person name',''),('phone','Phone',''),('email','Email',''),('gstin','GSTIN (optional)',''),('state','State',''),('address','Billing address','')]
        d=self.form('Edit contact' if id else 'New contact',fields,old)
        if d:self.ledger.contact(d,id);self.go(self.page)
    def inventory(self):
        self.title('Inventory','Track products, services, stock quantities and reorder levels.',[('Add item',lambda:self.edit(self.product_form)),('Export CSV',lambda:self.export('products')),('Import CSV',lambda:self.edit(lambda:self.import_csv('products')))])
        rows=self.ledger.rows('SELECT * FROM products ORDER BY archived,name');self.tree=self.grid(self.body,[('SKU',95),('Product / service',190),('Category',120),('Sale price',100),('Tax %',75),('Stock',95),('Status',100)],[(x['id'],(x['sku'],x['name'],x['category'],rs(x['price']),money(x['tax']),qty(x['stock'])+' '+x['unit'] if x['tracked'] else 'Service','Archived' if x['archived'] else 'Low stock' if x['tracked'] and x['stock']<=x['low'] else 'Active')) for x in rows],select=lambda i:self.edit(lambda:self.product_form(i)))
        foot=tk.Frame(self.body,bg=BG);foot.pack(fill='x',pady=10)
        for name,fun in [('Edit item',lambda:self.product_form(self.selected(self.tree))),('Adjust stock',self.adjust),('Stock movements',self.movements),('Archive / restore',lambda:(self.ledger.archive('products',self.selected(self.tree)),self.go(self.page)))]:btn(foot,name,lambda fn=fun:self.safe(fn) if fn==self.movements else self.edit(fn)).pack(side='left',padx=(0,8))
    def product_form(self,id=None):
        old=self.ledger.one('SELECT * FROM products WHERE id=?',(id,)) if id else None
        if old:
            old=dict(old,**{k:money(old[k]).replace(',','') for k in ('price','cost','tax')},low=qty(old['low']),tracked='Yes' if old['tracked'] else 'No')
        fields=[('sku','SKU / barcode',''),('name','Product or service name',''),('category','Category',''),('hsn','HSN / SAC',''),('unit','Unit','pcs'),('price','Sale rate (₹, before tax)','0'),('cost','Purchase rate (₹)','0'),('tax','GST rate (%)','0'),('tracked','Track inventory','Yes',['Yes','No']),('low','Low stock threshold','0')]
        if not id:fields.append(('opening','Opening stock quantity','0'))
        d=self.form('Edit product' if id else 'New product / service',fields,old,size='550x700')
        if d:d['tracked']=int(d['tracked']=='Yes');self.ledger.product(d,id);self.go(self.page)
    def adjust(self):
        id=self.selected(self.tree);d=self.form('Stock adjustment',[('delta','Quantity change (negative for decrease)',''),('reason','Reason','')],size='500x290')
        if d:self.ledger.adjust(id,d['delta'],d['reason']);self.go(self.page)
    def movements(self):
        id=self.selected(self.tree);p=self.ledger.one('SELECT * FROM products WHERE id=?',(id,));w=tk.Toplevel(self.root);w.title('Stock movements • '+p['name']);w.geometry('760x440');w.configure(bg=BG)
        self.grid(w,[('Date',110),('Change',90),('Reason',220),('Document ID',100)],[(x['id'],(x['day'],qty(x['delta']),x['reason'],x['doc'] or '—')) for x in self.ledger.rows('SELECT * FROM movements WHERE product=? ORDER BY id DESC',(id,))])
    def documents(self,kind):
        name={'Invoice':'Invoices','Estimate':'Estimates','Purchase':'Purchase bills'}[kind]
        self.title(name,'Create, view, print and export '+name.lower()+'.',[('New '+kind.lower(),lambda:self.edit(lambda:self.new_doc(kind))),('Export CSV',lambda:self.export_docs(kind))])
        rows=self.ledger.docs(kind);self.tree=self.grid(self.body,[('Number',150),('Party',170),('Date',95),('Due',95),('Total',115),('Balance',115),('Status',90)],[(x['id'],(x['number'],x['name'],x['day'],x['due'],rs(x['total']),rs(x['total']-x['paid']) if kind!='Estimate' else '—',status(x))) for x in rows],select=self.doc_detail)
        foot=tk.Frame(self.body,bg=BG);foot.pack(fill='x',pady=10);btn(foot,'View / payment / PDF',lambda:self.safe(lambda:self.doc_detail(self.selected(self.tree)))).pack(side='left')
    def new_doc(self,kind,source=None):
        if not self.ledger.settings().get('name'):self.setup()
        if not self.ledger.settings().get('name'):return
        contacts=self.ledger.rows('SELECT * FROM contacts WHERE archived=0 AND kind IN (?,?) ORDER BY name',('Vendor' if kind=='Purchase' else 'Customer','Both'))
        if not contacts:mb.showinfo('Contact required','Add a '+('vendor' if kind=='Purchase' else 'customer')+' first.',parent=self.root);self.contact_form();return
        DocEditor(self,kind,contacts,source)
    def doc_detail(self,id):
        d=self.ledger.one('SELECT * FROM docs WHERE id=?',(id,));d['paid']=self.ledger.paid(id);p=json.loads(d['party'])
        w=tk.Toplevel(self.root);w.title(d['number']);w.geometry('930x670');w.minsize(760,570);w.configure(bg=BG);w.transient(self.root)
        head=tk.Frame(w,bg=WHITE,padx=18,pady=15);head.pack(fill='x');text(head,d['number'],19,bold=True).pack(fill='x');text(head,f"{d['kind']} · {p['name']} · {d['day']} · {status(d)}",10,MUTED).pack(fill='x',pady=(4,0))
        self.cards([('Total',rs(d['total']),'Incl. tax'),('Paid',rs(d['paid']),'Recorded'),('Balance',rs(d['total']-d['paid']),'Outstanding')],w)
        ls=self.ledger.lines(id)
        self.grid(w,[('Item',240),('Quantity',90),('Rate',100),('GST %',70),('Total',120)],[(l['id'],(l['description'],qty(l['qty'])+' '+l['unit'],rs(l['rate']),money(l['tax']),rs(l['total']))) for l in ls],False)
        foot=tk.Frame(w,bg=BG,padx=12,pady=12);foot.pack(fill='x',side='bottom')
        def after(fn):
            def run():fn();w.destroy();self.go(self.page)
            self.edit(run)
        btn(foot,'Save PDF',lambda:self.safe(lambda:self.doc_pdf(id)),True).pack(side='left')
        if not d['void'] and d['kind']!='Estimate' and d['total']>d['paid']:btn(foot,'Record payment',lambda:after(lambda:self.pay_form(id,d['total']-d['paid']))).pack(side='left',padx=5)
        if not d['void'] and d['kind']=='Estimate' and not self.ledger.one('SELECT id FROM docs WHERE source=?',(id,)):
            btn(foot,'Convert to invoice',lambda:(w.destroy(),self.edit(lambda:self.new_doc('Invoice',id)))).pack(side='left',padx=5)
        if not d['void']:btn(foot,'Void document',lambda:after(lambda:self.ledger.void(id)) if mb.askyesno('Void document','Void this document and reverse its stock movement? Payments must be reversed first.',parent=w) else None).pack(side='right')
        if d['kind']!='Estimate':btn(foot,'Payment history',lambda:self.payment_history(id)).pack(side='left',padx=5)
    def doc_pdf(self,id):
        d=self.ledger.one('SELECT * FROM docs WHERE id=?',(id,));path=fd.asksaveasfilename(initialfile=d['number']+'.pdf',defaultextension='.pdf',filetypes=[('PDF document','*.pdf')],parent=self.root)
        if path:pdfdoc.document(self.ledger,id,path);mb.showinfo('PDF saved','Open this PDF to print or share it.\n'+path,parent=self.root)
    def pay_form(self,id,balance):
        d=self.form('Record payment',[('day','Payment date',TODAY()),('amount','Amount (₹)',str(balance/100)),('method','Payment method','UPI',['UPI','Bank transfer','Cash','Card','Cheque','Other']),('reference','Transaction reference / note','')],action='Record payment',size='520x420')
        if d:self.ledger.pay(id,**d)
    def payment_history(self,id):
        w=tk.Toplevel(self.root);w.title('Payment history');w.geometry('760x480');w.configure(bg=BG);rows=self.ledger.payments(id)
        t=self.grid(w,[('Date',105),('Amount',110),('Method',120),('Reference',190),('State',80)],[(p['id'],(p['day'],rs(p['amount']),p['method'],p['reference'],'Reversed' if p['void'] else 'Recorded')) for p in rows])
        btn(w,'Save receipt PDF',lambda:self.safe(lambda:self.receipt(self.selected(t))),True).pack(side='left',padx=12,pady=8)
        def reverse():
            if mb.askyesno('Reverse payment','Mark this record as reversed? This does not refund any money.',parent=w):
                self.ledger.reverse_payment(self.selected(t));w.destroy();self.go(self.page)
        btn(w,'Reverse record',lambda:self.edit(reverse)).pack(side='left')
    def receipt(self,id):
        p=fd.asksaveasfilename(initialfile=f'PAY-{id}.pdf',defaultextension='.pdf',filetypes=[('PDF','*.pdf')])
        if p:pdfdoc.receipt(self.ledger,id,p);mb.showinfo('Saved','Receipt PDF saved.',parent=self.root)
    def payments(self):
        self.title('Payment ledger','Manual receipts and outgoing payments, linked to documents.',[('Export CSV',lambda:self.export('payments'))])
        rows=self.ledger.rows('SELECT p.*,d.number,d.kind FROM payments p JOIN docs d ON d.id=p.doc ORDER BY p.day DESC,p.id DESC')
        self.tree=self.grid(self.body,[('Date',100),('Document',155),('Direction',105),('Amount',110),('Method',110),('Reference',135),('Status',90)],[(p['id'],(p['day'],p['number'],'Received' if p['kind']=='Invoice' else 'Paid',rs(p['amount']),p['method'],p['reference'],'Reversed' if p['void'] else 'Recorded')) for p in rows])
        foot=tk.Frame(self.body,bg=BG);foot.pack(fill='x',pady=10);btn(foot,'Receipt PDF',lambda:self.safe(lambda:self.receipt(self.selected(self.tree)))).pack(side='left')
        def rev():
            if mb.askyesno('Reverse record','This reverses the bookkeeping entry only. Continue?',parent=self.root):self.ledger.reverse_payment(self.selected(self.tree));self.go(self.page)
        btn(foot,'Reverse selected',lambda:self.edit(rev)).pack(side='left',padx=8)
    def expenses(self):
        self.title('Expenses','Record operating costs by category and payment method.',[('Add expense',lambda:self.edit(self.expense_form)),('Export CSV',lambda:self.export('expense'))])
        rows=self.ledger.rows('SELECT * FROM expense ORDER BY day DESC,id DESC');self.cards([('Operating expenses',rs(sum(x['amount'] for x in rows if not x['void'])),'All time'),('Expense entries',str(sum(not x['void'] for x in rows)),'Active records')])
        self.tree=self.grid(self.body,[('Date',100),('Category',140),('Description',240),('Amount',110),('Method',100),('Status',90)],[(x['id'],(x['day'],x['category'],x['description'],rs(x['amount']),x['method'],'Voided' if x['void'] else 'Recorded')) for x in rows]);btn(self.body,'Void selected',lambda:self.edit(lambda:(self.ledger.void_expense(self.selected(self.tree)),self.go(self.page))) if mb.askyesno('Void expense','Void the selected expense?',parent=self.root) else None).pack(anchor='w',pady=10)
    def expense_form(self):
        d=self.form('New expense',[('day','Date',TODAY()),('category','Category','Office'),('description','Description',''),('amount','Amount (₹)',''),('method','Method','UPI',['UPI','Cash','Bank transfer','Card','Cheque','Other']),('reference','Reference','')])
        if d:self.ledger.expense(d);self.go(self.page)
    def import_csv(self,table):
        import csv
        path=fd.askopenfilename(filetypes=[('CSV file','*.csv')],parent=self.root)
        if not path:return
        with open(path,encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f);required={'kind','name'} if table=='contacts' else {'sku','name','price','cost','tax','tracked','low'}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):raise ValueError('Use the included import template. Missing: '+', '.join(required-set(reader.fieldnames or [])))
            records=[]
            for row in reader:
                records.append(row)
                if len(records)>5000:raise ValueError('Import at most 5,000 rows per file')
        if not records:return
        if not mb.askyesno('Import records',f'Import {len(records)} rows? Valid rows will be created. Existing SKU or exact contact names are skipped. Invalid rows will be reported.',parent=self.root):return
        added=0;skipped=0;errors=[]
        for index,d in enumerate(records,2):
            try:
                if table=='contacts':
                    if self.ledger.one('SELECT id FROM contacts WHERE name=? COLLATE NOCASE AND kind=?',(d['name'],d['kind'])):skipped+=1;continue
                    self.ledger.contact(d)
                else:
                    if self.ledger.one('SELECT id FROM products WHERE sku=?',(d['sku'],)):skipped+=1;continue
                    d['tracked']=1 if str(d['tracked']).strip().lower() in ('1','yes','true') else 0
                    self.ledger.product(d)
                added+=1
            except Exception as e:errors.append(f'Line {index}: {e}')
        self.go(self.page)
        msg=f'Created {added}  •  Skipped {skipped}  •  Failed {len(errors)}'
        if errors:msg+='\n\n'+'\n'.join(errors[:12])
        mb.showinfo('Import complete',msg,parent=self.root)
    def export(self,table):
        allowed={'contacts','products','payments','expense','audit','movements','docs','lines'}
        if table not in allowed:raise ValueError('Invalid export')
        rows=self.ledger.rows('SELECT * FROM '+table+' ORDER BY id');keys=list(rows[0]) if rows else [r['name'] for r in self.ledger.rows('PRAGMA table_info('+table+')')]
        path=fd.asksaveasfilename(initialfile=table+'.csv',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:write_csv(path,keys,[[r[k] for k in keys] for r in rows]);mb.showinfo('Export complete','CSV saved. Raw money fields use paise and stock uses 1/1000 units.',parent=self.root)
    def export_docs(self,kind):
        rows=self.ledger.docs(kind);keys=['number','kind','name','day','due','mode','subtotal','discount','taxable','cgst','sgst','igst','total','paid','void']
        path=fd.asksaveasfilename(initialfile=kind.lower()+'s.csv',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            moneykeys=set(keys[6:14]);write_csv(path,keys,[[money(r[k]).replace(',','') if k in moneykeys else r[k] for k in keys] for r in rows])
    def reports(self):
        now=dt.date.today();start=getattr(self,'report_start',now.replace(day=1).isoformat());end=getattr(self,'report_end',TODAY());m=self.ledger.metrics(start,end)
        self.title('Financial reports',f'{start}  to  {end}  •  operational report, not statutory filing',[('Date range',self.report_range),('Export summary',lambda:self.report_export(m,start,end)),('Tax detail CSV',lambda:self.tax_detail(start,end))])
        self.cards([('Gross sales',rs(m['sales']),'Posted invoices'),('Gross purchases',rs(m['purchases']),'Posted purchase bills'),('Expenses',rs(m['expenses']),'Recorded expenses')]);self.cards([('Cash received',rs(m['received']),'In period'),('Cash paid',rs(m['paid']+m['expenses']),'Purchases + expenses'),('Net cash flow',rs(m['cash']),'Not accounting profit')]);self.cards([('Output CGST',rs(m['cgst']),'Sales tax'),('Output SGST',rs(m['sgst']),'Sales tax'),('Output IGST',rs(m['igst']),'Sales tax'),('Purchase GST',rs(m['input_tax']),'Unverified input tax')])
        rows=self.ledger.docs(start=start,end=end);self.grid(self.body,[('Number',150),('Type',100),('Date',100),('Party',170),('Tax',100),('Gross',115),('Status',90)],[(r['id'],(r['number'],r['kind'],r['day'],r['name'],rs(r['cgst']+r['sgst']+r['igst']),rs(r['total']),status(r))) for r in rows],select=self.doc_detail)
    def tax_detail(self,start,end):
        rows=self.ledger.rows("SELECT d.number,d.kind,d.day,d.mode,d.party,l.hsn,l.description,l.tax,l.taxable,l.cgst,l.sgst,l.igst,l.total FROM lines l JOIN docs d ON d.id=l.doc WHERE d.void=0 AND d.kind IN ('Invoice','Purchase') AND d.day BETWEEN ? AND ? ORDER BY d.day,d.number,l.id",(start,end))
        path=fd.asksaveasfilename(initialfile='tax-detail.csv',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:write_csv(path,['Number','Type','Date','Tax mode','GSTIN','HSN/SAC','Description','Rate %','Taxable INR','CGST INR','SGST INR','IGST INR','Total INR'],[(r['number'],r['kind'],r['day'],r['mode'],json.loads(r['party']).get('gstin',''),r['hsn'],r['description'],*[money(r[k]).replace(',','') for k in ('tax','taxable','cgst','sgst','igst','total')]) for r in rows])
    def report_range(self):
        d=self.form('Report period',[('start','Start date YYYY-MM-DD',getattr(self,'report_start',dt.date.today().replace(day=1).isoformat())),('end','End date YYYY-MM-DD',getattr(self,'report_end',TODAY()))],size='500x290')
        if d:self.ledger.metrics(d['start'],d['end']);self.report_start=d['start'];self.report_end=d['end'];self.go('Reports')
    def report_export(self,m,start,end):
        p=fd.asksaveasfilename(initialfile='financial-summary.csv',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if p:write_csv(p,['From','To','Metric','INR'],[(start,end,k,money(v).replace(',','')) for k,v in m.items()])
    def activity(self):
        self.title('Activity log','Local activity history, not a tamper-proof audit trail.',[('Export CSV',lambda:self.export('audit'))])
        rows=self.ledger.rows('SELECT * FROM audit ORDER BY id DESC');self.grid(self.body,[('UTC time',170),('Action',190),('Details',480)],[(x['id'],(x['at'],x['action'],x['detail'])) for x in rows])
    def settings(self):
        self.title('Settings','Company profile and local data safety.',[('Edit business profile',lambda:self.edit(self.profile))])
        card=panel(self.body);card.pack(fill='x',pady=(0,14));text(card,'Community edition',15,bold=True).pack(anchor='w',padx=18,pady=(15,6));text(card,'MIT licensed — free to use, modify and distribute. No subscription or activation.',10,MUTED).pack(anchor='w',padx=18,pady=(0,15))
        c=panel(self.body);c.pack(fill='x',pady=(0,14));text(c,'Backup & export',15,bold=True).pack(anchor='w',padx=18,pady=(15,6));text(c,'Database saved locally. Keep regular backups in a separate secure location.',10,MUTED).pack(anchor='w',padx=18);r=tk.Frame(c,bg=WHITE,padx=16,pady=13);r.pack(fill='x');btn(r,'Backup database',lambda:self.safe(self.backup),True).pack(side='left');btn(r,'Export invoice lines',lambda:self.export('lines')).pack(side='left',padx=8);btn(r,'Open data folder',lambda:os.startfile(self.rootdir) if os.name=='nt' else mb.showinfo('Data folder',str(self.rootdir))).pack(side='left')
        c=panel(self.body);c.pack(fill='x');text(c,'QPIND support',14,bold=True).pack(anchor='w',padx=18,pady=(15,8));text(c,'biz.cs@mail.qpind.site',12,TEAL).pack(anchor='w',padx=18);text(c,'Community support: contact Quantum Partners India. Do not send confidential billing records.',10,MUTED).pack(anchor='w',padx=18,pady=(5,15))
    def backup(self):
        p=fd.asksaveasfilename(initialfile='QPIND-Billing-'+TODAY()+'.sqlite3',defaultextension='.sqlite3',filetypes=[('SQLite backup','*.sqlite3')])
        if p:self.ledger.backup(p);mb.showinfo('Backup saved','Save this file securely; it contains your business records.',parent=self.root)
    def profile(self):
        d=self.form('Business profile',[('name','Display name',''),('address','Business address',''),('phone','Phone',''),('email','Email',''),('gstin','GSTIN',''),('state','State',''),('bank','Bank / payment instructions',''),('terms','Invoice terms',''),('prefix','Invoice number prefix','INV')],self.ledger.settings(),size='550x700')
        if d:self.ledger.set_settings(d);self.go(self.page)
class DocEditor(tk.Toplevel):
    def __init__(self,app,kind,contacts,source):
        super().__init__(app.root);self.app=app;self.kind=kind;self.source=source;self.items=[];self.title('New '+kind.lower());self.geometry('1000x720');self.minsize(850,640);self.configure(bg=BG);self.transient(app.root);self.grab_set()
        head=tk.Frame(self,bg=WHITE,padx=20,pady=14);head.pack(fill='x');text(head,'Create '+kind.lower(),20,bold=True).pack(fill='x');text(head,'Review line items, tax mode and totals before posting.',10,MUTED).pack(fill='x')
        self.contacts={str(x['id'])+' • '+x['name']:x['id'] for x in contacts};self.party=tk.StringVar(value=next(iter(self.contacts)));self.day=tk.StringVar(value=TODAY());self.due=tk.StringVar(value=(dt.date.today()+dt.timedelta(days=15)).isoformat());self.mode=tk.StringVar(value='none');self.notes=tk.StringVar()
        if source:
            doc=app.ledger.one('SELECT * FROM docs WHERE id=?',(source,));self.party.set(next(k for k,v in self.contacts.items() if v==doc['contact']));self.mode.set(doc['mode']);self.notes.set(doc['notes'] or '')
            self.items=[dict(product=x['product'],description=x['description'],hsn=x['hsn'],unit=x['unit'],quantity=qty(x['qty']),rate=str(x['rate']/100),discount=str(x['disc']/100),tax=str(x['tax']/100)) for x in app.ledger.lines(source)]
        box=tk.Frame(self,bg=BG,padx=18,pady=12);box.pack(fill='x');box.columnconfigure(0,weight=3);box.columnconfigure(1,weight=1);box.columnconfigure(2,weight=1);box.columnconfigure(3,weight=2)
        for i,(label,var,opts) in enumerate([('Customer / vendor',self.party,list(self.contacts)),('Document date',self.day,None),('Due date',self.due,None),('Tax mode',self.mode,['none','intra','inter'])]):
            text(box,label,10,bg=BG,bold=True).grid(row=0,column=i,sticky='w',padx=4);w=ttk.Combobox(box,textvariable=var,values=opts,state='readonly') if opts else ttk.Entry(box,textvariable=var);w.grid(row=1,column=i,sticky='ew',padx=4,pady=6)
        toolbar=tk.Frame(self,bg=BG,padx=22);toolbar.pack(fill='x');btn(toolbar,'+ Add item',lambda:app.safe(self.line),True).pack(side='left');btn(toolbar,'Edit item',lambda:app.safe(lambda:self.line(self.selected()))).pack(side='left',padx=6);btn(toolbar,'Remove item',lambda:app.safe(self.remove)).pack(side='left')
        bottom=tk.Frame(self,bg=WHITE,padx=20,pady=13);bottom.pack(side='bottom',fill='x');self.sum=text(bottom,'',15,TEAL,bold=True);self.sum.pack(side='left');btn(bottom,'Post '+kind.lower(),lambda:app.safe(self.post),True).pack(side='right');btn(bottom,'Cancel',self.destroy).pack(side='right',padx=8)
        n=tk.Frame(self,bg=BG,padx=22,pady=10);n.pack(side='bottom',fill='x');text(n,'Notes / payment terms',10,bg=BG).pack(anchor='w');ttk.Entry(n,textvariable=self.notes).pack(fill='x',ipady=5)
        self.tree=ttk.Treeview(self,columns=('item','quantity','rate','discount','tax','total'),show='headings',selectmode='browse')
        for col,label,w in [('item','Product / description',345),('quantity','Qty',80),('rate','Rate (₹)',95),('discount','Discount %',95),('tax','GST %',85),('total','Total (₹)',120)]:self.tree.heading(col,text=label);self.tree.column(col,width=w,minwidth=65)
        self.tree.pack(fill='both',expand=True,padx=22,pady=10);self.tree.bind('<Double-1>',lambda _:app.safe(lambda:self.line(self.selected())));self.mode.trace_add('write',lambda *_:self.refresh());self.refresh()
    def selected(self):
        x=self.tree.selection()
        if not x:raise ValueError('Select an item first')
        return int(x[0])
    def refresh(self):
        self.tree.delete(*self.tree.get_children());total=tax=0
        for i,l in enumerate(self.items):
            a=invoice_line(l['quantity'],l['rate'],l['discount'],l['tax'],self.mode.get());total+=a['total'];tax+=a['cgst']+a['sgst']+a['igst'];self.tree.insert('','end',iid=str(i),values=(l['description'],l['quantity'],l['rate'],l['discount'],l['tax'] if self.mode.get()!='none' else '0',money(a['total'])))
        self.sum.configure(text=f'Total {rs(total)}   •   GST {rs(tax)}')
    def remove(self):self.items.pop(self.selected());self.refresh()
    def line(self,i=None):
        products=self.app.ledger.rows('SELECT * FROM products WHERE archived=0 ORDER BY sku');opts={'Custom line':None,**{p['sku']+' • '+p['name']:p for p in products}}
        old=dict(self.items[i]) if i is not None else {}
        selected=next((key for key,p in opts.items() if p and old.get('product')==p['id']),'Custom line')
        # Product choice first: SKU in searchable selection labels. Values are editable in item dialog.
        d=self.app.form('Choose item',[('product','Select catalog item or custom line',selected,list(opts))],action='Continue',size='600x260')
        if not d:return
        p=opts[d['product']]
        v=old if i is not None and d['product']==selected else dict(description=p['name'],hsn=p['hsn'],unit=p['unit'],quantity='1',rate=str((p['cost'] if self.kind=='Purchase' else p['price'])/100),discount='0',tax=str(p['tax']/100)) if p else {}
        fields=[('description','Description',''),('hsn','HSN / SAC',''),('unit','Unit','pcs'),('quantity','Quantity','1'),('rate','Unit rate (₹ before GST)','0'),('discount','Discount %','0'),('tax','GST %','0')]
        a=self.app.form('Item details',fields,v,action='Add / update item',size='530x640')
        if a:
            if not a['description'].strip():raise ValueError('Description required')
            invoice_line(a['quantity'],a['rate'],a['discount'],a['tax'],self.mode.get());a['product']=p['id'] if p else None
            if i is None:self.items.append(a)
            else:self.items[i]=a
            self.refresh()
    def post(self):
        if not self.items:raise ValueError('Add at least one item')
        if not mb.askyesno('Post document','Post this document? Issued documents are immutable; void and reissue if needed.',parent=self):return
        id=self.app.ledger.post(self.kind,self.contacts[self.party.get()],self.day.get(),self.due.get(),self.mode.get(),self.items,self.notes.get(),self.source);self.destroy();self.app.go(self.app.page);self.app.doc_detail(id)
if __name__=='__main__':
    root=tk.Tk()
    try:BillingApp(root);root.mainloop()
    except Exception as e:
        mb.showerror('QPIND Billing Community',str(e));root.destroy()
