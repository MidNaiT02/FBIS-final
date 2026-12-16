"""Build the five-person English exam deck from the team's template and data.

One slide per student, in numbered team order. No second presentation is needed.
The theme resource contains the original master/layouts, not additional slides.
Standard-library-only generator: all slide text and visual elements are editable.
The BI snapshot is read from the team's existing analysis/forecast files.
"""
import argparse
import csv
import json
import os
import posixpath
import re
import sqlite3
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZipFile, ZIP_DEFLATED, BadZipFile

OUTPUT = 'EXAM_PRESENTATION.pptx'
TEMPLATE = 'presentation_assets/theme.zip'
DATA = Path(__file__).resolve().parent / 'data'
OWNERS = ('Akzhigitov Abilkaiyr', 'Kurbanaliyev Alibek', 'Baigaliyev Dastan', 'Bakhramov Abdulaziz', 'Shointay Aigerim')
ROLES = ('Data & ERP', 'Process & Supply Chain', 'E-commerce & User Roles', 'BI & AI', 'CRM & Business Analysis')
TITLES = ('One database connects Qazaq Republic', 'From order to delivery and replenishment', 'A complete shopping journey', 'Four KPIs and a four-week demand forecast', 'Customer loyalty and the business rollout')
EXAM_SLIDES = 5
COSTS = (4800000, 450000, 150000, 120000, 60000, 370000)
TOTAL = sum(COSTS)
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
NAVY='172A48'; INK='192B45'; SUB='415671'; WHITE='FFFFFF'; BAND='F0F4FA'; GRID='D6E0ED'; ORANGE='E57627'; BLUE='2C5294'; PALE='FFE5CC'; BROWN='843E06'; GREEN='258457'
W=13.333333; H=7.5
for prefix, uri in [('p',P),('a',A),('r',R)]: ET.register_namespace(prefix,uri)

def tag(n, s): return '{'+n+'}'+s

def xml(root):
    uri=root.tag.split('}')[0].lstrip('{')
    if uri in (REL,CT): ET.register_namespace('',uri)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)

def emu(n): return round(n*914400)

def load_bi_data(data=DATA):
    bi=json.loads((data/'bi_analysis.json').read_text(encoding='utf-8'))
    fc=json.loads((data/'forecast.json').read_text(encoding='utf-8'))
    with (data/'forecast_next4.csv').open(encoding='utf-8', newline='') as f: rows=list(csv.DictReader(f))
    with (data/'weekly_units_by_category.csv').open(encoding='utf-8', newline='') as f: weekly=list(csv.DictReader(f))
    weeks=sorted({r['week_start'] for r in rows})
    totals=[sum(int(r['forecast_units']) for r in rows if r['week_start']==w) for w in weeks]
    cats=[c for c in weekly[0] if c!='week']
    trend={c:100*(sum(int(r['forecast_units']) for r in rows if r['category']==c)-sum(float(r[c]) for r in weekly[-4:]))/sum(float(r[c]) for r in weekly[-4:]) for c in cats if sum(float(r[c]) for r in weekly[-4:])}
    k=bi['kpi_12m']; g=bi['kpi_growth_pct']
    required=(f"{k['total_revenue']/1e6:.1f}M ₸",f"{k['total_orders']:,}",f"{k['average_order_value']:,} ₸",f"{k['low_stock_products']} of {k['catalogue_products']}",f"{sum(totals)} units",f"{fc['improvement_h1_4']}%",f"{fc['wape_model_h1_4']}%")
    return dict(bi=bi,fc=fc,k=k,g=g,totals=totals,trend=trend,weeks=weeks,required=required)


