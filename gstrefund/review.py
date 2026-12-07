"""What is not entered in 1A: the 2B / GSTR-1 items held for the CA (they become decision cards later) and what each one says happened."""
import json
from .common import pdt, r2
from .sources.gstr1 import read_gstr1_json
from .sources.gstr2b import _entry, norm_exc

def gstr1_held(fg1, opts):
    """GSTR-1 sections the tool does not enter (amendments, exports, nil, advances, notes when off ...)"""
    held = []
    for p, fp in fg1:
        if not p.lower().endswith('.json'): continue
        _, e, _, _ = read_gstr1_json(p)
        held += [x for x in e if x['src'] != 'GSTR-1 B2CS']
        if not opts.get('notes'):
            j = json.load(open(p))
            for b in j.get('cdnr', []):
                for nt in b['nt']:
                    tv = r2(sum(i['itm_det'].get('txval', 0) for i in nt['itms']))
                    held.append(_entry('GSTR-1 cdnr', side='Sales', kind='Credit/debit note issued to a buyer', stin=b.get('ctin', ''), inum=nt['nt_num'],
                               idt=pdt(nt['nt_dt']), val=tv, iamt=r2(sum(i['itm_det'].get('iamt', 0) for i in nt['itms'])),
                               camt=r2(sum(i['itm_det'].get('camt', 0) for i in nt['itms'])), samt=r2(sum(i['itm_det'].get('samt', 0) for i in nt['itms'])),
                               action='Not entered: credit/debit notes are ignored (CA instruction)', ask='CA said ignore notes. Still right for this note?'))
    return held

def label_held(held, opts):
    """say what happened to each held item; notes from 2B are dropped here when the notes switch put them in 1A"""
    for e in held:
        s_ = e.get('src', '')
        if s_ in ('B2B-CDNR', 'B2B-CDNRA', 'B2B-DNR', 'B2B-DNRA') and not opts.get('notes'): e['action'] = 'Not entered: credit/debit notes are ignored (CA instruction)'
        elif 'Reversal' in s_: e['action'] = 'Left out: ITC reversal (credit cannot be claimed)'
        elif 'Rejected' in s_: e['action'] = 'Left out: ITC rejected'
        elif s_ == 'B2BA': e['action'] = 'Not entered: the original invoice stays in the claim; this amendment is not applied'
        elif str(e.get('itc', '')).strip().lower() in ('no', 'temporarily not available'): e['action'] = 'Left out: 2B says ITC not available'
        else: e.setdefault('action', 'Not entered: needs a CA decision')
    return [norm_exc(e) for e in held if not (e.get('src') == 'B2B-CDNR' and opts.get('notes') and str(e.get('itc', '')).lower() == 'yes')]
