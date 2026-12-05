"""Statement 1A builder, old utility format v2.0 (version 0.3).
Read GSTR-2B (Excel) + GSTR-1 (JSON), any number of months -> populate -> check -> upload JSON + review list.
Usage: python3 gst1a.py GSTIN FROM_FP TO_FP OUT.json --2b f1.xlsx [f2.xlsx ...] --gstr1 g1.json [g2.json ...] [--include-notes]
"""
import os, re, sys, json, csv, datetime as dt, collections
from python_calamine import CalamineWorkbook as W
GST=re.compile(r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}[Z1-9A-J]{1}[0-9A-Z]{1}$')
INV=re.compile(r'^[a-zA-Z0-9\/-]{1,16}$')
T_REG,T_RCM,T_ISD='Inward Supply from Registered Person','Inward supplies liable to reverse charge','Inward Supplies from ISD'
DOC='Invoice/Bill of Entry'
def pdt(s):
    s=str(s).strip()
    for f in ('%d/%m/%Y','%d-%m-%Y','%d-%b-%Y','%d-%b-%y','%Y-%m-%d'):
        try: return dt.datetime.strptime(s,f).date()
        except: pass
def n(v):
    try: return round(float(v),2)
    except: return 0.0
def norm(s): return re.sub(r'[^A-Z0-9]','',str(s).upper())
def eom(y,m): return (dt.date(y+(m==12),m%12+1,1)-dt.timedelta(days=1))
def rows_of(wb,name,start=6):
    try: return [x for x in wb.get_sheet_by_name(name).to_python()[start:] if str(x[0]).strip()]
    except Exception: return []
# ---------- readers ----------

