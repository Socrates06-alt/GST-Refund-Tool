"""Read GSTR-2B (Excel or JSON). B2B bills with ITC available = Yes go forward; every other detail sheet is read and listed for the CA."""
from python_calamine import CalamineWorkbook as W
import datetime as dt
import json
import re
from ..common import n, pdt

def rows_of(wb,name,start=6):
    try: return [x for x in wb.get_sheet_by_name(name).to_python()[start:] if str(x[0]).strip()]
    except Exception: return []
REVIEW_SHEETS={   # sheet: (first data row index, what it is, where it would go in Statement 1A, question for the CA)
 'B2BA':(7,'Amended purchase invoice from a supplier','Would replace the original invoice in the same row','The original invoice stays in the claim and this amendment is NOT applied. Apply it (replace the original)?'),
 'B2B-CDNR':(6,'Credit/debit note from a supplier','"Type of Document" = Credit Note / Debit Note','Enter this note in the claim? (Earlier the CA said to ignore notes.) Enter makes a Credit/Debit Note row.'),
 'B2B-CDNRA':(7,'Amended credit/debit note from a supplier','"Type of Document" = Credit Note / Debit Note','Enter this amended note? (Earlier the CA said to ignore notes.)'),
 'B2B-DNR':(6,'Debit note from a supplier','"Type of Document" = Debit Note','Enter this debit note in the claim? (Earlier the CA said to ignore notes.)'),
 'B2B-DNRA':(7,'Amended debit note from a supplier','"Type of Document" = Debit Note','Enter this amended note? (Earlier the CA said to ignore notes.)'),
 'ISD':(6,'Credit passed down by an Input Service Distributor','"Type of Inward Supply" = Inward Supplies from ISD','Include this ISD credit? 2B gives no taxable value but the form needs one - type it under Edit.'),
 'ISDA':(7,'Amended ISD credit','"Type of Inward Supply" = Inward Supplies from ISD','Include this amended ISD credit? Type the taxable value under Edit.'),
 'IMPG':(6,'Import of goods from outside India (bill of entry)','No matching choice in "Type of Inward Supply"','Does an import belong in Statement 1A at all? (It may belong only in Annexure-B.)'),
 'IMPGA':(6,'Amended import of goods from outside India','No matching choice in "Type of Inward Supply"','Same as IMPG: does it belong in Statement 1A?'),
 'IMPGSEZ':(6,'Goods bought from an SEZ unit (bill of entry)','"Type of Inward Supply" = Import of Goods from SEZ to DTA, with Port Code','Include in the claim? Enter places it as Import of Goods (SEZ to DTA) with the port code; type the HSN under Edit.'),
 'IMPGSEZA':(6,'Amended goods bought from an SEZ unit','"Type of Inward Supply" = Import of Goods from SEZ to DTA, with Port Code','Include in the claim? Enter places it as Import of Goods (SEZ to DTA) with the port code; type the HSN under Edit.'),
 'ECO':(6,'Purchase through an e-commerce operator','Probably "Inward Supply from Registered Person", GSTIN of the operator','Does this belong in the claim? Enter places it as a purchase from a registered person (the operator\'s GSTIN).'),
 'ECOA':(7,'Amended purchase through an e-commerce operator','Probably "Inward Supply from Registered Person", GSTIN of the operator','Does this belong in the claim? Enter places it as a purchase from a registered person (the operator\'s GSTIN).'),
 'B2B (ITC Reversal)':(6,'Invoice whose credit must be reversed (listed under ITC Reversal)','Not claimable - credit is reversed','Confirm it stays out of Statement 1A. It belongs in the reversal details of Annexure-B.'),
 'B2BA (ITC Reversal)':(7,'Amended invoice listed under ITC Reversal','Not claimable - credit is reversed','Confirm it stays out of Statement 1A (reversal details of Annexure-B).'),
 'B2B(Rejected)':(6,'Invoice whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2BA(Rejected)':(7,'Amended invoice whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2B-CDNR(Rejected)':(6,'Credit/debit note whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2B-CDNRA(Rejected)':(7,'Amended credit/debit note whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'ECO(Rejected)':(6,'E-commerce document whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'ECOA(Rejected)':(7,'Amended e-commerce document whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'ISD(Rejected)':(6,'ISD credit that was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2B (SEZ invoice)':(0,'Invoice from an SEZ unit (2B invoice type: SEZ supplies)','"Type of Inward Supply" = Import of Services (Supplies from SEZ to DTA), IGST only','Supplies from an SEZ are not ordinary purchases from a registered person. Enter as Import of Services (SEZ to DTA)? (Goods from an SEZ come with a bill of entry in the IMPGSEZ sheet.)'),
 'ISDA(Rejected)':(7,'Amended ISD credit that was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
}
JMAP={'b2ba':'B2BA','cdnr':'B2B-CDNR','cdnra':'B2B-CDNRA','dnr':'B2B-DNR','dnra':'B2B-DNRA','b2bdnr':'B2B-DNR','b2bdnra':'B2B-DNRA','isd':'ISD','isda':'ISDA','impg':'IMPG','impga':'IMPGA',
      'impgsez':'IMPGSEZ','impgseza':'IMPGSEZA','eco':'ECO','ecoa':'ECOA'}
def _entry(sheet,**f):
    info=REVIEW_SHEETS.get(sheet,(0,sheet,'','Ask the CA',))
    e=dict(src=sheet,side='Purchase',kind=info[1],one_a=info[2],ask=info[3],stin='',name='',inum='',orig_inum='',idt=None,val=None,iamt=None,camt=None,samt=None,
           cess=None,itc='',port='',period='',doc_type='',raw='',note='',reason='')
    e.update(f); return e
def review_rows(wb,sheet):
    """Read one 2B sheet by its own headers. Returns flagged entries (nothing is placed in Statement 1A from here)."""
    start=REVIEW_SHEETS[sheet][0]; rows=wb.get_sheet_by_name(sheet).to_python(); out=[]
    ncol=max((len(r) for r in rows),default=0)
    lab=['']*ncol
    for r in rows[4:start]:
        for j,c in enumerate(r):
            t=str(c).strip()
            if t: lab[j]=(lab[j]+' '+t).strip()
    low=[l.lower() for l in lab]
    def first(rx,lim=None):
        for j,l in enumerate(low):
            if re.search(rx,l) and (lim is None or j<lim): return j
    def last(rx,lim):
        k=[j for j,l in enumerate(low) if re.search(rx,l) and j<lim]
        return k[-1] if k else None
    cT=first(r'taxable value'); cI=first(r'integrated'); cC=first(r'central'); cS=first(r'state/ut tax'); cX=first(r'cess')
    amb=False; swapped=False
    if cT is not None and cT==cI:     # B2B-DNRA template: the 'Taxable Value' title sits over the four tax columns and 'Tax Amount' over one column -
        t2=first(r'^tax amount$')      # the two titles look swapped, so the single 'Tax Amount' column is read as the taxable value
        if t2 is not None: cT=t2; swapped=True
        else: amb=True
    lim=min([x for x in (cT,cI,cC) if x is not None],default=ncol)
    cG=first(r'gstin of'); cN=first(r'trade/legal name'); rn,rd=(r'invoice\s*number',r'invoice\s*date') if (sheet.startswith('B2B') and 'DNR' not in sheet and 'CDNR' not in sheet) else (r'(document|note|details)\s*number',r'((document|note|details)\s*date|^date$)')
    cNo=last(rn,lim+1); cDt=last(rd,lim+1)
    cRc=first(r'reverse charge'); cO=first(rn); cItc=first(r'itc availability|eligibility of itc'); cP=first(r'port code'); cR=first(r'^reason'); cPer=first(r'period'); cTy=first(r'note type|document type')
    g=lambda r,j: (r[j] if j is not None and j<len(r) else '')
    for r in rows[start:]:
        if not any(str(c).strip() for c in r): continue
        raw='; '.join('%s: %s'%(lab[j] or ('col %d'%j),str(c).strip()) for j,c in enumerate(r) if str(c).strip() and str(c).strip().upper()!='NA')
        e=_entry(sheet,stin=str(g(r,cG)).strip(),name=str(g(r,cN)).strip(),inum=str(g(r,cNo)).strip(),idt=pdt(g(r,cDt)) if str(g(r,cDt)).strip() else None,
                 itc=str(g(r,cItc)).strip(),port=str(g(r,cP)).strip(),period=str(g(r,cPer)).strip(),doc_type=str(g(r,cTy)).strip(),raw=raw,reason=str(g(r,cR)).strip())
        e['rcm']=str(g(r,cRc)).strip().lower()=='yes'
        if cO is not None and cO!=cNo and str(g(r,cO)).strip()!=e['inum']: e['orig_inum']=str(g(r,cO)).strip()
        if sheet in ('ISD','ISDA'): e['note']='The 2B gives no taxable value for ISD credits'
        if swapped: e['note']='Layout inferred: the Taxable Value and Tax Amount titles look swapped in this sheet. Check against Raw values'
        if amb: e['note']='Amounts not read: this sheet\'s headers overlap, see "Raw values"'
        else:
            e['val']=n(g(r,cT)) if cT is not None else None
            e['iamt']=n(g(r,cI)) if cI is not None else None; e['camt']=n(g(r,cC)) if cC is not None else None
            e['samt']=n(g(r,cS)) if cS is not None else None; e['cess']=n(g(r,cX)) if cX is not None else None
        out.append(e)
    return out
_GST=re.compile(r'^[0-9]{2}[A-Z0-9]{10}[0-9A-Z]{3}$')
def _cell(c):
    if isinstance(c,float): return '{:,.2f}'.format(c) if c!=int(c) else str(int(c))
    if isinstance(c,(dt.datetime,dt.date)): return pdt(c).strftime('%d-%m-%Y') if pdt(c) else str(c)
    return str(c).strip()
def unknown_sheet_entries(wb,name):
    """Every row of a 2B sheet this tool does not know, with the sheet's own headings. Nothing is placed in Statement 1A."""
    try: rows=wb.get_sheet_by_name(name).to_python()
    except Exception: return []
    ncol=max((len(r) for r in rows),default=0)
    def is_data(r): return any((isinstance(c,(int,float)) and not isinstance(c,bool)) or _GST.match(str(c).strip().upper()) or re.match(r'^\d{1,2}[/-]\d{1,2}[/-]\d{4}$',str(c).strip()) for c in r)
    start=next((i for i in range(4,len(rows)) if is_data(rows[i])),6)
    lab=['']*ncol
    for r in rows[4:start]:
        for j,c in enumerate(r):
            t=str(c).strip()
            if t and t not in lab[j]: lab[j]=(lab[j]+' '+t).strip()
    heads=[lab[j] or 'Column %d'%(j+1) for j in range(ncol)]
    title=next((str(c).strip() for r in rows[3:4] for c in r if str(c).strip()),'')
    out=[]
    for i,r in enumerate(rows[start:],start+1):
        if not any(str(c).strip() for c in r): continue
        cells=[_cell(r[j]) if j<len(r) else '' for j in range(ncol)]
        e=_entry(name,kind='Sheet this tool does not know%s'%((': '+title) if title else ''),inum='(row %d)'%i,
                 raw='; '.join('%s: %s'%(heads[j],cells[j]) for j in range(ncol) if cells[j]),
                 reason='2B sheet "%s" is not known to this tool - rows shown as they are, CA decision'%name,
                 ask='This sheet is not known to the tool. Does anything here belong in the claim?',one_a='Not placed - sheet not known',action='Not entered: sheet not known to the tool, needs a CA decision')
        e['heads']=heads; e['cells']=cells; out.append(e)
    return out
def unknown_json_entries(key,v):
    leaves=list(_leaves(v,{})); heads=[]
    for x in leaves:
        for k,val in x.items():
            if not isinstance(val,(list,dict)) and k not in heads: heads.append(k)
    out=[]
    for i,x in enumerate(leaves,1):
        cells=[_cell(x.get(k,'')) if not isinstance(x.get(k,''),(list,dict)) else '' for k in heads]
        e=_entry(key.upper(),kind='2B section this tool does not know',inum='(entry %d)'%i,raw='; '.join('%s: %s'%(h,c) for h,c in zip(heads,cells) if c),
                 reason='2B section "%s" is not known to this tool - entries shown as they are, CA decision'%key,
                 ask='This section is not known to the tool. Does anything here belong in the claim?',one_a='Not placed - section not known',action='Not entered: section not known to the tool, needs a CA decision')
        e['heads']=heads; e['cells']=cells; out.append(e)
    return out
def _leaves(x,inh):
    if isinstance(x,list):
        for y in x: yield from _leaves(y,inh)
    elif isinstance(x,dict):
        inh=dict(inh,**{k:v for k,v in x.items() if k in('ctin','trdnm','gstin','supfildt','supprd') and not isinstance(v,(list,dict))})
        kids=[k for k,v in x.items() if isinstance(v,list) and v and isinstance(v[0],dict)]
        if kids:
            for k in kids: yield from _leaves(x[k],inh)
        else: yield dict(inh,**x)
def review_json(sheet,v):
    out=[]
    for x in _leaves(v,{}):
        pick=lambda *ks: next((x[k] for k in ks if x.get(k) not in (None,'')),None)
        d=pick('dt','ntdt','docdt','bedt','boedt','idt'); no=pick('inum','ntnum','docnum','boenum','benum','num')
        out.append(_entry(sheet,stin=str(pick('ctin','gstin','isdgstin') or ''),name=str(pick('trdnm') or ''),inum=str(no or ''),orig_inum=str(pick('oinum','oboenum') or ''),
            idt=pdt(d) if d else None,val=n(pick('txval','assamt')) if pick('txval','assamt') is not None else None,iamt=n(x.get('igst')) if 'igst' in x else None,
            camt=n(x.get('cgst')) if 'cgst' in x else None,samt=n(x.get('sgst')) if 'sgst' in x else None,cess=n(x.get('cess')) if 'cess' in x else None,
            itc=('Yes' if str(pick('itcavl','itcelg') or '').upper() in('Y','YES') else ('No' if pick('itcavl','itcelg') else '')),port=str(pick('portcode','pcode') or ''),
            period=str(pick('supprd') or ''),doc_type=str(pick('typ','ntty','doctyp') or ''),raw='; '.join('%s: %s'%(k,v) for k,v in x.items() if not isinstance(v,(list,dict)))))
    return out
def read_2b_xlsx(path):
    wb=W.from_path(path); inward=[]; excluded=[]
    def add(src,x,stin,inum,idt,rcm,val,ig,cg,sg,itc,typ=None):
        r=dict(src=src,stin=stin,inum=inum,idt=idt,rcm=rcm,val=val,iamt=ig,camt=cg,samt=sg,itc=itc,typ=typ)
        if src=='B2B': r['name']=str(x[1]).strip(); r['cess']=n(x[12]) if len(x)>12 else 0.0
        if str(itc).strip().lower()=='yes' and src=='B2B' and 'sez' in str(typ or '').lower():   # SEZ supplies: a CA decision, not an ordinary purchase
            excluded.append(_entry('B2B (SEZ invoice)',stin=stin,name=str(x[1]).strip(),inum=inum,idt=idt,rcm=rcm,val=val,iamt=ig,camt=cg,samt=sg,
                                   cess=n(x[12]) if len(x)>12 else 0.0,itc='Yes',doc_type=str(typ),raw='Invoice type: %s'%typ))
        elif str(itc).strip().lower()=='yes': inward.append(r)
        else:
            ex=dict(r,reason='2B says ITC availability = %s'%itc,itc=str(itc).strip())
            if src=='B2B':   # show the name, cess and the 2B's own reason for the CA
                ex['name']=str(x[1]).strip(); ex['cess']=n(x[12]) if len(x)>12 else None
                if len(x)>16 and str(x[16]).strip(): ex['note']='Reason in 2B: %s'%str(x[16]).strip()
            excluded.append(ex)
    for x in rows_of(wb,'B2B'):
        add('B2B',x,str(x[0]).strip(),str(x[2]).strip(),pdt(x[4]),str(x[7]).strip().lower()=='yes',n(x[8]),n(x[9]),n(x[10]),n(x[11]),x[15],typ=str(x[3]).strip())
    for x in rows_of(wb,'B2B-CDNR',start=6):   # credit/debit notes become their own rows (the form has a document type for them)
        ty=str(x[3]).strip().lower()
        if str(x[0]).strip() and ty in ('credit note','debit note'):
            if str(x[22]).strip().lower()=='yes':   # entered only if the notes switch is on; flagged for the CA either way (see review rows below)
                add('CDNR',x,str(x[0]).strip(),str(x[2]).strip(),pdt(x[5]),str(x[8]).strip().lower()=='yes',n(x[9]),n(x[10]),n(x[11]),n(x[12]),x[22])
                inward[-1]['dtype']='Credit Note' if ty=='credit note' else 'Debit Note'
    handled={'Read me','ITC Available','ITC not available','ITC Reversal','ITC Rejected','B2B','B2BA'}|set(REVIEW_SHEETS)
    for name in REVIEW_SHEETS:
        if name in wb.sheet_names: excluded+=review_rows(wb,name)
    for name in wb.sheet_names:
        if name in handled: continue
        excluded+=unknown_sheet_entries(wb,name)
    return inward,excluded
def read_2b_json(path):
    """GSTR-2B JSON from the portal (data.docdata.b2b / cdnr / b2ba / isd / impg / impgsez)."""
    j=json.load(open(path)); dd=(j.get('data') or j).get('docdata') or {}
    inward=[]; excluded=[]
    def put(src,stin,x,rcm,typ=None):
        tx=x.get('txval'); ig=x.get('igst'); cg=x.get('cgst'); sg=x.get('sgst')
        if tx is None and x.get('items'):
            tx=sum(i.get('txval',0) for i in x['items']); ig=sum(i.get('igst',0) for i in x['items']); cg=sum(i.get('cgst',0) for i in x['items']); sg=sum(i.get('sgst',0) for i in x['items'])
        r=dict(src=src,stin=stin,inum=str(x.get('inum') or x.get('ntnum')).strip(),idt=pdt(x.get('dt')),rcm=str(x.get('rev','N')).upper()=='Y',
               val=n(tx),iamt=n(ig),camt=n(cg),samt=n(sg),itc=('Yes' if str(x.get('itcavl','Y')).upper()=='Y' else 'No'),typ=typ)
        r['cess']=n(x.get('cess')); return r
    def sink(r,note=None):
        if note: r['dtype']=note
        if r['itc']=='Yes': inward.append(r)
        elif not note: excluded.append(dict(r,reason='2B says ITC availability = No'))
    for b in dd.get('b2b',[]):
        for x in b.get('inv',[]):
            r=put('B2B',b['ctin'],x,None,typ=x.get('inv_typ') or x.get('typ')); r['name']=str(b.get('trdnm','')).strip()
            if r['itc']=='Yes' and str(r['typ'] or '').upper().startswith('SEZ'):
                excluded.append(_entry('B2B (SEZ invoice)',stin=r['stin'],name=r['name'],inum=r['inum'],idt=r['idt'],rcm=r['rcm'],val=r['val'],iamt=r['iamt'],
                                       camt=r['camt'],samt=r['samt'],cess=r['cess'],itc='Yes',doc_type=str(r['typ']),raw='Invoice type: %s'%r['typ']))
            else: sink(r)
    for b in dd.get('cdnr',[]):
        for x in b.get('nt',[]):
            t=str(x.get('typ') or x.get('ntty') or 'C').upper()
            sink(put('CDNR',b['ctin'],x,None),'Credit Note' if t.startswith('C') else 'Debit Note')
    for key,v in dd.items():
        if key=='b2b' or not v: continue
        sheet=JMAP.get(key.lower())
        if sheet: excluded+=review_json(sheet,v)
        else: excluded+=unknown_json_entries(key,v)
    return inward,excluded
def read_2b(path):
    return read_2b_json(path) if path.lower().endswith('.json') else read_2b_xlsx(path)
MONTHS=['January','February','March','April','May','June','July','August','September','October','November','December']
def detect_2b(path):
    wb=W.from_path(path); g=p=fy=None
    for x in wb.get_sheet_by_name('Read me').to_python()[:12]:
        k=str(x[0]).strip(); v=next((str(c).strip() for c in x[1:] if str(c).strip()),'')
        if k=='GSTIN': g=v
        if k=='Tax Period': p=v
        if k=='Financial Year': fy=v
    m=MONTHS.index(p)+1; y=int(fy[:4])+(1 if m<=3 else 0)
    return g,'%02d%d'%(m,y)
def norm_exc(e):
    d=_entry(e.get('src',''),**{k:v for k,v in e.items() if k!='src'})
    if d.get('kind')==d['src'] or not d.get('kind'): d['kind']=d['src']
    d.setdefault('action','Not entered: needs a CA decision')
    for k,a in (('val','val'),('iamt','iamt'),('camt','camt'),('samt','samt')): pass
    if not d['reason'] and e.get('reason'): d['reason']=e['reason']
    return d