def load_erp(data=DATA):
    with sqlite3.connect((data/'qazaq_republic.db').resolve().as_uri()+'?mode=ro',uri=True) as con:
        counts={t:con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('Customers','Products','Suppliers','Orders','Inventory','Stores','ProductVariants')}
        seg=con.execute("SELECT SUM(n=0), SUM(n BETWEEN 1 AND 2), SUM(n>=3) FROM (SELECT c.customer_id, COUNT(o.order_id) n FROM Customers c LEFT JOIN Orders o ON o.customer_id=c.customer_id AND lower(o.status)='delivered' GROUP BY c.customer_id)").fetchone()
    alert=con.execute("""SELECT p.name,v.size,v.colour,st.name,i.stock_qty,i.reorder_level,MAX(i.reorder_level*2-i.stock_qty,i.reorder_level),su.name,su.delivery_days
            FROM Inventory i JOIN ProductVariants v USING(variant_id) JOIN Products p USING(product_id) JOIN Stores st USING(store_id)
            JOIN Suppliers su ON su.supplier_id=(SELECT sp.supplier_id FROM SupplierProducts sp JOIN Suppliers sp_s ON sp_s.supplier_id=sp.supplier_id WHERE sp.product_id=p.product_id AND sp_s.active=1 ORDER BY sp_s.delivery_days,sp.unit_cost,sp_s.supplier_id LIMIT 1)
            WHERE i.stock_qty<=i.reorder_level ORDER BY i.stock_qty,i.store_id,i.variant_id LIMIT 1""").fetchone()
    if alert is None: raise ValueError('No low-stock row with a supplier for the presentation')
    return counts,seg,alert


class Slide:
    def __init__(self,i,dark=False):
        self.i=i; self.dark=dark; self.shapes=[]; self.next_id=2; self.notes=[]; self.sources=[]
        fg=WHITE if dark else NAVY; sub='BFD0E5' if dark else SUB
        self.text(.57,.33,12.19,.30, f'QAZAQ REPUBLIC     /     {ROLES[i-1].upper()}',12,sub,True)
        self.text(.57,.81,12.19,.75,TITLES[i-1],32,fg,True)
        self.box(.57,1.62,12.19,.025,'5E7899' if dark else GRID)
        self.text(.57,7.10,10.9,.25,f'{OWNERS[i-1]}  /  {ROLES[i-1]}',11,sub,True)
        self.text(11.75,7.10,1.01,.25,f'{i} / 5',11,sub,align='r')
    def shape(self,x,y,w,h,lines=(),fill=None,border=None,margin=0,align='l',name='Text'):
        i=self.next_id; self.next_id+=1
        sf=f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else '<a:noFill/>'
        ln=f'<a:ln w="9525"><a:solidFill><a:srgbClr val="{border}"/></a:solidFill></a:ln>' if border else '<a:ln><a:noFill/></a:ln>'
        ps=[]
        for value,size,color,bold in lines:
            ps.append(f'<a:p><a:pPr algn="{align}"><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr><a:r><a:rPr lang="en-US" sz="{int(size*100)}" b="{int(bold)}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>{escape(value)}</a:t></a:r><a:endParaRPr lang="en-US" sz="{int(size*100)}"/></a:p>')
        tx=f'<p:txBody><a:bodyPr wrap="square" lIns="{emu(margin)}" tIns="{emu(margin)}" rIns="{emu(margin)}" bIns="{emu(margin)}" anchor="t"><a:noAutofit/></a:bodyPr><a:lstStyle/>{"".join(ps) or "<a:p/>"}</p:txBody>' if lines else ''
        self.shapes.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name={quoteattr(name+" "+str(i))}/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{sf}{ln}</p:spPr>{tx}</p:sp>')
    def text(self,x,y,w,h,value,size=17,color=INK,bold=False,align='l'):
        self.shape(x,y,w,h,[(s,size,color,bold) for s in value.split('\n')],align=align,name='Text')
    def box(self,x,y,w,h,color,border=None): self.shape(x,y,w,h,fill=color,border=border,name='Panel')
    def heading(self,x,y,w,value): self.text(x,y,w,.35,value,17,WHITE if self.dark else NAVY,True)
    def footer(self, value): self.text(.57,6.78,12.19,.23,value,10.5,'BFD0E5' if self.dark else SUB)
    def row(self,x,y,width,label,value,detail='',dark=False):
        fg=WHITE if dark else NAVY; sub='BFD0E5' if dark else SUB
        self.text(x,y,width*.45,.30,label,16,sub,True)
        self.text(x+width*.45,y-.02,width*.55,.42,value,20,fg,True)
        if detail: self.text(x+width*.45,y+.37,width*.55,.30,detail,13,sub)
        self.box(x,y+.77,width,.012,'5E7899' if dark else GRID)
    def render(self):
        bg=NAVY if self.dark else WHITE
        return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sld xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}" showMasterSp="0"><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm/></p:grpSpPr>{"".join(self.shapes)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>').encode()