# ---------- sheets that are read in full and flagged for the CA ----------
REVIEW_SHEETS={   # sheet: (first data row index, what it is, where it would go in Statement 1A, question for the CA)
 'B2BA':(7,'Amended purchase invoice from a supplier','Would replace the original invoice in the same row','The original invoice stays in the claim and this amendment is NOT applied. Apply it (replace the original)?'),
 'B2B-CDNR':(6,'Credit/debit note from a supplier','"Type of Document" = Credit Note / Debit Note','CA said ignore notes. Still right for this note?'),
 'B2B-CDNRA':(7,'Amended credit/debit note from a supplier','"Type of Document" = Credit Note / Debit Note','CA said ignore notes. Still right for this amendment?'),
 'B2B-DNR':(6,'Debit note from a supplier','"Type of Document" = Debit Note','CA said ignore notes. Still right for this debit note?'),
 'B2B-DNRA':(7,'Amended debit note from a supplier','"Type of Document" = Debit Note','CA said ignore notes. Still right for this amendment?'),
 'ISD':(6,'Credit passed down by an Input Service Distributor','"Type of Inward Supply" = Inward Supplies from ISD','The 2B gives no taxable value but the form needs one. Include? If yes, what taxable value to enter?'),
 'ISDA':(7,'Amended ISD credit','"Type of Inward Supply" = Inward Supplies from ISD','Same as ISD: include? what taxable value?'),
 'IMPG':(6,'Import of goods from outside India (bill of entry)','No matching choice in "Type of Inward Supply"','Does an import belong in Statement 1A at all? (It may belong only in Annexure-B.)'),
 'IMPGA':(6,'Amended import of goods from outside India','No matching choice in "Type of Inward Supply"','Same as IMPG: does it belong in Statement 1A?'),
 'IMPGSEZ':(6,'Goods bought from an SEZ unit (bill of entry)','"Type of Inward Supply" = Import of Goods from SEZ to DTA, with Port Code','Include in the claim? If yes, the tool can place it.'),
 'IMPGSEZA':(6,'Amended goods bought from an SEZ unit','"Type of Inward Supply" = Import of Goods from SEZ to DTA, with Port Code','Include in the claim? If yes, the tool can place it.'),
 'ECO':(6,'Purchase through an e-commerce operator','Probably "Inward Supply from Registered Person", GSTIN of the operator','Does this belong in the claim?'),
 'ECOA':(7,'Amended purchase through an e-commerce operator','Probably "Inward Supply from Registered Person", GSTIN of the operator','Does this belong in the claim?'),
 'B2B (ITC Reversal)':(6,'Invoice whose credit must be reversed (listed under ITC Reversal)','Not claimable - credit is reversed','Confirm it stays out of Statement 1A. It belongs in the reversal details of Annexure-B.'),
 'B2BA (ITC Reversal)':(7,'Amended invoice listed under ITC Reversal','Not claimable - credit is reversed','Confirm it stays out of Statement 1A (reversal details of Annexure-B).'),
 'B2B(Rejected)':(6,'Invoice whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2BA(Rejected)':(7,'Amended invoice whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2B-CDNR(Rejected)':(6,'Credit/debit note whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'B2B-CDNRA(Rejected)':(7,'Amended credit/debit note whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'ECO(Rejected)':(6,'E-commerce document whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'ECOA(Rejected)':(7,'Amended e-commerce document whose credit was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
 'ISD(Rejected)':(6,'ISD credit that was rejected','Not claimable - credit rejected','Confirm it stays out of Statement 1A.'),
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
    cO=first(rn); cItc=first(r'itc availability|eligibility of itc'); cP=first(r'port code'); cR=first(r'^reason'); cPer=first(r'period'); cTy=first(r'note type|document type')
    g=lambda r,j: (r[j] if j is not None and j<len(r) else '')
    for r in rows[start:]:
        if not any(str(c).strip() for c in r): continue
        raw='; '.join('%s: %s'%(lab[j] or ('col %d'%j),str(c).strip()) for j,c in enumerate(r) if str(c).strip() and str(c).strip().upper()!='NA')
        e=_entry(sheet,stin=str(g(r,cG)).strip(),name=str(g(r,cN)).strip(),inum=str(g(r,cNo)).strip(),idt=pdt(g(r,cDt)) if str(g(r,cDt)).strip() else None,
                 itc=str(g(r,cItc)).strip(),port=str(g(r,cP)).strip(),period=str(g(r,cPer)).strip(),doc_type=str(g(r,cTy)).strip(),raw=raw,reason=str(g(r,cR)).strip())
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

# ---------- sheets / sections this tool has never seen: shown as plain rows for the CA ----------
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
        if str(itc).strip().lower()=='yes': inward.append(r)
        else:
            ex=dict(r,reason='2B says ITC availability = %s'%itc,itc=str(itc).strip())
            if src=='B2B':   # show the name, cess and the 2B's own reason for the CA
                ex['name']=str(x[1]).strip(); ex['cess']=n(x[12]) if len(x)>12 else None
                if len(x)>16 and str(x[16]).strip(): ex['note']='Reason in 2B: %s'%str(x[16]).strip()
            excluded.append(ex)
    for x in rows_of(wb,'B2B'):
        add('B2B',x,str(x[0]).strip(),str(x[2]).strip(),pdt(x[4]),str(x[7]).strip().lower()=='yes',n(x[8]),n(x[9]),n(x[10]),n(x[11]),x[15])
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
def read_gstr1_json(path):
    j=json.load(open(path)); out=[]; excluded=[]
    def tot(itms):
        t=g=c=s=0.0
        for it in itms:
            d=it['itm_det']; t+=d.get('txval',0); g+=d.get('iamt',0); c+=d.get('camt',0); s+=d.get('samt',0)
        return round(t,2),round(g,2),round(c,2),round(s,2)
    for b in j.get('b2b',[]):
        for i in b['inv']:
            t,g,c,s=tot(i['itms']); out.append(dict(ostype='B2B',ctin=b.get('ctin'),oinum=str(i['inum']).strip(),idt=pdt(i['idt']),oval=t,oiamt=g,ocamt=c,osamt=s))
    for b in j.get('b2cl',[]):
        for i in b['inv']:
            t,g,c,s=tot(i['itms']); out.append(dict(ostype='B2C-Large',oinum=str(i['inum']).strip(),idt=pdt(i['idt']),oval=t,oiamt=g,ocamt=c,osamt=s))
    for sec,kind in (('b2ba','B2B'),('b2cla','B2C-Large')):   # amended invoices: the original stays in the claim, the amendment is flagged for the CA (not applied)
        for b in j.get(sec,[]):
            for i in b['inv']:
                tv,g,c,s=tot(i['itms'])
                excluded.append(dict(src='GSTR-1 '+sec,side='Sales',stin=b.get('ctin') or '',inum=str(i['inum']).strip(),orig_inum=str(i.get('oinum','')).strip(),idt=pdt(i['idt']),
                    val=tv,iamt=g,camt=c,samt=s,cess=None,itc='',port='',period='',doc_type='',raw='',note='',
                    kind='Amended %s sales invoice'%kind,one_a='Would replace the original invoice in the same row',
                    ask='The original invoice stays in the claim and this amendment is NOT applied. Apply it (replace the original)?',
                    action='Not entered: the original invoice stays in the claim; this amendment is not applied',
                    reason='GSTR-1 amendment of invoice %s - not applied, CA decision'%(str(i.get('oinum','')).strip() or '?')))
    for b in j.get('cdnr',[]):
        for nt in b['nt']:
            t,g,c,s=tot(nt['itms']); out.append(dict(ostype='B2B',ctin=b.get('ctin'),oinum=str(nt['nt_num']).strip(),idt=pdt(nt['nt_dt']),oval=t,oiamt=g,ocamt=c,osamt=s,dtype='Credit Note' if nt.get('ntty')=='C' else 'Debit Note'))
    # held for the CA (could go in 1A if the CA agrees) vs not entered (Statement 1A has no option for it)
    for sec,label,held in (('cdnur','credit/debit notes to unregistered buyers',1),('cdnra','amended credit/debit notes',1),('b2csa','amended B2C-Small summary',1),
                           ('exp','exports',0),('expa','amended exports',0),('nil','nil-rated / exempt supplies',0),('at','advances received',0),('txpd','advances adjusted',0)):
        if j.get(sec):
            excluded.append(dict(src='GSTR-1 '+sec,inum='(section)',idt=None,val=0,iamt=0,camt=0,samt=0,
                action='Held for the CA: could go in Statement 1A if the CA agrees' if held else 'Not entered: Statement 1A has no option for this',
                reason=('GSTR-1 has %s - held for the CA, the tool does not enter it yet'%label) if held else ('GSTR-1 has %s - Statement 1A has no option for this'%label)))
    if j.get('b2cs'):
        excluded.append(dict(src='GSTR-1 B2CS',inum='(summary)',idt=None,val=round(sum(x.get('txval',0) for x in j['b2cs']),2),iamt=0,camt=0,samt=0,action='Held for the CA: could go in Statement 1A as B2C-Small if the CA agrees',reason='B2C small is only a summary in GSTR-1 (no invoice numbers) - CA decision'))
    return out,excluded,j.get('gstin'),j.get('fp')

def _d(x):
    if isinstance(x,(dt.datetime,)): return x.date()
    if isinstance(x,dt.date): return x
    return pdt(x)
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
            r=put('B2B',b['ctin'],x,None); r['name']=str(b.get('trdnm','')).strip(); sink(r)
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
OTHER_G1={'b2cs':('small B2C summary',1),'b2csa':('amended small B2C summary',1),'cdnur':('notes to unregistered buyers',1),'cdnra':('amended notes',1),'b2ba':('amended B2B invoices - not applied from Excel',1),'b2cla':('amended B2C-Large invoices - not applied from Excel',1),
 'exp':('exports',0),'expa':('amended exports',0),'nil':('nil-rated / exempt',0),'at':('advances received',0),'txpd':('advances adjusted',0)}
def read_gstr1_xlsx(path,own_state=None):
    """GSTR-1 Excel (sheets b2b, b2cl, cdnr). Uses tax-amount columns if present, otherwise computes them from rate and place of supply."""
    wb=W.from_path(path); out=[]; excluded=[]; warn=[]
    def find(hdr,*keys):
        for i,h in enumerate(hdr):
            hl=str(h).lower()
            if any(k in hl for k in keys): return i
    for sh in wb.sheet_names:
        low=sh.lower().strip()
        kind={'b2b':'B2B','b2cl':'B2C-Large','cdnr':'NOTE'}.get(low)
        if not kind:
            o=OTHER_G1.get(low)
            if o:   # a GSTR-1 sheet this tool does not turn into rows: count its data rows and flag it
                rws=wb.get_sheet_by_name(sh).to_python()
                cnt=sum(1 for r in rws[4:] if any(isinstance(c,(int,float)) and not isinstance(c,bool) for c in r) and not str(r[0]).strip().lower().startswith('total'))
                if cnt: excluded.append(dict(src='GSTR-1 '+low,inum='(%d row(s) in sheet)'%cnt,idt=None,val=0,iamt=0,camt=0,samt=0,
                    action=('Not entered: the original invoice stays in the claim; this amendment is not applied' if low in ('b2ba','b2cla') else 'Held for the CA: could go in Statement 1A if the CA agrees' if o[1] else 'Not entered: Statement 1A has no option for this'),
                    reason='GSTR-1 Excel sheet "%s" (%s) - %s'%(sh,o[0],'held for the CA' if o[1] else 'Statement 1A has no option for this')))
            continue
        rows=wb.get_sheet_by_name(sh).to_python()
        hi=next((i for i,r in enumerate(rows[:15]) if any(('invoice number' in str(c).lower() or 'note number' in str(c).lower() or 'note/refund voucher number' in str(c).lower()) for c in r)),None)
        if hi is None: continue
        h=rows[hi]
        c_no=find(h,'invoice number','note/refund voucher number','note number'); c_dt=find(h,'invoice date','note/refund voucher date','note date')
        c_tx=find(h,'taxable value'); c_ig=find(h,'integrated tax'); c_cg=find(h,'central tax'); c_sg=find(h,'state/ut tax','state tax','state/union'); c_rt=find(h,'rate')
        c_pos=find(h,'place of supply'); c_ty=find(h,'document type','note type')
        inv={}
        for r in rows[hi+1:]:
            if not str(r[c_no]).strip() or str(r[c_no]).strip().lower().startswith('total'): continue
            key=str(r[c_no]).strip(); d=_d(r[c_dt]); tx=n(r[c_tx]) if c_tx is not None else 0
            if c_ig is not None or c_cg is not None:
                ig=n(r[c_ig]) if c_ig is not None else 0; cg=n(r[c_cg]) if c_cg is not None else 0; sg=n(r[c_sg]) if c_sg is not None else cg
            else:
                rate=n(r[c_rt]) if c_rt is not None else 0; pos=str(r[c_pos]).strip()[:2] if c_pos is not None else ''
                tax=round(tx*rate/100,2)
                if own_state and pos and pos!=own_state: ig,cg,sg=tax,0,0
                else: ig,cg,sg=0,round(tax/2,2),round(tax/2,2)
                warn.append(sh)
            e=inv.setdefault(key,dict(ostype=kind if kind!='NOTE' else 'B2B',oinum=key,idt=d,oval=0,oiamt=0,ocamt=0,osamt=0))
            if kind=='NOTE': e['dtype']='Debit Note' if (c_ty is not None and str(r[c_ty]).strip().upper().startswith('D')) else 'Credit Note'
            e['oval']=round(e['oval']+tx,2); e['oiamt']=round(e['oiamt']+ig,2); e['ocamt']=round(e['ocamt']+cg,2); e['osamt']=round(e['osamt']+sg,2)
        out+=list(inv.values())
    if warn: excluded.append(dict(src='GSTR-1 Excel',inum='(tax amounts)',idt=None,val=0,iamt=0,camt=0,samt=0,
        reason='Excel has no tax-amount columns; tax was calculated from rate and place of supply - compare with GSTR-1 JSON'))
    return out,excluded
def read_gstr1(path,own_state=None):
    if path.lower().endswith('.json'): return read_gstr1_json(path)
    o,e=read_gstr1_xlsx(path,own_state)
    from collections import Counter
    c=Counter('%02d%d'%(r['idt'].month,r['idt'].year) for r in o if r['idt'])
    return o,e,None,(c.most_common(1)[0][0] if c else None)
def classify(path):
    """Look inside a file: returns ('2B'|'1', gstin, period)."""
    if path.lower().endswith('.json'):
        j=json.load(open(path))
        if 'docdata' in (j.get('data') or {}) or 'docdata' in j:
            d=j.get('data') or j; return '2B',d.get('gstin'),d.get('rtnprd')
        return '1',j.get('gstin'),j.get('fp')
    wb=W.from_path(path)
    if 'Read me' in wb.sheet_names: g,p=detect_2b(path); return '2B',g,p
    o,e,g,fp=read_gstr1(path); return '1',g,fp
# ---------- checks ----------
def check_header(gstin,f,t):
    e=[]
    if not GST.match(gstin): e.append('Your GSTIN is not valid')
    for k,v in (('From',f),('To',t)):
        if not re.match(r'^(0[1-9]|1[0-2])20\d\d$',v): e.append('%s period must be mmyyyy'%k)
    if not e:
        if (int(f[2:]),int(f[:2]))>(int(t[2:]),int(t[:2])): e.append('From period is after To period')
        if (int(f[2:]),int(f[:2]))<(2017,7): e.append('From period before Jul 2017')
    return e
def check_in(rows,gstin,to_fp):
    errs=[]; seen=collections.defaultdict(list); end=eom(int(to_fp[2:]),int(to_fp[:2]))
    for r in rows:
        e=[]
        if not GST.match(r['stin']): e.append('Supplier GSTIN invalid')
        if r['stin']==gstin: e.append('Supplier GSTIN is your own GSTIN')
        if not INV.match(r['inum']): e.append('Invoice number must be 1-16 letters, digits, / or -')
        elif not re.sub(r'[^1-9A-Za-z]','',r['inum']): e.append('Invoice number has only zeros/symbols')
        if r['idt'] is None: e.append('Invoice date missing or not a real date')
        else:
            if r['idt']>end: e.append('Invoice date is after To period')
            if r['idt']>dt.date.today(): e.append('Invoice date is in the future')
            if r['idt']<dt.date(2017,7,1): e.append('Invoice date before Jul 2017')
        if r['iamt'] and (r['camt'] or r['samt']): e.append('Both IGST and CGST/SGST filled')
        if min(r['val'],r['iamt'],r['camt'],r['samt'])<0: e.append('Negative amount')
        if r['iamt']+r['camt']+r['samt']>r['val']: e.append('Total tax more than taxable value')
        if r['idt']: seen[(r['stin'],norm(r['inum']),r['idt'].year,r['idt'].month)].append(r['sno'])
        if e: errs.append((r['sno'],'inward',r['inum'],'; '.join(e)))
    for k,v in seen.items():
        if len(v)>1: errs+=[(s,'inward',k[1],'Duplicate of rows %s'%v) for s in v]
    return errs
def check_out(rows,f,t):
    errs=[]; seen=collections.defaultdict(list); lo=dt.date(int(f[2:]),int(f[:2]),1); hi=eom(int(t[2:]),int(t[:2]))
    for k,r in enumerate(rows,1):
        e=[]
        if not INV.match(r['oinum']): e.append('Invoice number must be 1-16 letters, digits, / or -')
        elif not re.sub(r'[^1-9A-Za-z]','',r['oinum']): e.append('Invoice number has only zeros/symbols')
        if r['idt'] is None or not (lo<=r['idt']<=hi): e.append('Outward date missing or outside the period')
        if r['oiamt'] and (r['ocamt'] or r['osamt']): e.append('Both IGST and CGST/SGST filled')
        if r['oiamt']+r['ocamt']+r['osamt']>r['oval']: e.append('Total tax more than taxable value')
        if r['ostype']=='B2C-Large' and (r['ocamt'] or r['osamt']): e.append('B2C-Large allows IGST only (CGST/SGST are locked in the form)')
        if not (r['oiamt'] or r['ocamt'] or r['osamt']): e.append('Outward row with no tax')
        if r['idt']: seen[(r['ostype'],('NOTE' if 'dtype' in r else 'INV'),norm(r['oinum']),r['idt'].year,r['idt'].month)].append(k)
        if e: errs.append((k,'outward',r['oinum'],'; '.join(e)))
    for key,v in seen.items():
        if len(v)>1: errs+=[(s,'outward',key[2],'Duplicate of rows %s'%v) for s in v]
    return errs
# ---------- build ----------
def build(gstin,f,t,files2b,filesg1,notes='skip'):
    inward=[]; exc=[]; out=[]; msgs=[]; skipped=[]
    for p in files2b:
        a,b=read_2b(p); inward+=a; exc+=b
    seen_fp=set()
    for p in filesg1:
        a,b,g,fp=read_gstr1(p,gstin[:2])
        if g and g!=gstin: msgs.append('GSTR-1 %s belongs to GSTIN %s, not %s'%(p.split('/')[-1],g,gstin))
        if fp in seen_fp: msgs.append('Two GSTR-1 files for the same period %s'%fp)
        seen_fp.add(fp); out+=a; exc+=b
    base=[r for r in out if 'amend_of' not in r]; late=[r for r in out if 'amend_of' in r]; out=base
    for a in late:   # an amended sale replaces its original; if the original is not in the uploaded files, the CA decides
        k,ct,no=a['amend_of']
        hit=[r for r in out if r['ostype']==k and norm(r['oinum'])==no and (ct is None or r.get('ctin') in (None,ct))]
        if len(hit)==1: out[out.index(hit[0])]=a
        else: exc.append(dict(src='GSTR-1 amendment',inum=a['oinum'],idt=a['idt'],val=a['oval'],iamt=a['oiamt'],camt=a['ocamt'],samt=a['osamt'],
            reason='Amended sales invoice (replaces %s) - original not found in the uploaded GSTR-1 files, CA decision'%a['amend_orig']))
    if notes=='skip':   # CA instruction: credit/debit notes are not entered in Statement 1A
        skipped=[r for r in inward if 'dtype' in r]+[r for r in out if 'dtype' in r]
        inward=[r for r in inward if 'dtype' not in r]; out=[r for r in out if 'dtype' not in r]
    else:               # notes are entered as rows; the entered purchase notes need no review line
        exc=[e for e in exc if not (e['src']=='B2B-CDNR' and e.get('itc','').lower()=='yes')]
    for r in skipped:   # sales-side notes that were left out are listed for the CA too (purchase-side notes come from the 2B sheets)
        if 'ostype' in r:
            exc.append(_entry('GSTR-1 cdnr',side='Sales',kind='Credit/debit note issued to a buyer',one_a='"Type of Document" = Credit Note / Debit Note',
                ask='CA said ignore notes. Still right for this note?',stin=r.get('ctin') or '',inum=r['oinum'],idt=r['idt'],val=r['oval'],iamt=r['oiamt'],camt=r['ocamt'],samt=r['osamt'],doc_type=r['dtype']))
    for e in exc:
        if e['src'] in ('B2B-CDNR','B2B-CDNRA','B2B-DNR','B2B-DNRA','GSTR-1 cdnr') and notes=='skip': e['action']='Not entered: credit/debit notes are ignored (CA instruction)'
        elif 'Reversal' in e['src']: e['action']='Left out: ITC reversal (credit cannot be claimed)'
        elif 'Rejected' in e['src']: e['action']='Left out: ITC rejected'
        elif e['src']=='B2BA': e['action']='Not entered: the original invoice stays in the claim; this amendment is not applied'
        elif str(e.get('itc','')).strip().lower() in ('no','temporarily not available'): e['action']='Left out: 2B says ITC not available'
        else: e.setdefault('action','Not entered: needs a CA decision')
    build.skipped=skipped
    for r in inward: r['_d']=r['idt']
    inward=[r for r in inward if r['idt'] is not None] if False else inward
    for k,r in enumerate(inward,1): r['sno']=k
    errs=[('-','header','',m) for m in check_header(gstin,f,t)]+[('-','files','',m) for m in msgs]
    errs+=check_in(inward,gstin,t)+check_out(out,f,t)
    return inward,out,exc,errs
def num(x):
    s=format(x,'.2f').rstrip('0').rstrip('.'); return s or '0'
def to_json(inward,out,gstin,f,t):
    items=[]
    for k,r in enumerate(inward):
        o=out[k] if k<len(out) else None
        base='"sno":%d,"istype":%s,"stin":%s,"idtype":%s,"inum":%s,"idt":%s,"portcd":"","val":%s,"iamt":%s,"camt":%s,"samt":%s'%(
            r['sno'],json.dumps(r['typ'] or (T_RCM if r['rcm'] else T_REG)),json.dumps(r['stin']),json.dumps(r.get('dtype',DOC)),json.dumps(r['inum']),json.dumps(r['idt'].strftime('%d-%m-%Y')),
            num(r['val']),num(r['iamt']),num(r['camt']),num(r['samt']))
        if o: base+=',"ostype":%s,"odtype":%s,"oinum":%s,"oidt":%s,"oval":%s,"oiamt":%s,"ocamt":%s,"osamt":%s'%(
            json.dumps(o['ostype']),json.dumps(o.get('dtype',DOC)),json.dumps(o['oinum']),json.dumps(o['idt'].strftime('%d-%m-%Y')),num(o['oval']),num(o['oiamt']),num(o['ocamt']),num(o['osamt']))
        items.append('{'+base+'}')
    for o in out[len(inward):]:
        items.append('{"ostype":%s,"odtype":%s,"oinum":%s,"oidt":%s,"oval":%s,"oiamt":%s,"ocamt":%s,"osamt":%s}'%(
            json.dumps(o['ostype']),json.dumps(o.get('dtype',DOC)),json.dumps(o['oinum']),json.dumps(o['idt'].strftime('%d-%m-%Y')),num(o['oval']),num(o['oiamt']),num(o['ocamt']),num(o['osamt'])))
    return '{"gstin":%s,"fromFp":%s,"toFp":%s,"refundRsn":"INVITC","version":"2.0","stmt01A":[%s]}'%(json.dumps(gstin),json.dumps(f),json.dumps(t),','.join(items))
if __name__=='__main__':
    a=sys.argv[1:]; gstin,f,t,outp=a[:4]
    notes='include' if '--include-notes' in a else 'skip'
    a=[x for x in a if x!='--include-notes']
    i2=a.index('--2b'); ig=a.index('--gstr1')
    f2b=a[i2+1:ig]; fg1=a[ig+1:]
    inward,out,exc,errs=build(gstin,f,t,f2b,fg1,notes)
    print('Credit/debit notes:', 'entered as rows' if notes=='include' else '%d ignored (default; use --include-notes to enter them)'%len(build.skipped))
    print('Inward rows:',len(inward),'| Outward rows:',len(out),'| Left out for CA decision:',len(exc),'| Problems:',len(errs))
    for e in errs[:20]: print('  ',e)
    with open(outp.replace('.json','_review.csv'),'w',newline='') as fh:
        w=csv.writer(fh); w.writerow(['kind','row/source','document','detail'])
        for e in errs: w.writerow(['PROBLEM']+list(e[:3])+[e[3]])
        for x in exc: w.writerow(['CA DECISION',x.get('src'),x.get('inum'),'%s | taxable %s | tax %s'%(x['reason'],x['val'],round(x['iamt']+x['camt']+x['samt'],2))])
    if errs: print('JSON NOT written - fix the problems first')
    else: open(outp,'w').write(to_json(inward,out,gstin,f,t)); print('JSON written:',outp)

# ---------- auto-detect + Excel (used by the upload screen) ----------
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
def detect_g1(path):
    j=json.load(open(path)); return j.get('gstin'),j.get('fp')
def run_files(paths):
    """paths: list of uploaded files. Returns dict with gstin, f, t, inward, out, exc, errs, notes, json, ignored"""
    f2b=[];fg1=[];info=[];ids=set();p2=[];p1=[]
    for p in paths:
        if not p.lower().endswith(('.xlsx','.json')): continue
        kind,g,fp=classify(p)
        if kind=='2B': f2b.append(p); p2.append(fp); info.append(('GSTR-2B',os.path.basename(p),g,fp))
        else: fg1.append(p); p1.append(fp); info.append(('GSTR-1',os.path.basename(p),g or '(not in Excel)',fp))
        if g: ids.add(g)
    msgs=[]
    if len(ids)>1: msgs.append('The files belong to different GSTINs: %s'%', '.join(sorted(map(str,ids))))
    if not f2b: msgs.append('No GSTR-2B (.xlsx) file uploaded')
    if not fg1: msgs.append('No GSTR-1 (.json) file uploaded')
    if None in p1+p2: msgs.append('Could not work out the month of one of the files')
    elif sorted(p1)!=sorted(p2) and f2b and fg1: msgs.append('GSTR-2B months %s and GSTR-1 months %s do not match'%(sorted(p2),sorted(p1)))
    allp=sorted(set(p1+p2),key=lambda s:(s[2:],s[:2]))
    if msgs or not allp: return dict(info=info,errs=[('-','files','',m) for m in msgs],inward=[],out=[],exc=[],json=None,ignored=0)
    gstin=ids.pop(); f,t=allp[0],allp[-1]
    inward,out,exc,errs=build(gstin,f,t,f2b,fg1,'skip')
    return dict(info=info,gstin=gstin,f=f,t=t,inward=inward,out=out,exc=exc,errs=errs,ignored=len(build.skipped),
                json=None if errs else to_json(inward,out,gstin,f,t))

def norm_exc(e):
    d=_entry(e.get('src',''),**{k:v for k,v in e.items() if k!='src'})
    if d.get('kind')==d['src'] or not d.get('kind'): d['kind']=d['src']
    d.setdefault('action','Not entered: needs a CA decision')
    for k,a in (('val','val'),('iamt','iamt'),('camt','camt'),('samt','samt')): pass
    if not d['reason'] and e.get('reason'): d['reason']=e['reason']
    return d
SHEET_ORDER=list(REVIEW_SHEETS)+['GSTR-1 cdnr']
def review_groups(res):
    rows=[norm_exc(e) for e in res['exc']]
    rows.sort(key=lambda d:(SHEET_ORDER.index(d['src']) if d['src'] in SHEET_ORDER else 99,d['src'],str(d['idt'] or ''),d['inum']))
    groups=collections.OrderedDict()
    for d in rows: groups.setdefault(d['src'],[]).append(d)
    return groups
def _tax(d): return round(sum(x or 0 for x in (d['iamt'],d['camt'],d['samt'],d['cess'])),2)

# ---- page view of the 2B purchase sheets: one section per sheet, heading + rows (empty sections say so) ----
_CI=('Supplier GSTIN','stin'),('Name','name'),('Invoice no.','inum'),('Date','idt'),('Taxable value','val'),('IGST','iamt'),('CGST','camt'),('SGST','samt'),('Cess','cess'),('ITC availability','itc'),('What happened','action')
_CN=('Supplier GSTIN','stin'),('Name','name'),('Note type','doc_type'),('Note no.','inum'),('Date','idt'),('Original invoice no.','orig_inum'),('Taxable value','val'),('IGST','iamt'),('CGST','camt'),('SGST','samt'),('Cess','cess'),('ITC availability','itc'),('What happened','action')
_CD=('ISD GSTIN','stin'),('Name','name'),('Document type','doc_type'),('Document no.','inum'),('Date','idt'),('Original invoice no.','orig_inum'),('IGST','iamt'),('CGST','camt'),('SGST','samt'),('Cess','cess'),('Eligibility of ITC','itc'),('What happened','action')
_CG=('Port code','port'),('Bill of entry no.','inum'),('Date','idt'),('Taxable value','val'),('IGST','iamt'),('Cess','cess'),('What happened','action')
_CZ=('Supplier GSTIN','stin'),('Name','name'),('Port code','port'),('Bill of entry no.','inum'),('Date','idt'),('Taxable value','val'),('IGST','iamt'),('Cess','cess'),('What happened','action')
_CE=('Operator GSTIN','stin'),('Name','name'),('Document type','doc_type'),('Document no.','inum'),('Date','idt'),('Taxable value','val'),('IGST','iamt'),('CGST','camt'),('SGST','samt'),('Cess','cess'),('What happened','action')
INWARD_VIEW=[('B2B',_CI),('B2B-CDNR',_CN),('B2B-CDNRA',_CN),('B2B-DNR',_CN),('B2B-DNRA',_CN),('ISD',_CD),('ISDA',_CD),('IMPG',_CG),('IMPGA',_CG),
             ('IMPGSEZ',_CZ),('IMPGSEZA',_CZ),('ECO',_CE),('ECOA',_CE)]
def inward_sections(res):
    """Returns (sections, keys_used). A section = dict(key,title,what,one_a,ask,cols,rows). Rows are normalised review entries."""
    by=collections.defaultdict(list)
    for e in res.get('exc',[]): d=norm_exc(e); by[d['src']].append(d)
    out=[]
    for key,cols in INWARD_VIEW:
        L=sorted(by.get(key,[]),key=lambda d:(str(d['idt'] or ''),d['inum']))
        if key=='B2B': title='B2B - ITC not available'; what='Purchase invoice where the 2B says the credit cannot be claimed'; one_a='Would be "Inward Supply from Registered Person" - but the 2B says no ITC, so it is left out'; ask='Confirm these stay out of Statement 1A.'
        else: i=REVIEW_SHEETS[key]; title=key; what,one_a,ask=i[1],i[2],i[3]
        for d in L:
            d['val_n']=d['val'] or 0; d['tax_n']=_tax(d)
        out.append(dict(key=key,title=title,what=what,one_a=one_a,ask=ask,cols=cols,rows=L))
    known={k for k,_ in INWARD_VIEW}
    for key,L in by.items():
        if L and 'heads' in L[0]:      # a sheet or section the tool does not know: its own headings, rows as they are
            L=sorted(L,key=lambda d:d['inum'])
            for d in L:
                for j,c in enumerate(d['cells']): d['c%d'%j]=c
                d['val_n']=0; d['tax_n']=0
            out.append(dict(key=key,title=key+(' (sheet not known to the tool)' if L[0]['kind'].startswith('Sheet') else ' (section not known to the tool)'),what='',one_a='',ask='',cols=[(h,'c%d'%j) for j,h in enumerate(L[0]['heads'])]+[('What happened','action')],rows=L))
            known.add(key)
    return out,known
def to_excel(res,path):
    import openpyxl
    from openpyxl.styles import Font,PatternFill
    wb=openpyxl.Workbook(); ws=wb.active; ws.title='Statement 1A'
    hd=['Sr.No','Type of Inward Supply','GSTIN of Supplier','Type of Document','No./B/E','Date','Port Code','Taxable Value','Integrated Tax','Central Tax','State/UT Tax',
        'Type of Outward Supply','Type of Document','No','Date','Taxable Value','Integrated Tax','Central Tax','State/UT Tax']
    ws.append(hd)
    for c in ws[1]: c.font=Font(bold=True)
    inw,out=res['inward'],res['out']
    for k in range(max(len(inw),len(out))):
        r=inw[k] if k<len(inw) else None; o=out[k] if k<len(out) else None
        row=[r['sno'],r['typ'] or (T_RCM if r['rcm'] else T_REG),r['stin'],r.get('dtype',DOC),r['inum'],r['idt'].strftime('%d-%m-%Y'),'',r['val'],r['iamt'],r['camt'],r['samt']] if r else ['']*11
        row+=[o['ostype'],o.get('dtype',DOC),o['oinum'],o['idt'].strftime('%d-%m-%Y'),o['oval'],o['oiamt'],o['ocamt'],o['osamt']] if o else ['']*8
        ws.append(row)
    ws.freeze_panes='A2'
    for i,w in enumerate([7,34,18,20,18,12,9,14,13,13,13,16,20,16,12,14,13,13,13],1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width=w
    s=wb.create_sheet('Check results'); s.append(['Row','Side','Document','Problem'])
    for c in s[1]: c.font=Font(bold=True)
    for e in res['errs']: s.append(list(e))
    if not res['errs']: s.append(['','','','No problems found - all checks passed'])

    # ---- readable list for the CA ----
    from openpyxl.styles import Alignment,Border,Side
    from openpyxl.worksheet.datavalidation import DataValidation
    rv=wb.create_sheet('For CA review',1); G=review_groups(res)
    rv.append(['Items the tool did NOT enter in Statement 1A - for the CA to review']); rv['A1'].font=Font(bold=True,size=14)
    rv.append(['Fill the "CA decision" column. Nothing here is in the JSON.'])
    rv.append([])
    rv.append(['Source sheet','What it is','Rows','Taxable value','Total tax','Question for the CA']); 
    for c in rv[4]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='1F3A5F')
    for sh,L in G.items():
        rv.append([sh,L[0]['kind'],len(L),round(sum(d['val'] or 0 for d in L),2),round(sum(_tax(d) for d in L),2),L[0]['ask']])
    if not G: rv.append(['Nothing to review - every row in the files was handled.'])
    rv.append([]); top=rv.max_row+1
    hdr=['#','Side','Source sheet','What it is','GSTIN','Name','Document no.','Original no.','Date','Taxable value','IGST','CGST','SGST','Cess','ITC (2B)','Port code','What happened','Would go in Statement 1A as','Question for the CA','CA decision','CA notes','Raw values from the file']
    rv.append(hdr)
    for c in rv[top]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='1F3A5F'); c.alignment=Alignment(wrap_text=True,vertical='top')
    fills=['FFF4E5','E8F1FB','EAF6EC','F6ECF8','FDECEC','F2F2F2']; k=0; first=top+1
    for gi,(sh,L) in enumerate(G.items()):
        for d in L:
            k+=1; rv.append([k,d['side'],sh,d['kind'],d['stin'],d['name'],d['inum'],d['orig_inum'],d['idt'].strftime('%d-%m-%Y') if d['idt'] else '',d['val'],d['iamt'],d['camt'],d['samt'],d['cess'],d['itc'],d['port'],
                (d['action']+('. '+d['note'] if d['note'] else '')),d['one_a'],d['ask'],'','',d['raw']])
            for c in rv[rv.max_row]: c.fill=PatternFill('solid',fgColor=fills[gi%len(fills)]); c.alignment=Alignment(wrap_text=True,vertical='top')
    last=rv.max_row
    if last>=first:
        dv=DataValidation(type='list',formula1='"Include in claim,Leave out,Need more info"',allow_blank=True); rv.add_data_validation(dv); dv.add('T%d:T%d'%(first,last))
        rv.auto_filter.ref='A%d:V%d'%(top,last); 
    rv.freeze_panes='A%d'%(top+1)
    for i,w in enumerate([6,9,13,30,17,22,16,14,11,13,11,11,11,8,9,9,36,38,42,16,24,60],1): rv.column_dimensions[openpyxl.utils.get_column_letter(i)].width=w
    rv.column_dimensions['A'].width=14; rv.column_dimensions['B'].width=30
    t=wb.create_sheet('Totals'); 
    tot=lambda rows,k: round(sum(r[k] for r in rows),2)
    for a in [('','Taxable value','IGST','CGST','SGST'),('Purchases',tot(inw,'val'),tot(inw,'iamt'),tot(inw,'camt'),tot(inw,'samt')),('Sales',tot(out,'oval'),tot(out,'oiamt'),tot(out,'ocamt'),tot(out,'osamt'))]: t.append(list(a))
    t.append(['Credit/debit notes ignored (as per CA)',res['ignored']])
    wb.save(path)
