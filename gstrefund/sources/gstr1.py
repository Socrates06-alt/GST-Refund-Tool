"""Read GSTR-1 (JSON or Excel). read_gstr1_lines gives the item lines (with rate) that the outward side needs."""
from python_calamine import CalamineWorkbook as W
import collections
import json
from ..common import CN, DN, DOC, _d, n, pdt, r2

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
def read_gstr1_lines(path):
    """GSTR-1 JSON -> invoices with item lines by rate, B2C-Small summary, HSN summary"""
    j = json.load(open(path)); inv = []; held = []
    def items(it):
        out = collections.OrderedDict()
        for x in it:
            d = x.get('itm_det', x); rt = d.get('rt', 0)
            a = out.setdefault(rt, dict(rate=rt, val=0, iamt=0, camt=0, samt=0, cess=0))
            a['val'] += d.get('txval', 0); a['iamt'] += d.get('iamt', 0); a['camt'] += d.get('camt', 0); a['samt'] += d.get('samt', 0); a['cess'] += d.get('csamt', 0)
        return [{k: (r2(v) if k != 'rate' else v) for k, v in a.items()} for a in out.values()]
    for b in j.get('b2b', []):
        for i in b['inv']: inv.append(dict(ostype='B2B', ctin=b.get('ctin'), inum=str(i['inum']).strip(), idt=pdt(i['idt']), dtype=DOC, items=items(i['itms']), sec='b2b'))
    for b in j.get('b2cl', []):
        for i in b['inv']: inv.append(dict(ostype='B2C-Large', ctin='', inum=str(i['inum']).strip(), idt=pdt(i['idt']), dtype=DOC, items=items(i['itms']), sec='b2cl'))
    for b in j.get('cdnr', []):
        for nt in b['nt']:
            inv.append(dict(ostype='B2B', ctin=b.get('ctin'), inum=str(nt['nt_num']).strip(), idt=pdt(nt['nt_dt']),
                            dtype=CN if nt.get('ntty') == 'C' else DN, items=items(nt['itms']), sec='cdnr'))
    b2cs = collections.OrderedDict()
    for x in j.get('b2cs', []):
        a = b2cs.setdefault(x.get('rt', 0), dict(rate=x.get('rt', 0), val=0, iamt=0, camt=0, samt=0, cess=0))
        a['val'] += x.get('txval', 0); a['iamt'] += x.get('iamt', 0); a['camt'] += x.get('camt', 0); a['samt'] += x.get('samt', 0); a['cess'] += x.get('csamt', 0)
    hs = j.get('hsn') or {}
    summ = {'all': hs.get('data') or [], 'b2b': hs.get('hsn_b2b') or [], 'b2c': hs.get('hsn_b2c') or []}
    return dict(inv=inv, b2cs=list(b2cs.values()), hsn=summ, gstin=j.get('gstin'), fp=j.get('fp'))