def make_slides(data=DATA):
    c,seg,alert=load_erp(data); d=load_bi_data(data); k=d['k']; fc=d['fc']; g=d['g']
    s=Slide(1,True)
    s.text(.57,1.83,12.19,.50,'Kazakh apparel brand founded in 2017. Shared data reduces stock discrepancies.',18,'D7E4F3')
    s.heading(.57,2.53,6.1,'Shared data model')
    for j,(label,value) in enumerate([('Customers',c['Customers']),('Products',c['Products']),('Suppliers',c['Suppliers']),('Orders',c['Orders']),('Stock records',c['Inventory'])]):
        y=2.99+j*.57; s.text(.62,y,3.1,.36,label,16,'BFD0E5'); s.text(3.83,y-.03,1.70,.42,f'{value:,}',20,WHITE,True,align='r'); s.box(.62,y+.46,4.91,.012,'5E7899')
    s.heading(6.15,2.53,6.61,'ERP: one purchase changes the system')
    for j,(title,desc) in enumerate([('1. Create order','Customer + selected product variant'),('2. Reserve stock','Inventory decreases; movement is recorded'),('3. Complete payment','Sales totals update from the saved amount'),('4. Verify consistency','Manager checks order, sales and stock ledger')]):
        y=2.99+j*.72; s.text(6.15,y,6.48,.30,title,17,WHITE,True); s.text(6.15,y+.34,6.48,.32,desc,15,'BFD0E5')
    s.footer(f"Simulated data: {c['Stores']} stores, {c['ProductVariants']} size/colour variants. Foreign keys, constraints and atomic transactions protect stock.")
    s.notes=['Introduce Qazaq Republic, founded in 2017, and the first business risk: inaccurate stock by size and location. This is a classroom prototype using synthetic data, not verified company records.','Show Customers, Products, ProductVariants, Stores, Suppliers, Inventory, Orders, OrderItems, Payments, Returns and PurchaseOrders in the shared database. All five main tables have at least 20 records.','Explain primary/foreign keys, non-negative stock, atomic cart reservations and cancellation restoration. During the demo show the same item before and after the purchase, the stock movement ledger and live ERP sales totals.']
    s.sources=['DATABASE_DESIGN.md; data/qazaq_republic.db; data/erp_queries.sql; figures/fig_erd.png.']
    slides=[s]
    s=Slide(2)
    s.text(.57,1.84,12.19,.45,'Reduce slow fulfilment and unclear hand-offs with a traceable order lifecycle.',18,SUB)
    s.heading(.57,2.47,12.19,'Order lifecycle')
    steps=['New order','Test payment','Packing','Shipping','Delivered']
    for j,v in enumerate(steps):
        x=.57+j*2.48; s.box(x,2.94,2.24,.76,NAVY if j in (0,4) else BAND); s.text(x+.10,3.17,2.04,.29,v,16,WHITE if j in (0,4) else NAVY,True,align='ctr')
        if j<4: s.text(x+2.26,3.13,.22,.32,'›',20,SUB,True,align='ctr')
    s.text(.57,3.86,12.19,.35,'Staff access is role-checked. Eligible cancellations restore reserved stock and keep the status history.',15,SUB)
    s.heading(.57,4.50,5.64,'Low-stock alert and suggested reorder')
    s.box(.57,4.94,5.64,1.38,BAND)
    s.text(.75,5.04,5.28,.35,f'{alert[0]} · {alert[1]} / {alert[2]}',17,NAVY,True)
    s.text(.75,5.40,5.28,.32,f'{alert[4]} units on hand / {alert[5]} minimum · Reorder {alert[6]}',16,BROWN,True)
    s.text(.75,5.78,5.28,.31,f'{alert[7]} · {alert[8]} days',15,SUB)
    s.heading(6.59,4.50,6.17,'Replenishment workflow')
    s.text(6.59,4.96,6.17,.42,'Review supplier and delivery lead time',17,INK,True)
    s.text(6.59,5.43,6.17,.42,'Create purchase order, then receive goods',17,INK)
    s.text(6.59,5.90,6.17,.42,'Inventory rises and the ledger records receipt',17,INK)
    s.footer('Baseline low-stock example from SQLite. The selected row and lead time are simulated data.')
    s.notes=['Explain the second business risk: slow order processing and limited operational visibility. The new-to-packed transition requires successful payment. The assigned staff or manager advances the lifecycle and customer tracking shows the same state.','Show an actual low-stock row. Use its recommended supplier, delivery lead time and suggested quantity, create a PO and receive it. Verify inventory increases and the movement is recorded.','The slide uses a real row from the synthetic database baseline. Demonstrate the currently selected row in the app, since live transactions can change stock.']
    s.sources=['PROCESS_AUTOMATION.md; figures/fig_bpmn_asis.png; figures/fig_bpmn_tobe.png; figures/fig_valuechain.png.']
    slides.append(s)
    s=Slide(3)
    s.text(.57,1.84,12.19,.45,'A responsive shop connects the customer, assigned store and manager to the same records.',18,SUB)
    s.heading(.57,2.47,6.25,'Customer journey')
    for j,(label,desc) in enumerate([('01  Register / sign in','Account identity and personal orders'),('02  Browse and choose','Search or filter; select size and colour'),('03  Cart and checkout','Update quantity; enter delivery details'),('04  Test payment and tracking','Pay in My orders; follow fulfilment')]):
        y=2.92+j*.78; s.text(.57,y,6.15,.33,label,17,NAVY,True); s.text(.57,y+.34,6.15,.35,desc,15,SUB)
    s.heading(7.09,2.47,5.67,'Role-based access')
    for j,(role,detail) in enumerate([('Customer','Shop, cart, own orders'),('Staff','Operational orders and assigned stock'),('Manager','Dashboard, CRM, suppliers, forecast')]):
        y=2.92+j*1.00; s.box(7.09,y,5.67,.86,BAND); s.text(7.27,y+.11,5.31,.28,role,17,NAVY,True); s.text(7.27,y+.46,5.31,.27,detail,15,SUB)
    s.text(7.09,6.02,5.67,.48,'Mobile demo: register, buy, pay and track.',15,BROWN,True)
    s.footer('Test payment only. Staff demo accounts preserve the operator and store-staff permissions.')
    s.notes=['Use a phone-sized browser window. Register or sign in, find a product by name/category, choose a size and colour, add it to the cart and create the order. Open My orders and pay with Test card or Test wallet.','Show the assigned store and status. Staff and manager see appropriate separate screens; customers can access only their own orders. The API also enforces permissions, rather than relying solely on hiding navigation.','Real browser/mobile interaction remains a rehearsal step; the responsive CSS and backend flows were covered by automated checks.']
    s.sources=['static/index.html; static/globals.css; ECOMMERCE_ROLES_CONTRIBUTION.md; FRONTEND_ACCEPTANCE.md.']
    slides.append(s)
    s=Slide(4)
    s.text(.57,1.84,12.19,.40,'Report year: 1 Dec 2025 to 30 Nov 2026. KPIs refresh from SQLite every 10 seconds.',18,SUB)
    s.heading(.57,2.43,6.12,'Dashboard: measure and decision')
    vals=[('Total revenue',d['required'][0],f"{g['total_revenue']:+.1f}% YoY · Evaluate financial performance"),('Total orders',d['required'][1],f"{g['total_orders']:+.1f}% YoY · Plan staffing capacity"),('Average order value',d['required'][2],f"{g['average_order_value']:+.1f}% YoY · Test pricing and bundles"),('Low-stock products',d['required'][3],f"{k['empty_positions']} empty positions · Prioritize replenishment")]
    for j,(label,value,detail) in enumerate(vals):
        y=2.91+j*.86; s.text(.57,y,3.12,.35,label,16,NAVY,True); s.text(3.73,y-.02,2.76,.38,value,20,NAVY,True,align='r'); s.text(.57,y+.39,5.92,.32,detail,14,SUB); s.box(.57,y+.74,5.92,.012,GRID)
    s.heading(6.9,2.43,5.86,'AI: predicted category demand')
    s.text(6.9,2.89,5.86,.52,f'{sum(d["totals"])} units',30,NAVY,True)
    s.text(6.9,3.45,5.86,.32,f"Ridge regression on {fc['weeks']} weeks of orders",15,SUB)
    maxv=max(d['totals']); base=4.94
    for j,v in enumerate(d['totals']):
        x=7.09+j*1.40; h=v/maxv*.82; s.box(x,base-h,.92,h,BLUE if j<3 else ORANGE); s.text(x-.12,base-h-.30,1.16,.27,str(v),15,NAVY,True,align='ctr'); s.text(x-.12,base+.09,1.16,.27,f'Week {j+1}',12,SUB,align='ctr')
    s.text(6.9,5.39,5.86,.38,f"{fc['improvement_h1_4']}% lower error vs naive; WAPE {fc['wape_model_h1_4']}%",15,GREEN,True)
    rising=[c for c,v in sorted(d['trend'].items(),key=lambda a:-a[1]) if v>=10]
    s.text(6.9,5.89,5.86,.57,'Prepare extra stock: '+', '.join(rising)+'.',16,NAVY,True)
    s.footer('Paid, non-cancelled orders. Synthetic data. Forecast: estimate, not a guarantee; purchasing approval remains with the manager.')
    s.notes=['Open the manager dashboard and explain the four KPIs and decisions. The report year opens with the baseline figures plus the order just paid in the demonstration. Completed sale means paid and non-cancelled.','The dashboard also offers revenue by month, product performance and inventory pressure. The original team analysis identifies hoodie revenue as the leading category.','Ridge regression uses weekly category units, lags, a four-week average, same week last year and seasonality. The four bars show exact weekly forecast totals from forecast_next4.csv. Eight hidden weeks: WAPE '+str(fc['wape_model_h1_4'])+'%, '+str(fc['improvement_h1_4'])+'% lower error vs last-week baseline. The forecast UI shows 80% ranges and category recommendations.','Explain how a manager could prepare inventory for '+', '.join(rising)+'. AI recommends; the manager approves POs. The live forecast and detailed BI/AI report retain all original charts and validation.']
    s.sources=['data/bi_analysis.json; data/forecast.json; data/forecast_next4.csv; data/weekly_units_by_category.csv; BI_AI_REPORT.md.']
    slides.append(s)
    s=Slide(5)
    s.text(.57,1.84,12.19,.40,'Improve retention with transparent loyalty pricing and a practical one-store pilot.',18,SUB)
    s.heading(.57,2.44,6.22,'CRM segmentation and automatic VIP offer')
    for j,(label,criteria,value) in enumerate(zip(('New','Regular','VIP'),('0 deliveries','1–2 deliveries','3+ deliveries'),seg)):
        x=.57+j*2.10; s.box(x,2.91,1.96,1.30,PALE if j==2 else BAND); s.text(x+.10,3.02,1.76,.29,label,16,BROWN if j==2 else NAVY,True); s.text(x+.10,3.33,1.76,.41,f'{value:,}',24,BROWN if j==2 else NAVY,True); s.text(x+.10,3.81,1.76,.25,criteria,13,SUB)
    s.text(.57,4.43,6.16,.39,'VIP: 10% OFF automatically (LOYAL10)',18,BROWN,True)
    s.text(.57,4.89,6.16,.39,'19,800 − 1,980 = 17,820 KZT',21,NAVY,True)
    s.text(.57,5.41,6.16,.70,'Profiles show order history, spending and purchase frequency. The code is restricted to VIP accounts and the discount is saved.',16,INK)
    s.heading(7.13,2.44,5.63,'Competitive advantage and rollout')
    s.text(7.13,2.86,5.63,.78,'Qazaq Republic: QR+ cashback.\nLC Waikiki: online cart and store availability.\nZara: tracking and interest newsletters.',14.5,SUB)
    s.text(7.13,3.66,5.63,.63,'Our proposed edge: shared stock, order history, AI and automatic VIP pricing.',17,NAVY,True)
    s.box(7.13,4.48,5.63,1.65,BAND)
    s.text(7.31,4.61,5.27,.34,'12-month pilot: KZT 5.95M estimated',18,NAVY,True)
    s.text(7.31,5.01,5.27,.49,'M1–2 requirements / M3–4 ERP / M5–6 shop + CRM / M7–8 supply chain',14,INK)
    s.text(7.31,5.56,5.27,.49,'M9–10 BI/AI / M11 four staff workshops and tests / M12 launch + evaluation',14,INK)
    s.footer('Competitors: official Kazakhstan retail pages (16 Dec 2026). Pilot estimates, not actual expenses. Detailed comparison and budget in project docs.')
    s.notes=['The third business risk is weak retention and limited personalized offers. New = no delivered orders; Regular = one or two; VIP = three or more. CRM tracks delivered spending, 365-day frequency, repeat customers and valuable customers. The VIP account receives 10% once; a New or Regular account cannot use LOYAL10. The backend saves the promo and final total.','Business problems across the presentation: stock discrepancies (ERP and stock ledger); slow processing and limited visibility (status history and stock reservations); weak retention (CRM and automatic pricing). These are hypotheses for a pilot, not established company failures.','Compare all five criteria: Qazaq Republic has online shop, QR+ cashback, store availability checks and profile purchases; LC Waikiki has online size/cart, public promotions, store availability tab, order support and promotional email; Zara has online shop, account benefits, availability help, account/email tracking and interest-based newsletter. Tier rules and internal systems are not established by public pages. Our proposed edge is integrated stock, order status, supplier purchasing, forecast and explainable VIP offer.','12-month schedule: months 1–2 requirements; 3–4 database and ERP; 5–6 shop and CRM; 7–8 supply chain; 9–10 BI/AI; 11 four training workshops and UAT; 12 pilot launch and evaluation. Workshops cover checkout/CRM, fulfilment, stock receipt and management/BI.','Estimated KZT: development 4,800,000; hosting and maintenance 450,000; training 150,000; data migration 120,000; technical support 60,000; devices and contingency 370,000. Total 5,950,000. The team non-development envelope is 1,150,000. All are estimates, not actual expenses.','Show the manager CRM profile, order history and segment. Use the seeded VIP shopper to preview and save a discount; demonstrate non-VIP restriction if time allows. See STUDENT_5_DEMO.md.']
    s.sources=['BUSINESS_ANALYSIS.md; COMPETITOR_ANALYSIS.md; COMPETITOR_SOURCES.md; IMPLEMENTATION_PLAN.md; https://qazaqrepublic.com/ru/faq; https://www.lcwaikiki.kz/kontakty; https://www.lcwaikiki.kz/statika/privacynotice; https://www.zara.com/kz/en/; https://www.zara.com/kz/ru/help-center/ItemsAvailability; https://www.zara.com/kz/ru/help-center/OrderStatus; https://www.zara.com/kz/ru/help-center/Newsletter.']
    slides.append(s)
    return slides


