from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.dml import MSO_THEME_COLOR
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'EXAM_PRESENTATION.pptx'
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank = prs.slide_layouts[6]

NAVY = RGBColor(23, 42, 72)
NAVY2 = RGBColor(34, 58, 93)
ORANGE = RGBColor(229, 118, 39)
GOLD = RGBColor(241, 177, 89)
WHITE = RGBColor(255,255,255)
INK = RGBColor(29, 43, 63)
MUTED = RGBColor(104, 118, 138)
PALE = RGBColor(243, 246, 250)
LINE = RGBColor(222, 228, 237)
GREEN = RGBColor(37, 132, 87)


def rect(slide, x,y,w,h, fill, radius=True, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                                   Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid(); shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line or fill
    if radius:
        try: shape.adjustments[0] = 0.12
        except Exception: pass
    return shape


def text(slide, x,y,w,h, value, size=12, color=INK, bold=False, font='Aptos', align=None,
         valign=MSO_ANCHOR.TOP, margin=0.03, italic=False):
    box=slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf=box.text_frame; tf.clear(); tf.word_wrap=True
    tf.margin_left=Inches(margin); tf.margin_right=Inches(margin)
    tf.margin_top=Inches(margin); tf.margin_bottom=Inches(margin)
    tf.vertical_anchor=valign
    p=tf.paragraphs[0]
    if align is not None: p.alignment=align
    run=p.add_run(); run.text=value
    run.font.name=font; run.font.size=Pt(size); run.font.bold=bold; run.font.italic=italic
    run.font.color.rgb=color
    return box


def add_bg(slide, title, kicker='QAZAQ REPUBLIC  /  BUSINESS INFORMATION SYSTEM'):
    bg=slide.background.fill; bg.solid(); bg.fore_color.rgb=PALE
    rect(slide,0,0,13.333,0.13,ORANGE,False)
    text(slide,0.55,0.28,12.2,0.24,kicker,8,MUTED,True)
    text(slide,0.55,0.61,12.2,0.52,title,25,NAVY,True)


def bullet(slide, x,y,w, title, desc, accent=ORANGE):
    rect(slide,x,y+0.04,0.08,0.55,accent,False)
    text(slide,x+0.18,y,w-0.18,0.24,title,12,NAVY,True)
    text(slide,x+0.18,y+0.25,w-0.18,0.45,desc,9.3,MUTED)

# Slide 1 — company and problems
s=prs.slides.add_slide(blank); add_bg(s,'A connected operating system for a growing apparel retailer')
rect(s,0.55,1.37,4.15,5.45,NAVY)
text(s,0.86,1.72,3.5,0.28,'THE BUSINESS',10,GOLD,True)
text(s,0.86,2.10,3.42,0.88,'QAZAQ\nREPUBLIC',27,WHITE,True)
text(s,0.86,3.18,3.45,0.70,'Apparel retail model with online sales and a multi-store stock network.',13,RGBColor(220,228,239))
# metric chips
for i,(num,label) in enumerate([('12','stores'),('8','cities'),('20','products in catalogue')]):
    xx=0.86+i*1.10
    rect(s,xx,4.22,0.98,0.80,NAVY2)
    text(s,xx+0.08,4.31,0.82,0.28,num,19,WHITE,True,align=PP_ALIGN.CENTER)
    text(s,xx+0.05,4.66,0.88,0.23,label,8,RGBColor(207,218,234),False,align=PP_ALIGN.CENTER)
text(s,0.86,5.42,3.45,0.25,'THE SYSTEM CONNECTS',9,GOLD,True)
text(s,0.86,5.80,3.48,0.72,'ERP  •  Supply chain  •  CRM\nE-commerce  •  BI  •  AI',13,WHITE,True)
text(s,0.86,6.57,3.45,0.18,'Synthetic demo data · not verified company KPIs',7.5,RGBColor(198,208,224),False,italic=True)

text(s,5.05,1.45,7.6,0.28,'THREE BUSINESS PROBLEMS IDENTIFIED IN THE DEMO DATA',10,ORANGE,True)
# 3 problem rows
bullet(s,5.05,1.92,7.55,'01  ONLINE GROWTH','Online revenue share is 17%, below the project’s 20% target. The customer portal provides a direct online buying journey.')
bullet(s,5.05,2.92,7.55,'02  FULFILMENT VISIBILITY','Average time from online order creation to shipment is 8.61 hours. A shared order-status workflow makes hand-offs visible.',GOLD)
bullet(s,5.05,3.92,7.55,'03  STOCK AND RETENTION','4.5% of store–variant inventory rows are at zero stock, while the repeat-customer rate is 8.3%. Reorder alerts and CRM campaigns target both issues.',GREEN)
rect(s,5.05,5.08,7.65,1.18,WHITE,True,LINE)
text(s,5.35,5.28,7.05,0.22,'ONE SHARED DATA FLOW',9,MUTED,True)
steps=[('CUSTOMER','Cart + payment'),('STORE','Pack + ship'),('SUPPLY','Reorder + receive'),('MANAGER','BI + forecast')]
for i,(a,b) in enumerate(steps):
    x=5.32+i*1.82
    rect(s,x,5.67,1.55,0.42,PALE,True,LINE)
    text(s,x+0.05,5.70,1.45,0.16,a,8,NAVY,True,align=PP_ALIGN.CENTER)
    text(s,x+0.05,5.86,1.45,0.15,b,7,MUTED,False,align=PP_ALIGN.CENTER)
    if i<3: text(s,x+1.58,5.78,0.20,0.18,'›',16,ORANGE,True,align=PP_ALIGN.CENTER)
text(s,5.06,6.58,7.5,0.18,'Historical online/repeat KPIs: 01 Dec 2025–01 Dec 2026; stockout is a current snapshot. All data are simulated.',7.5,MUTED,False,italic=True)

# Slide 2 — competitors
s=prs.slides.add_slide(blank); add_bg(s,'Apparel retailers: customer-facing strengths and our internal focus')
# cards
cards=[
    (0.55,'LC WAIKIKI KAZAKHSTAN','Direct apparel retail · online + stores',[
        'Local online catalogue across apparel categories with customer support and store information.',
        'The Kazakhstan site exposes order-status and returns help for online customers.',
        'Public pages confirm a customer-facing digital journey, not the retailer’s internal ERP design.'
    ],'[1]'),
    (4.73,'ZARA KAZAKHSTAN','Direct apparel retail · online + stores',[
        'Online purchase flow supports registered and guest customers.',
        'Store locator and item-availability lookup connect online browsing with physical stores.',
        'Public help describes a 30-day return window and store or courier return routes.'
    ],'[2]')]
for x,name,sub,items,source in cards:
    rect(s,x,1.48,3.92,3.65,WHITE,True,LINE)
    text(s,x+0.25,1.75,3.4,0.25,name,14,NAVY,True)
    text(s,x+0.25,2.08,3.4,0.24,sub,9,ORANGE,True)
    yy=2.55
    for item in items:
        text(s,x+0.26,yy,3.37,0.59,'• '+item,9.2,INK)
        yy+=0.79
    text(s,x+0.26,4.86,3.35,0.16,'Official seller/customer documentation '+source,7,MUTED,False,italic=True)
rect(s,8.92,1.48,3.86,3.65,NAVY,True)
text(s,9.22,1.78,3.25,0.25,'OUR DIFFERENTIATOR',10,GOLD,True)
text(s,9.22,2.20,3.25,0.64,'A single internal data flow',20,WHITE,True)
text(s,9.22,3.02,3.18,1.42,'The prototype connects Qazaq Republic’s own customer orders, size/colour stock across stores, supplier purchase orders, VIP promotions and a four-week demand forecast in one database.',11,RGBColor(224,231,241))
rect(s,0.55,5.42,12.23,0.95,RGBColor(232,238,246),True,LINE)
text(s,0.84,5.63,2.03,0.22,'OUR FOCUS',9,NAVY,True)
text(s,2.78,5.60,9.55,0.49,'The prototype links Qazaq Republic customer accounts, orders, size/colour stock by store, supplier purchase orders, CRM promotions and an SQLite-backed four-week forecast. This is an academic internal workflow, not a claim that competitors lack similar systems.',10,INK)
text(s,0.58,6.65,12.0,0.18,'Sources: official LC Waikiki Kazakhstan and Zara Kazakhstan sites/help pages. Feature comparison is limited to publicly visible customer-facing functions.',7.5,MUTED,False,italic=True)

# Slide 3 — rollout and costs
s=prs.slides.add_slide(blank); add_bg(s,'12-month one-store pilot, operating plan and staff training')
# timeline quarters
quarters=[
    ('Q1 · MONTHS 1–3','Discover + prepare','Employee interviews\nProcess maps\nClean master data\nAgree KPIs'),
    ('Q2 · MONTHS 4–6','Build core system','ERP + shared database\nOnline catalogue + cart\nTest checkout\nStore workflow'),
    ('Q3 · MONTHS 7–9','Connect operations','Suppliers + purchase orders\nCRM + VIP promotion\nBI dashboard + AI forecast'),
    ('Q4 · MONTHS 10–12','Evaluate + hand over','Security and UAT\nPilot in one store\nMeasure outcomes\nPlan next phase')]
for i,(q,h,body) in enumerate(quarters):
    x=0.55+i*3.12
    rect(s,x,1.44,2.82,1.60,WHITE,True,LINE)
    text(s,x+0.18,1.63,2.45,0.18,q,8,ORANGE,True)
    text(s,x+0.18,1.91,2.45,0.28,h,13,NAVY,True)
    text(s,x+0.18,2.30,2.46,0.63,body,8.4,MUTED)
# costs left
rect(s,0.55,3.34,7.18,3.18,WHITE,True,LINE)
text(s,0.84,3.57,6.55,0.25,'ILLUSTRATIVE ONE-STORE PILOT BUDGET',10,NAVY,True)
text(s,0.84,3.93,2.50,0.46,'1,150,000 ₸',24,ORANGE,True)
text(s,3.12,4.03,4.25,0.22,'12-month planning envelope',10,MUTED,True)
costs=[('Cloud hosting + backups',360000),('Domain, TLS + monitoring',90000),('Barcode/device setup',220000),('Data migration + UAT',180000),('Staff training + change',150000),('Contingency',150000)]
for i,(label,val) in enumerate(costs):
    col=0 if i<3 else 1; row=i if i<3 else i-3
    x=0.88+col*3.35; y=4.78+row*0.52
    text(s,x,y,2.55,0.24,label,8.2,INK)
    text(s,x+2.42,y,0.75,0.24,f'{val//1000}k',8.4,NAVY,True,align=PP_ALIGN.RIGHT)
# training right
rect(s,7.98,3.34,4.80,3.18,NAVY,True)
text(s,8.28,3.59,4.16,0.24,'STAFF TRAINING + CHANGE',10,GOLD,True)
for i,(role,desc) in enumerate([
    ('Store teams','Orders, picking, packing, stock receipt'),
    ('Customer service','Accounts, order tracking, returns, CRM'),
    ('Managers','KPIs, forecast interpretation, procurement'),
    ('System owner','User access, audit log, backup and support')]):
    yy=4.06+i*0.48
    text(s,8.29,yy,1.32,0.20,role,8.8,WHITE,True)
    text(s,9.65,yy,2.75,0.32,desc,8.2,RGBColor(218,227,239))
rect(s,8.28,6.04,4.16,0.28,NAVY2,True)
text(s,8.38,6.08,3.96,0.15,'Year-2 recurring allowance: 450,000 ₸ / year',8,GOLD,True,align=PP_ALIGN.CENTER)
text(s,0.58,6.72,12.1,0.20,'Planning assumptions only, not supplier quotations; excludes paid software-development labour and VAT. No ROI or payback is claimed.',7.5,MUTED,False,italic=True)

prs.core_properties.title = 'Qazaq Republic Business Information System — Final Exam'
prs.core_properties.subject = 'Three-slide company, direct apparel competitor and one-store pilot plan'
prs.core_properties.author = 'Qazaq Republic project team'
prs.core_properties.keywords = 'ERP, CRM, supply chain, e-commerce, BI, AI'
prs.save(OUT)
print(OUT)