def relations(rows):
    root=ET.Element(tag(REL,'Relationships'))
    for id,kind,target in rows: ET.SubElement(root,tag(REL,'Relationship'),Id=id,Type=f'{R}/{kind}',Target=target)
    return xml(root)


def notes_xml(template,slide):
    root=ET.fromstring(template)
    body=next(sp.find(tag(P,'txBody')) for sp in root.iter(tag(P,'sp')) if sp.find('.//'+tag(P,'ph')) is not None and sp.find('.//'+tag(P,'ph')).get('type')=='body')
    for p in list(body):
        if p.tag==tag(A,'p'): body.remove(p)
    for title,lines in [('Notes',slide.notes),('Sources',slide.sources)]:
        if title=='Sources': ET.SubElement(body,tag(A,'p')); ET.SubElement(body,tag(A,'p'))
        p=ET.SubElement(body,tag(A,'p')); r=ET.SubElement(p,tag(A,'r')); ET.SubElement(r,tag(A,'rPr'),b='1'); ET.SubElement(r,tag(A,'t')).text=title
        for line in lines:
            p=ET.SubElement(body,tag(A,'p')); pp=ET.SubElement(p,tag(A,'pPr'),marL='228600',indent='-114300'); ET.SubElement(pp,tag(A,'buChar'),char='•'); r=ET.SubElement(p,tag(A,'r')); ET.SubElement(r,tag(A,'t')).text=line
    return xml(root)


def assemble(root,target):
    slides=make_slides(root/'data')
    with ZipFile(root/TEMPLATE) as z: parts={n:z.read(n) for n in z.namelist()}
    note_template=parts.pop('_template/notes.xml')
    pres=ET.fromstring(parts['ppt/presentation.xml']); lst=pres.find(tag(P,'sldIdLst')); lst.clear()
    rel=ET.fromstring(parts['ppt/_rels/presentation.xml.rels'])
    for n in list(rel):
        if n.get('Type','').endswith('/slide'): rel.remove(n)
    ct=ET.fromstring(parts['[Content_Types].xml'])
    for n in list(ct):
        if n.get('PartName','').startswith(('/ppt/slides/','/ppt/notesSlides/','/ppt/charts/','/ppt/embeddings/')): ct.remove(n)
    ep=ET.fromstring(parts['docProps/app.xml']); ns=ep.tag.split('}')[0]+'}'
    ep.find(ns+'Slides').text=str(len(slides)); ep.find(ns+'Notes').text=str(len(slides)); parts['docProps/app.xml']=xml(ep)
    for i,s in enumerate(slides,1):
        rid='rIdExam'+str(i); ET.SubElement(lst,tag(P,'sldId'),{'id':str(255+i),tag(R,'id'):rid})
        ET.SubElement(rel,tag(REL,'Relationship'),Id=rid,Type=R+'/slide',Target=f'slides/slide{i}.xml')
        parts[f'ppt/slides/slide{i}.xml']=s.render()
        parts[f'ppt/slides/_rels/slide{i}.xml.rels']=relations([('rId1','slideLayout','../slideLayouts/slideLayout6.xml'),('rId2','notesSlide',f'../notesSlides/notesSlide{i}.xml')])
        parts[f'ppt/notesSlides/notesSlide{i}.xml']=notes_xml(note_template,s)
        parts[f'ppt/notesSlides/_rels/notesSlide{i}.xml.rels']=relations([('rId1','notesMaster','../notesMasters/notesMaster1.xml'),('rId2','slide',f'../slides/slide{i}.xml')])
        for part,kind in [(f'/ppt/slides/slide{i}.xml','slide'),(f'/ppt/notesSlides/notesSlide{i}.xml','notesSlide')]: ET.SubElement(ct,tag(CT,'Override'),PartName=part,ContentType=f'application/vnd.openxmlformats-officedocument.presentationml.{kind}+xml')
    parts['ppt/presentation.xml']=xml(pres); parts['ppt/_rels/presentation.xml.rels']=xml(rel); parts['[Content_Types].xml']=xml(ct)
    with ZipFile(target,'w',ZIP_DEFLATED) as out:
        for n,b in sorted(parts.items()): out.writestr(n,b)


def deck_contents(path):
    with ZipFile(path) as z:
        if z.testzip(): raise ValueError('Damaged presentation archive')
        names=set(z.namelist())
        for n in names:
            if n.endswith(('.xml','.rels')): ET.fromstring(z.read(n))
            if n.endswith('.rels'):
                base=posixpath.dirname(posixpath.dirname(n)) if n!='_rels/.rels' else ''
                for r in ET.fromstring(z.read(n)):
                    if r.get('TargetMode')=='External': continue
                    t=r.get('Target',''); t=t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join(base,t))
                    if t not in names: raise ValueError(f'Unresolved package relationship: {n}: {t}')
        pres=ET.fromstring(z.read('ppt/presentation.xml')); ids=pres.find(tag(P,'sldIdLst'))
        rel=ET.fromstring(z.read('ppt/_rels/presentation.xml.rels')); targets={r.get('Id'):r.get('Target') for r in rel}
        slide_parts={n for n in names if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)}
        if len(ids)!=EXAM_SLIDES or len(slide_parts)!=EXAM_SLIDES: raise ValueError('Expected exactly five slides')
        content=[]; notes=[]
        for item in ids:
            n='ppt/'+targets[item.get(tag(R,'id'))]; root=ET.fromstring(z.read(n)); content.append(' '.join(t.text or '' for t in root.iter(tag(A,'t'))))
            sr=ET.fromstring(z.read(posixpath.dirname(n)+'/_rels/'+posixpath.basename(n)+'.rels')); nt=next(r.get('Target') for r in sr if r.get('Type','').endswith('/notesSlide')); nr=ET.fromstring(z.read(posixpath.normpath(posixpath.join(posixpath.dirname(n),nt)))); notes.append(' '.join(t.text or '' for t in nr.iter(tag(A,'t'))))
        return content,notes


def validate_exam(path,data=DATA):
    try: content,notes=deck_contents(path)
    except (OSError,KeyError,ET.ParseError,BadZipFile,TypeError,StopIteration) as exc: raise ValueError(f'Invalid exam presentation: {path}') from exc
    for i,(owner,title,txt,note) in enumerate(zip(OWNERS,TITLES,content,notes),1):
        if owner not in txt or title not in txt or any(other in txt for other in OWNERS if other!=owner): raise ValueError(f'Slide {i} must belong only to {owner}')
        if 'Notes' not in note or 'Sources' not in note or len(note)<100: raise ValueError(f'Slide {i} lacks speaker notes/sources')
    d=load_bi_data(data)
    for required in (*d['required'],*(str(v) for v in d['totals'])):
        if required not in content[3]: raise ValueError(f'BI or AI snapshot is stale: {required}')
    counts,seg,_=load_erp(data)
    for term in (*(f'{counts[t]:,}' for t in ('Customers','Products','Suppliers','Orders','Inventory')),):
        if term not in content[0]: raise ValueError(f'ERP snapshot is stale: {term}')
    for term in ('New','Regular','VIP','LOYAL10','10% OFF','LC Waikiki','Zara','12-month','5.95M','estimated',*(f'{v:,}' for v in seg)):
        if term not in content[4]: raise ValueError(f'CRM/business content missing: {term}')
    for term in ('4,800,000','450,000','150,000','120,000','60,000','370,000','5,950,000','1,150,000','months 1–2','3–4','5–6','7–8','9–10','11','12'):
        if term not in notes[4]: raise ValueError(f'Business notes missing: {term}')
    if TOTAL!=5950000: raise ValueError('Budget arithmetic mismatch')
    return content,notes


def build(root,check=False):
    root=Path(root); target=root/OUTPUT
    if check:
        validate_exam(target,root/'data'); print('PASS: five slides, five distinct owners, notes, data and budget verified.'); return
    if target.exists():
        try:
            content,_=deck_contents(target)
            if any(o not in txt or t not in txt for o,t,txt in zip(OWNERS,TITLES,content)): raise ValueError('Unexpected presentation')
        except Exception as exc: raise ValueError(f'{OUTPUT} is a different presentation. Back it up and rename it before rebuilding.') from exc
    with tempfile.NamedTemporaryFile(dir=root,suffix='.pptx',delete=False) as f: temp=Path(f.name)
    try:
        assemble(root,temp); validate_exam(temp,root/'data'); os.replace(temp,target)
    finally: temp.unlink(missing_ok=True)
    print(f'BUILT: {target.name} ({EXAM_SLIDES} slides, one per student)')


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--check',action='store_true'); args=parser.parse_args()
    try: build(Path(__file__).resolve().parent,args.check)
    except (OSError,ValueError,BadZipFile,sqlite3.Error) as exc: parser.exit(1,f'ERROR: {exc}\n')

if __name__=='__main__': main()
