"""Statement 1A - new format (offline utility v3.0, GST_REFUND_S01A).

Reads GSTR-2B, GSTR-1 and the Tally purchase / sales registers, builds the Statement 1A lines
(one line per document + HSN + rate + category), runs the utility's own checks and writes the
upload JSON in the layout the utility's macro writes (version 3.0).

Nothing here guesses silently: every line the tool could not fill from a file, and every default it
applied, is listed for review. The JSON is written only when no line breaks a utility rule.
"""
import re, json, datetime as dt, collections, os
from python_calamine import CalamineWorkbook as W
import gst1a

VERSION = '3.0'
# ---- the utility's dropdown lists (hidden sheets of GST_REFUND_S01A v3.0) ----
IN_TYPES = ['Import of Goods', 'Import of Services', 'Import of Goods (Supplies from SEZ to DTA)',
            'Import of Services (Supplies from SEZ to DTA)', 'Inward Supplies from Registered Persons',
            'Inward Supplies liable to Reverse Charge (Registered Persons)',
            'Inward Supplies liable to Reverse Charge (Unregistered Persons)', 'Inward Supplies from ISD']
T_IMPG, T_IMPS, T_SEZG, T_SEZS, T_REG, T_RCMR, T_RCMU, T_ISD = IN_TYPES
DOC_TYPES = ['Invoice/Bill of Entry', 'Debit Note', 'Credit Note']
DOC, DN, CN = DOC_TYPES
CATS = ['Inputs', 'Input Services', 'Capital Goods']
YNP = ['Yes', 'No', 'Partially']
OUT_TYPES = ['B2B', 'B2C-Large', 'B2C-Small']
SELF_GSTIN = (T_IMPG, T_IMPS, T_RCMU)            # the utility fills your own GSTIN for these
NEED_SUP_GSTIN = (T_REG, T_ISD, T_SEZG, T_SEZS, T_RCMR)
IGST_ONLY = (T_IMPG, T_IMPS, T_SEZG, T_SEZS)
PORT_NEEDED = (T_IMPG, T_SEZG)
NO_2B_PERIOD = (T_IMPS, T_SEZS, T_RCMU)
B2C_SMALL_NO, B2C_SMALL_DT = 'B2COTH', dt.date(2017, 7, 1)
MAX_ROWS = 10000
SERVICES_FROM = (2026, 11)   # input services count only for credit availed on or after 1 Nov 2026 (taxpayer guidance note)

GSTIN_RE = re.compile(r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}[Z1-9A-J]{1}[0-9A-Z]{1}$')
INV_RE = re.compile(r'^[a-zA-Z0-9/-]{0,16}$')
AMT_RE = re.compile(r'^[0-9]{0,15}[.]?[0-9]{0,2}$')
RATE_RE = re.compile(r'^[0-9]{1,2}(\.[0-9]{1,2})?$')
PORT_RE = re.compile(r'^[a-zA-Z0-9]{6}$')
P2B_RE = re.compile(r'^(0[1-9]|1[0-2])-[0-9]{4}$')
RVSL_RE = re.compile(r'^-?[0-9]{1,15}(\.[0-9]{1,2})?$')
BLOCKED_WORDS = ['motor car', 'car ', 'vehicle', 'food', 'beverage', 'catering', 'canteen', 'restaurant', 'hotel', 'club', 'gym',
                 'fitness', 'beauty', 'cosmetic', 'health insurance', 'life insurance', 'travel', 'tour', 'gift', 'construction',
                 'civil work', 'building', 'works contract']

def r2(x): return round((x or 0) + 0.0, 2)
def num(x):
    """number as the macro writes it (no trailing zeros)"""
    s = format(r2(x), '.2f').rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s
def fy(d): return d.year - 1 if d.month < 4 else d.year
def p2b(fp):
    """'112024' -> '11-2024'"""
    return '%s-%s' % (fp[:2], fp[2:]) if fp and len(fp) == 6 else None
def fp_date(fp): return dt.date(int(fp[2:]), int(fp[:2]), 1)
def zstrip(s):
    """invoice no. key ignoring case, punctuation and leading zeros of each number ('037' == '37')"""
    return re.sub(r'(?<![0-9])0+(?=[0-9])', '', gst1a.norm(s))
def rate_of(val, tax):
    if not val: return None
    r = tax / val * 100
    for s in (0, 0.1, 0.25, 1, 1.5, 3, 5, 6, 7.5, 12, 18, 28, 40):
        if abs(r - s) < 0.06: return s
    return round(r, 2)

# ---------------------------------------------------------------- lines
def in_line(**k):
    d = dict(side='in', istype=T_REG, stin='', name='', dtype=DOC, inum='', port='', idt=None, hsn='', rate=None, cat='',
             val=0.0, iamt=None, camt=None, samt=None, cess=0.0, blk='No', elg='', amt=None, p2b='', src='', status='', notes=[])
    d.update(k); d['notes'] = list(d['notes']); return d
def out_line(**k):
    d = dict(side='out', ostype='B2B', dtype=DOC, inum='', idt=None, hsn='', rate=None, val=0.0, iamt=None, camt=None, samt=None,
             cess=0.0, src='', status='', notes=[], ctin='')
    d.update(k); d['notes'] = list(d['notes']); return d
def split_tax(ig, cg, sg, igst_only=False):
    """IGST, or CGST + SGST - never both (a blank cell is None)"""
    ig, cg, sg = r2(ig), r2(cg), r2(sg)
    if igst_only: return ig, None, None
    if cg or sg: return None, cg, sg
    return ig, None, None
def total_tax(L): return r2(sum(L[k] or 0 for k in ('iamt', 'camt', 'samt', 'cess')))

# ---------------------------------------------------------------- registers (Tally "GST Purchase/Sales Register", HSN-wise)
COLS = {'vno': ['voucher no'], 'vdt': ['voucher date'], 'inum': ['inv/ref no', 'supplier invoice no', 'reference no', 'invoice no', 'bill no'],
        'idt': ['inv/ref date', 'supplier invoice date', 'reference date', 'invoice date', 'bill date'],
        'party': ['party name', 'particulars', 'supplier', 'customer'], 'gstin': ['gstin'], 'item': ['stock item', 'item name', 'item'],
        'group': ['stock group', 'group', 'ledger'], 'hsn': ['hsn'], 'val': ['amount', 'taxable value', 'taxable'],
        'sgst_r': ['sgst %', 'sgst rate'], 'sgst': ['sgst amt', 'sgst amount'], 'cgst_r': ['cgst %', 'cgst rate'], 'cgst': ['cgst amt', 'cgst amount'],
        'igst_r': ['igst %', 'igst rate'], 'igst': ['igst amt', 'igst amount'], 'cess': ['cess amt', 'cess amount'], 'rate': ['gst rate', 'tax rate', 'rate']}
def _hdr_map(h):
    m = {}; hl = [str(c).strip().lower() for c in h]
    for k, names in COLS.items():
        for nm in names:
            hit = next((i for i, c in enumerate(hl) if c == nm), None)
            if hit is None: hit = next((i for i, c in enumerate(hl) if nm in c and i not in m.values()), None)
            if hit is not None: m[k] = hit; break
    return m
def is_register(path):
    if not path.lower().endswith(('.xlsx', '.xls')): return None
    try: wb = W.from_path(path)
    except Exception: return None
    for sh in wb.sheet_names:
        rows = wb.get_sheet_by_name(sh).to_python()[:8]
        for r in rows:
            m = _hdr_map(r)
            if 'hsn' in m and 'val' in m and ('inum' in m or 'vno' in m):
                title = ' '.join(str(c) for x in rows[:3] for c in x).lower() + ' ' + sh.lower() + ' ' + os.path.basename(path).lower()
                return 'sales' if 'sale' in title else 'purchase'
    return None
def read_register(path):
    """-> list of lines: dict(inum, vno, idt, party, gstin, item, group, hsn, rate, val, igst, cgst, sgst, cess)"""
    wb = W.from_path(path); out = []
    for sh in wb.sheet_names:
        rows = wb.get_sheet_by_name(sh).to_python()
        hi = next((i for i, r in enumerate(rows[:8]) if 'hsn' in _hdr_map(r) and 'val' in _hdr_map(r)), None)
        if hi is None: continue
        m = _hdr_map(rows[hi]); g = lambda r, k: (r[m[k]] if k in m and m[k] < len(r) else '')
        for r in rows[hi + 1:]:
            party = str(g(r, 'party')).strip()
            if party.lower() in ('grand total', 'total') or not any(str(c).strip() for c in r): continue
            if not str(g(r, 'inum')).strip() and not str(g(r, 'vno')).strip(): continue
            hsn = str(g(r, 'hsn')).strip()
            if hsn.endswith('.0'): hsn = hsn[:-2]
            if re.search(r'\d', hsn) and re.search(r'[^\d]', hsn): hsn = re.sub(r'[^\d]', '', hsn)   # stray characters, e.g. 640299\\
            ig, cg, sg = gst1a.n(g(r, 'igst')), gst1a.n(g(r, 'cgst')), gst1a.n(g(r, 'sgst'))
            if 'rate' in m and str(g(r, 'rate')).strip(): rt = gst1a.n(g(r, 'rate'))
            elif ig or str(g(r, 'igst_r')).strip(): rt = gst1a.n(g(r, 'igst_r'))
            else: rt = gst1a.n(g(r, 'cgst_r')) + gst1a.n(g(r, 'sgst_r'))
            val = gst1a.n(g(r, 'val'))
            if not rt and (ig or cg or sg): rt = rate_of(val, ig + cg + sg)
            out.append(dict(inum=str(g(r, 'inum')).strip(), vno=str(g(r, 'vno')).strip(), idt=gst1a._d(g(r, 'idt')) or gst1a._d(g(r, 'vdt')),
                            party=party, gstin=str(g(r, 'gstin')).strip().upper(), item=str(g(r, 'item')).strip(),
                            group=str(g(r, 'group')).replace('\x04', '').strip(), hsn=hsn, rate=rt, val=val, igst=ig, cgst=cg, sgst=sg,
                            cess=gst1a.n(g(r, 'cess')), file=os.path.basename(path)))
    return out

def category_of(group, item, settings):
    gm = {k.lower(): v for k, v in (settings.get('group_category') or {}).items()}
    gl = (group or '').strip().lower()
    if gl in gm: return gm[gl], 'from your saved setting for stock group "%s"' % group
    if 'asset' in gl or 'capital' in gl or 'machinery' in gl: return 'Capital Goods', 'stock group "%s" read as Capital Goods' % group
    if 'service' in gl or 'expense' in gl: return 'Input Services', 'stock group "%s" read as Input Services' % group
    if gl in ('', 'primary'): return 'Inputs', 'no stock group in the register - Inputs assumed'
    return 'Inputs', None
def blocked_hint(*texts):
    t = ' '.join(x or '' for x in texts).lower()
    return next((w.strip() for w in BLOCKED_WORDS if re.search(r'\b%s\b' % re.escape(w.strip()), t)), None)

# ---------------------------------------------------------------- inward: 2B + purchase register
def _alloc(total, weights):
    """split an amount over lines by weight, rounding so the parts add up exactly"""
    sw = sum(weights)
    if not sw: weights = [1] * len(weights); sw = len(weights)
    parts = [r2(total * w / sw) for w in weights]
    parts[max(range(len(parts)), key=lambda i: weights[i])] += r2(total - sum(parts))
    return [r2(p) for p in parts]
def build_inward(b2b, reg, settings, review):
    """b2b: list of 2B invoices (gst1a rows with p2b). reg: purchase register lines. Returns lines."""
    regk = collections.defaultdict(list); regz = collections.defaultdict(list); hist = collections.defaultdict(collections.Counter)
    for x in reg:
        regk[(x['gstin'], gst1a.norm(x['inum']))].append(x); regz[(x['gstin'], zstrip(x['inum']))].append(x)
        hist[x['gstin']][(x['hsn'], r2(x['rate']), category_of(x['group'], x['item'], settings)[0])] += 1
    for g, c in (settings.get('supplier_hsn') or {}).items():     # remembered from earlier months
        for k, v in c.items():
            h_, rt_, cat_ = json.loads(k); hist[g][(h_, r2(rt_), cat_)] += v
    # 2B can list one invoice on more than one row - add them up
    inv = collections.OrderedDict()
    for r in b2b:
        k = (r['stin'], gst1a.norm(r['inum']), r.get('p2b'))
        if k in inv:
            a = inv[k]
            for f in ('val', 'iamt', 'camt', 'samt', 'cess'): a[f] = r2((a.get(f) or 0) + (r.get(f) or 0))
        else: inv[k] = dict(r)
    # second chance for invoice numbers written differently (484 vs 484/24-25): same supplier, same date, same amounts.
    # Only when exactly one register invoice fits and it fits only this one 2B invoice - otherwise the tool does not guess.
    rgrp = collections.OrderedDict()
    for x in reg: rgrp.setdefault((x['gstin'], x['inum']), []).append(x)
    byg = collections.defaultdict(list)
    for gk in rgrp: byg[gk[0]].append(gk)
    numbered = set()
    for (g, nk, per), r in inv.items():
        h = regk.get((g, nk)) or regz.get((g, zstrip(r['inum'])))
        if h: numbered.update((x['gstin'], x['inum']) for x in h)
    cand = {}; claims = collections.Counter()
    for k, r in inv.items():
        g = k[0]
        if regk.get((g, k[1])) or regz.get((g, zstrip(r['inum']))) or not r['idt']: continue
        tv = r2(r['val']); tt = r2((r['iamt'] or 0) + (r['camt'] or 0) + (r['samt'] or 0))
        cs = [gk for gk in byg.get(g, []) if gk not in numbered and rgrp[gk][0]['idt'] == r['idt']
              and abs(r2(sum(x['val'] for x in rgrp[gk])) - tv) <= 1
              and abs(r2(sum(x['igst'] + x['cgst'] + x['sgst'] for x in rgrp[gk])) - tt) <= 1]
        if len(cs) == 1: cand[k] = cs[0]; claims[cs[0]] += 1
    fallback = {k: rgrp[gk] for k, gk in cand.items() if claims[gk] == 1}
    used = set(); lines = []
    for (g, nk, per), r in inv.items():
        typ = T_RCMR if r['rcm'] else T_REG
        base = dict(istype=typ, stin=g, name=(r.get('name') or '').upper()[:100], dtype=DOC, inum=r['inum'].upper(), idt=r['idt'], p2b=p2b(per) or '',
                    src='GSTR-2B ' + (per or ''))
        hit = regk.get((g, nk)); how = 'matched'
        if not hit:
            hit = regz.get((g, zstrip(r['inum'])))
            if hit: how = 'matched (invoice no. written as "%s" in the register)' % hit[0]['inum']
        if not hit and (g, nk, per) in fallback:
            hit = fallback[(g, nk, per)]; how = 'matched (supplier, date and amounts agree; invoice no. written as "%s" in the register)' % hit[0]['inum']
        tax2b = r2((r['iamt'] or 0) + (r['camt'] or 0) + (r['samt'] or 0))
        if hit:
            used.update(id(x) for x in hit)
            if not base['name']: base['name'] = hit[0]['party'].upper()[:100]
            grp = collections.OrderedDict()
            for x in hit:
                cat, why = category_of(x['group'], x['item'], settings)
                k2 = (x['hsn'], x['rate'], cat)
                a = grp.setdefault(k2, dict(val=0, iamt=0, camt=0, samt=0, cess=0, why=why, items=set(), groups=set()))
                a['val'] += x['val']; a['iamt'] += x['igst']; a['camt'] += x['cgst']; a['samt'] += x['sgst']; a['cess'] += x['cess']
                a['items'].add(x['item']); a['groups'].add(x['group'])
            rv, rt_ = r2(sum(a['val'] for a in grp.values())), r2(sum(a['iamt'] + a['camt'] + a['samt'] for a in grp.values()))
            same = abs(rv - r['val']) <= 1 and abs(rt_ - tax2b) <= 1
            keys = list(grp); w = [grp[k]['val'] for k in keys]
            if same:   # register lines carry the split; the 2B totals are kept exactly (a paisa difference goes to the biggest line)
                def fit(tot, f):
                    p = [r2(grp[k][f]) for k in keys]; p[max(range(len(p)), key=lambda i: w[i])] += r2(tot - sum(p)); return [r2(x) for x in p]
                vals = fit(r['val'], 'val'); igs = fit(r['iamt'] or 0, 'iamt'); cgs = fit(r['camt'] or 0, 'camt'); sgs = fit(r['samt'] or 0, 'samt'); ces = fit(r.get('cess') or 0, 'cess')
            else:      # amounts disagree: the 2B amounts are used, shared over the register lines by taxable value (flagged for review)
                vals = _alloc(r['val'], w); igs = _alloc(r['iamt'] or 0, w); cgs = _alloc(r['camt'] or 0, w); sgs = _alloc(r['samt'] or 0, w); ces = _alloc(r.get('cess') or 0, w)
            status = how if same else 'amounts differ'
            if not same:
                review.append(dict(kind='2B and purchase register disagree', side='Purchase', gstin=g, doc=r['inum'], date=r['idt'],
                                   detail='2B taxable %s tax %s; register taxable %s tax %s. 2B amounts used, split over the register lines.' % (num(r['val']), num(tax2b), num(rv), num(rt_))))
            if how != 'matched':
                review.append(dict(kind='Invoice no. differs between 2B and register', side='Purchase', gstin=g, doc=r['inum'], date=r['idt'],
                                   detail=('Register has "%s". Matched because supplier, date and amounts agree - please confirm.' if 'amounts agree' in how else 'Register has "%s". Treated as the same invoice - please confirm.') % hit[0]['inum']))
            if hit[0]['idt'] and r['idt'] and hit[0]['idt'] != r['idt']:
                review.append(dict(kind='Invoice date differs between 2B and register', side='Purchase', gstin=g, doc=r['inum'], date=r['idt'],
                                   detail='Register date %s. The 2B date is used.' % hit[0]['idt'].strftime('%d-%m-%Y')))
            r2b = rate_of(r['val'], tax2b)
            for i, k2 in enumerate(keys):
                a = grp[k2]; ig, cg, sg = split_tax(igs[i], cgs[i], sgs[i]); rt = k2[1]
                if not same and len(keys) == 1 and r2b is not None and abs((rt or 0) - r2b) > 0.01: rt = r2b   # one line: the rate must agree with the 2B tax
                L = in_line(**base, hsn=k2[0], rate=rt, cat=k2[2], val=vals[i], iamt=ig, camt=cg, samt=sg, cess=ces[i], status=status)
                if rt != k2[1]: L['notes'].append('Rate %s%% worked out from the 2B tax (register says %s%%)' % (num(rt), num(k2[1])))
                if a['why']: L['notes'].append('Category: ' + a['why'])
                b = blocked_hint(*a['items'], *a['groups'])
                if b: L['notes'].append('Possibly blocked under 17(5) ("%s") - check' % b)
                lines.append(L)
        else:
            # not in the register: one line with the 2B amounts; HSN / rate / category from this supplier's history if it is clear
            rt = rate_of(r['val'], tax2b); h = hist.get(g); cand = [k for k in h if k[0]] if h else []
            same_rate = [k for k in cand if rt is not None and abs(k[1] - rt) < 0.01]
            hsn = cat = ''; note = []
            if len(same_rate) == 1:
                hsn, cat = same_rate[0][0], same_rate[0][2]
                note.append('HSN %s and category taken from this supplier\'s other purchases at %s%% - please confirm' % (hsn, num(rt)))
                status = 'not in register - filled from supplier history'
            else:
                status = 'not in register'
                if len(cand) > 1: note.append('Supplier has several HSN codes in the register: %s' % ', '.join(sorted({k[0] for k in cand})))
            ig, cg, sg = split_tax(r['iamt'], r['camt'], r['samt'])
            L = in_line(**base, hsn=hsn, rate=rt, cat=cat, val=r2(r['val']), iamt=ig, camt=cg, samt=sg, cess=r2(r.get('cess')), status=status, notes=note)
            lines.append(L)
            review.append(dict(kind='In 2B, not found in the purchase register', side='Purchase', gstin=g, doc=r['inum'], date=r['idt'],
                               detail='Taxable %s, tax %s. %s' % (num(r['val']), num(tax2b), ('Filled from supplier history.' if hsn else 'HSN, rate and category must be filled in.'))))
    # register lines not in any 2B
    left = collections.OrderedDict()
    for x in reg:
        if id(x) not in used: left.setdefault((x['gstin'], x['inum']), []).append(x)
    for (g, i), xs in left.items():
        tv = r2(sum(x['val'] for x in xs)); tx = r2(sum(x['igst'] + x['cgst'] + x['sgst'] for x in xs))
        if g:
            review.append(dict(kind='In purchase register, not in the uploaded 2B', side='Purchase', gstin=g, doc=i, date=xs[0]['idt'],
                               detail='Taxable %s, tax %s. Not entered: credit counts only once the invoice is in a 2B (supplier may not have filed yet, or it is in another month\'s 2B).' % (num(tv), num(tx))))
        else:
            review.append(dict(kind='Purchase without GSTIN in the register', side='Purchase', gstin='', doc=i, date=xs[0]['idt'],
                               detail='%s - taxable %s, tax %s. Not entered. If it is a reverse-charge purchase from an unregistered person or an import of services, the CA decides.' % (xs[0]['party'], num(tv), num(tx))))
    return lines

def apply_eligibility(lines, settings):
    """17(5) default No; Eligible ITC from category and the 2B period (CA reviews)"""
    for L in lines:
        if L['side'] != 'in': continue
        L['blk'] = L.get('blk') or 'No'
        tt = total_tax(L)
        if L['blk'] == 'Yes': L['elg'], L['amt'] = 'No', 0.0; L['notes'].append('Blocked under 17(5): not eligible')
        elif L['blk'] == 'Partially' or L.get('elg') == 'Partially':
            L['elg'] = 'Partially'
            if L.get('amt') is None: L['notes'].append('Partially eligible: type the eligible amount')
        elif L['cat'] == 'Capital Goods': L['elg'], L['amt'] = 'No', 0.0; L['notes'].append('Capital goods: not counted for the refund')
        elif L['cat'] == 'Input Services':
            ok = False
            if L['p2b'] and P2B_RE.match(L['p2b']):
                m, y = int(L['p2b'][:2]), int(L['p2b'][3:]); ok = (y, m) >= SERVICES_FROM
            L['elg'], L['amt'] = ('Yes', tt) if ok else ('No', 0.0)
            L['notes'].append('Input services: counted only for credit availed on or after 1 Nov 2026 (2B period used as the date availed)')
        elif L['cat'] == 'Inputs': L['elg'], L['amt'] = 'Yes', tt
        else: L['elg'], L['amt'] = L.get('elg') or '', L.get('amt')
    return lines

# ---------------------------------------------------------------- outward: GSTR-1 + sales register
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
        for i in b['inv']: inv.append(dict(ostype='B2B', ctin=b.get('ctin'), inum=str(i['inum']).strip(), idt=gst1a.pdt(i['idt']), dtype=DOC, items=items(i['itms']), sec='b2b'))
    for b in j.get('b2cl', []):
        for i in b['inv']: inv.append(dict(ostype='B2C-Large', ctin='', inum=str(i['inum']).strip(), idt=gst1a.pdt(i['idt']), dtype=DOC, items=items(i['itms']), sec='b2cl'))
    for b in j.get('cdnr', []):
        for nt in b['nt']:
            inv.append(dict(ostype='B2B', ctin=b.get('ctin'), inum=str(nt['nt_num']).strip(), idt=gst1a.pdt(nt['nt_dt']),
                            dtype=CN if nt.get('ntty') == 'C' else DN, items=items(nt['itms']), sec='cdnr'))
    b2cs = collections.OrderedDict()
    for x in j.get('b2cs', []):
        a = b2cs.setdefault(x.get('rt', 0), dict(rate=x.get('rt', 0), val=0, iamt=0, camt=0, samt=0, cess=0))
        a['val'] += x.get('txval', 0); a['iamt'] += x.get('iamt', 0); a['camt'] += x.get('camt', 0); a['samt'] += x.get('samt', 0); a['cess'] += x.get('csamt', 0)
    hs = j.get('hsn') or {}
    summ = {'all': hs.get('data') or [], 'b2b': hs.get('hsn_b2b') or [], 'b2c': hs.get('hsn_b2c') or []}
    return dict(inv=inv, b2cs=list(b2cs.values()), hsn=summ, gstin=j.get('gstin'), fp=j.get('fp'))

def build_outward(g1s, sreg, opts, review):
    lines = []
    regk = collections.defaultdict(list)
    for x in sreg:
        for k in {gst1a.norm(x['inum']), gst1a.norm(x['vno'])} - {''}: regk[k].append(x)
    for g in g1s:
        byrate = collections.defaultdict(set)
        for h in g['hsn']['all'] + g['hsn']['b2b'] + g['hsn']['b2c']: byrate[h.get('rt')].add(str(h.get('hsn_sc', '')).strip())
        b2c_rate = collections.defaultdict(set)
        for h in g['hsn']['b2c']: b2c_rate[h.get('rt')].add(str(h.get('hsn_sc', '')).strip())
        for d in g['inv']:
            if d['sec'] == 'cdnr' and not opts.get('notes'): continue
            hit = regk.get(gst1a.norm(d['inum']), [])
            for it in d['items']:
                base = dict(ostype=d['ostype'], dtype=d['dtype'], inum=d['inum'].upper(), idt=d['idt'], rate=it['rate'], ctin=d['ctin'] or '', src='GSTR-1 ' + (g['fp'] or ''))
                same = [x for x in hit if abs((x['rate'] or 0) - (it['rate'] or 0)) < 0.01]
                if same and not any(x['hsn'] for x in same): same = []      # register has no HSN at all here: use the GSTR-1 summary below
                io = d['ostype'] == 'B2C-Large'
                if same:
                    grp = collections.OrderedDict()
                    for x in same: grp[x['hsn']] = grp.get(x['hsn'], 0) + x['val']
                    keys = list(grp); w = [grp[k] for k in keys]
                    vs, igs, cgs, sgs, ces = (_alloc(it[f], w) for f in ('val', 'iamt', 'camt', 'samt', 'cess'))
                    for i, h in enumerate(keys):
                        ig, cg, sg = split_tax(igs[i], cgs[i], sgs[i], io)
                        if h:
                            lines.append(out_line(**base, hsn=h, val=vs[i], iamt=ig, camt=cg, samt=sg, cess=ces[i], status='HSN from sales register')); continue
                        its = sorted({x['item'] for x in same if not x['hsn']}); grs = {x['group'] for x in same if not x['hsn']}
                        sug = sorted({x['hsn'] for x in sreg if x['hsn'] and x['group'] in grs and abs((x['rate'] or 0) - (it['rate'] or 0)) < 0.01})
                        L = out_line(**base, hsn='', val=vs[i], iamt=ig, camt=cg, samt=sg, cess=ces[i], status='HSN blank in sales register')
                        L['notes'].append('Sales register has no HSN for %s%s' % (', '.join(its), ('; same stock group uses %s' % ', '.join(sug)) if sug else ''))
                        lines.append(L)
                        review.append(dict(kind='Sales register line without HSN', side='Sales', gstin=d['ctin'] or '', doc=d['inum'], date=d['idt'],
                                           detail='Rate %s%%, taxable %s. %s' % (num(it['rate']), num(vs[i]), L['notes'][0])))
                    continue
                cand = sorted(byrate.get(it['rate'], set()) - {''})
                ig, cg, sg = split_tax(it['iamt'], it['camt'], it['samt'], io)
                if len(cand) == 1:
                    lines.append(out_line(**base, hsn=cand[0], val=it['val'], iamt=ig, camt=cg, samt=sg, cess=it['cess'], status='HSN from GSTR-1 summary (only code at this rate)'))
                else:
                    L = out_line(**base, hsn='', val=it['val'], iamt=ig, camt=cg, samt=sg, cess=it['cess'], status='HSN not known')
                    L['notes'].append(('Pick one of the HSN codes at %s%%: %s' % (num(it['rate']), ', '.join(cand))) if cand else 'No HSN at this rate in GSTR-1 summary')
                    lines.append(L)
                    review.append(dict(kind='Sales HSN not known', side='Sales', gstin=d['ctin'] or '', doc=d['inum'], date=d['idt'],
                                       detail='Rate %s%%, taxable %s. %s' % (num(it['rate']), num(it['val']), L['notes'][0])))
        if g['b2cs']:
            if opts.get('b2cs'):
                for a in g['b2cs']:
                    cand = sorted((b2c_rate.get(a['rate']) or byrate.get(a['rate'], set())) - {''})
                    L = out_line(ostype='B2C-Small', dtype=DOC, inum=B2C_SMALL_NO, idt=B2C_SMALL_DT, rate=a['rate'], hsn=cand[0] if len(cand) == 1 else '',
                                 val=r2(a['val']), iamt=r2(a['iamt']), camt=r2(a['camt']), samt=r2(a['samt']), cess=r2(a['cess']), src='GSTR-1 %s b2cs' % g['fp'],
                                 status='B2C-Small consolidated')
                    if len(cand) != 1: L['notes'].append('Pick the HSN: %s' % (', '.join(cand) or 'none in GSTR-1 summary'))
                    lines.append(L)
            else:
                review.append(dict(kind='B2C-Small sales not entered', side='Sales', gstin='', doc='(b2cs)', date=None,
                                   detail='Taxable %s across %d rate(s). Held for the CA (switch on "Enter B2C-Small" to add one consolidated document).' % (num(sum(a['val'] for a in g['b2cs'])), len(g['b2cs']))))
    # B2C-Small: one document per claim, the same HSN + rate added together
    sm = [L for L in lines if L['ostype'] == 'B2C-Small']
    if sm:
        merged = collections.OrderedDict()
        for L in sm:
            k = (L['hsn'], L['rate'])
            if k in merged:
                for f in ('val', 'iamt', 'camt', 'samt', 'cess'): merged[k][f] = r2((merged[k][f] or 0) + (L[f] or 0))
            else: merged[k] = L
        lines = [L for L in lines if L['ostype'] != 'B2C-Small'] + list(merged.values())
    return lines

# ---------------------------------------------------------------- checks (the utility's own rules and messages)
def _dt_errs(d, to_fp, side):
    e = []
    if d is None: return ['Either Invalid date or please enter %s supplies Invoice/Doc Date in dd-mm-yyyy format' % ('Inward' if side == 'in' else 'outward')]
    w = 'inward' if side == 'in' else 'outward'
    if d > dt.date.today(): e.append('Future date is not allowed for Invoice Details/Date of %s supplies' % w)
    if d < dt.date(2017, 7, 1): e.append('Invoice Date cannot be before 01-Jul-2017 for %s supplies' % w)
    if to_fp and dt.date(d.year, d.month, 1) > fp_date(to_fp): e.append('Invoice Date cannot be greater than To Return period for %s supplies' % w)
    return e
def _amt_ok(x): return x is None or AMT_RE.match(format(abs(r2(x)), '.2f').rstrip('0').rstrip('.') or '0')
def check_header(h):
    e = []
    if not GSTIN_RE.match(h['gstin'] or ''): e.append('GSTIN is not available/incorrect')
    for k, nm in (('f', 'From'), ('t', 'To')):
        p = h.get(k) or ''
        if not re.match(r'^(0[1-9]|1[0-2])[0-9]{4}$', p): e.append('Please enter valid %s Return period' % nm); continue
        d = fp_date(p)
        if d < dt.date(2017, 7, 1): e.append('%s Return period cannot be before 01-Jul-2017' % nm)
        if d > dt.date.today(): e.append('%s Return period cannot be future date' % nm)
    if not e and fp_date(h['t']) < fp_date(h['f']): e.append('To Return period cannot be less than From Return period')
    for key, nm in (('rvsl', 'Reversal under Rules 38, 42, 43 and 17(5)'), ('rvsl_oth', 'Reversals - Others')):
        for v in h[key]:
            if not RVSL_RE.match(str(v)): e.append('%s: Invalid value. Enter a numeric value with a maximum length of 15 digits and up to 2 decimal places' % nm)
    return e
def check_in(L, gstin, to_fp):
    t = L['istype']; E = []
    if t not in IN_TYPES: return ['Please select Type of Inward Supply']
    if t in NEED_SUP_GSTIN:
        if not L['stin']: return ['Please Enter GSTIN of Supplier']
        if L['stin'] == gstin: return ['GSTIN of Supplier field shall not be same as the GSTIN of refund applicant']
        if not GSTIN_RE.match(L['stin']): return ['GSTIN of Supplier is not available/incorrect']
    if not L['name'].strip(): return ['Please Enter Supplier Name']
    if len(L['name']) > 100: return ['Supplier name must not exceed 100 characters']
    if '"' in L['name'] or '/' in L['name']: return ['Invalid format. Only alphanumeric, numeric, alphabets, and all special characters are allowed, except inverted commas (") and slash (/)']
    if L['dtype'] not in DOC_TYPES: return ['Please Select Type of Document']
    if t in PORT_NEEDED and L['dtype'] != DOC: return ['Valid Document Type for selected Type of Inward Supply is Invoice/Bill of Entry']
    if not L['inum']: return ['As GSTIN is entered, Invoice No for inward supplies received is mandatory']
    if not INV_RE.match(L['inum']): return ['Invoice No field can take max 16 digit value of alphanumeric and special character(/-)']
    if L['inum'] in ('0', '/0'): return ['Invoice No cannot be 0 and special characters alone']
    if t in PORT_NEEDED:
        if not L['port']: return ['Please Enter Port Code']
        if not PORT_RE.match(L['port']): return ['Please Enter valid Port Code']
    E = _dt_errs(L['idt'], to_fp, 'in')
    if E: return E[:1]
    if t != T_ISD:
        if not str(L['hsn']).strip(): return ['Please Enter a HSN/SAC']
        if not str(L['hsn']).isdigit() or len(str(L['hsn'])) not in (4, 6, 8): return ['Invalid HSN/SAC length. Please enter a code with 4, 6, or 8 digits only']
        if L['rate'] is None or str(L['rate']).strip() == '': return ['Please Enter a tax rate']
        if not RATE_RE.match(num(L['rate'])): return ['Tax rate can take only 2 +ve digits numeric value followed by 2 decimal value']
    if L['cat'] not in CATS: return ['Please select Category of Inward Supplies']
    if L['val'] is None: return ['As GSTIN is entered, Invoice Value for inward supplies received is mandatory']
    if L['val'] < 0: return ['Invoice Value for inward supplies received cannot be negative']
    if not _amt_ok(L['val']): return ['Invoice Value of inward supplies can take upto 15 digits numeric value followed by 2 decimal value']
    ig, cg, sg = L['iamt'], L['camt'], L['samt']
    if t in IGST_ONLY:
        if ig is None or cg is not None or sg is not None: return ['Please enter only Integrated tax value for inward supplies']
        if ig < 0: return ['Integrated tax value for inward supplies received cannot be negative']
    else:
        if t != T_ISD and ig is not None and cg is not None and sg is not None: return ['Please enter either Integrated tax or (Central and State) tax value for inward supplies']
        if ig is not None and ig < 0: return ['Integrated tax value cannot be negative for inward supplies']
        if ig is None and (cg is None or sg is None): return ['Please enter either Integrated tax or (Central and State)tax  value for inward supplies']
        if t != T_ISD and ig is not None and (cg is not None or sg is not None): return ['Please enter either Integrated tax or (Central and State)tax  value for inward supplies']
        if cg is not None and cg < 0: return ['Central tax value cannot be negative for inward supplies']
        if sg is not None and sg < 0: return ['State tax value cannot be negative for inward supplies']
    for x, nm in ((ig, 'Integrated Tax'), (cg, 'Central Tax'), (sg, 'State/Union Territories Tax')):
        if not _amt_ok(x): return ['%s of inward supplies can take upto 15 digits numeric value followed by 2 decimal value' % nm]
    if L['cess'] is not None and (L['cess'] < 0 or not _amt_ok(L['cess'])): return ['Cess value can take only 15 +ve digits numeric value followed by 2 decimal value']
    tt = L.get('ttax')
    if tt is None: return ['Please enter the Total Tax Paid (Sum of Columns 13, 14, 15 and 16)']
    if r2(tt) != total_tax(L): return ['Total Tax Paid must be equal to the sum of IGST, CGST, SGST/UT and Cess amounts entered in Columns 13, 14, 15 and 16']
    if L['blk'] not in YNP: return ['Please select Whether ITC blocked under Section 17(5) or not']
    if L['elg'] not in YNP: return ['Please select Eligible ITC']
    if L['elg'] in ('Yes', 'Partially'):
        if L['amt'] is None: return ['Please enter the amount of eligible ITC. If no amount is eligible, enter 0']
        if L['amt'] < 0: return ['Invalid input. Only positive numeric values are allowed in the Amount of Eligible ITC field']
        if r2(L['amt']) > r2(tt): return ['Eligible ITC cannot exceed the Total Tax and Cess Paid']
    if t not in NO_2B_PERIOD and not L['p2b']: return ['Please Enter 2B return period']
    if L['p2b'] and L['p2b'].upper() != 'NA' and not P2B_RE.match(L['p2b']): return ["Invalid input. The GSTR-2B Return Period field shall accept either a valid period in MM-YYYY format or the value 'NA'"]
    if ig is not None and L['val'] < ig: return ['Sum of tax paid(IGST,CGST,SGST) on inward supplies should be less than or equal to taxable value of inward supplies']
    if cg is not None and sg is not None and L['val'] < r2(cg + sg): return ['Sum of tax paid(IGST,CGST,SGST) on inward supplies should be less than or equal to taxable value of inward supplies']
    return []
def check_out(L, to_fp):
    t = L['ostype']
    if t not in OUT_TYPES: return ['Please select Type of Outward Supply']
    if t == 'B2C-Small' and (L['inum'] != B2C_SMALL_NO or L['idt'] != B2C_SMALL_DT or L['dtype'] != DOC):
        return ['B2C-Small must have No. B2COTH, date 01-07-2017 and Invoice/Bill of Entry (the utility fixes these)']
    if L['dtype'] not in DOC_TYPES: return ['Please Select Type of Document']
    if not L['inum']: return ['Please enter Invoice No. for outward supplies issued']
    if L['inum'] in ('0', '/0'): return ['Invoice No cannot be 0 and special characters alone for outward supplies issued']
    if not INV_RE.match(L['inum']): return ['Invoice No field can take max 16 digit value of alphanumeric and special character(/-) for outward supplies issued']
    if L['idt'] is None: return ['Please enter Invoice Date for outward supplies issued']
    E = _dt_errs(L['idt'], to_fp, 'out')
    if E: return E[:1]
    if not str(L['hsn']).strip(): return ['Please Enter a HSN/SAC']
    if not str(L['hsn']).isdigit() or len(str(L['hsn'])) not in (4, 6, 8): return ['Invalid HSN/SAC length. Please enter a code with 4, 6, or 8 digits only']
    if L['val'] is None: return ['Please enter Invoice value for outward supplies issued']
    if L['val'] < 0: return ['Invoice Value for outward supplies received cannot be negative']
    if not _amt_ok(L['val']): return ['Invoice Value of outward supplies can take upto 15 digits numeric value followed by 2 decimal value']
    if L['rate'] is None or str(L['rate']).strip() == '': return ['Please Enter a tax rate']
    if not RATE_RE.match(num(L['rate'])): return ['Tax rate can take only 2 +ve digits numeric value followed by 2 decimal value']
    ig, cg, sg = L['iamt'], L['camt'], L['samt']
    if t == 'B2C-Large' and (cg is not None or sg is not None): return ['B2C-Large takes Integrated tax only (Central and State tax are locked in the utility)']
    if t != 'B2C-Small':
        if ig is not None and cg is not None and sg is not None: return ['Please enter either Integrated tax or (Central and State) tax value for outward supplies']
        if ig is None and (cg is None or sg is None): return ['Please enter either Integrated tax or (Central and State)tax  value for outward supplies']
        if ig is not None and (cg is not None or sg is not None): return ['Please enter either Integrated tax or (Central and State)tax  value for outward supplies']
    for x, nm in ((ig, 'Integrated'), (cg, 'Central'), (sg, 'State')):
        if x is not None and x < 0: return ['%s tax value cannot be negative for outward supplies' % nm]
    if L['cess'] is not None and (L['cess'] < 0 or not _amt_ok(L['cess'])): return ['Cess value can take only 15 +ve digits numeric value followed by 2 decimal value']
    if ig is not None and L['val'] < ig: return ['Sum of tax paid(IGST,CGST,SGST) on outward supplies should be less than or equal to taxable value of outward supplies']
    if cg is not None and sg is not None and L['val'] < r2(cg + sg): return ['Sum of tax paid(IGST,CGST,SGST) on outward supplies should be less than or equal to taxable value of outward supplies']
    return []
def cross_checks(ins, outs):
    """rules that look across lines of the same document (utility v3.0)"""
    E = []
    doc = {}; notes = {}; dup = {}
    for L in ins:
        if L['idt'] is None: continue
        k = (L['stin'], L['dtype'], L['inum'], fy(L['idt']))
        f = doc.get(k)
        if f is None: doc[k] = L
        else:
            for fld, msg in (('idt', 'Inward Invoice date inconsistency identified for the same invoice number. Please ensure a uniform invoice date'),
                             ('istype', 'Inward Type should be same across all line items of the document'),
                             ('name', 'Name of Supplier should be same across all line items of the document'),
                             ('port', 'Port Code should be same across all line items of the document'),
                             ('p2b', 'GSTR2B Period should be same across all line items of the document')):
                if f[fld] != L[fld]: E.append((L, msg)); break
        if L['dtype'] in (CN, DN):
            nk = (L['stin'], L['inum'], fy(L['idt']))
            if nk in notes and notes[nk] != L['dtype']: E.append((L, 'Credit note and debit note with the same number from the same supplier'))
            notes.setdefault(nk, L['dtype'])
        dk = (L['stin'], L['dtype'], L['inum'], fy(L['idt']), str(L['hsn']), num(L['rate']) if L['rate'] is not None else '', L['cat'])
        if dk in dup: E.append((L, 'Inward Invoice with Duplicate Entry in row Number %s' % dup[dk]['row']))
        else: dup[dk] = L
    doc = {}; notes = {}; dup = {}
    for L in outs:
        if L['idt'] is None: continue
        k = (L['dtype'], L['inum'], fy(L['idt']))
        f = doc.get(k)
        if f is None: doc[k] = L
        elif f['idt'] != L['idt']: E.append((L, 'Outward Invoice date inconsistency identified for the same invoice number. Please ensure a uniform invoice date'))
        elif f['ostype'] != L['ostype']: E.append((L, 'Outward Type should be same across all line items of the document'))
        if L['dtype'] in (CN, DN):
            nk = (L['inum'], fy(L['idt']))
            if nk in notes and notes[nk] != L['dtype']: E.append((L, 'Credit note and debit note with the same number'))
            notes.setdefault(nk, L['dtype'])
        dk = (L['dtype'], L['inum'], fy(L['idt']), str(L['hsn']), num(L['rate']) if L['rate'] is not None else '')
        if dk in dup: E.append((L, 'Outward Invoice with Duplicate Entry in row Number %s' % dup[dk]['row']))
        else: dup[dk] = L
    return E

def finalize(head, ins, outs):
    """apply what the utility fills by itself, number the rows, run every check. -> list of problems"""
    for L in ins:
        if L['istype'] in SELF_GSTIN: L['stin'] = head['gstin']
        if '/' in (L['name'] or '') or '"' in (L['name'] or ''):   # the utility does not accept / or " in a supplier name
            L['name'] = L['name'].replace('/', '-').replace('"', ''); L['notes'].append('Supplier name: "/" changed to "-" (the utility does not accept / or ")')
        for f in ('stin', 'name', 'inum', 'port', 'p2b'): L[f] = str(L[f] or '').strip().upper()
        if L['istype'] in NO_2B_PERIOD and not L['p2b']: L['p2b'] = 'NA'
        L['ttax'] = total_tax(L)
        if L['elg'] == 'No': L['amt'] = 0.0
    for L in outs:
        L['inum'] = str(L['inum'] or '').strip().upper()
        if L['ostype'] == 'B2C-Small': L['inum'], L['idt'], L['dtype'] = B2C_SMALL_NO, B2C_SMALL_DT, DOC
    n = max(len(ins), len(outs))
    for k in range(n):          # inward and outward lines share the sheet rows, side by side
        if k < len(ins): ins[k]['row'] = k + 20; ins[k]['sno'] = k + 1
        if k < len(outs): outs[k]['row'] = k + 20; outs[k]['sno'] = k + 1
    P = [dict(row='-', side='Header', doc='', msg=m) for m in check_header(head)]
    if n > MAX_ROWS: P.append(dict(row='-', side='Header', doc='', msg='More than %d rows: split the claim into several utility files (only the last file carries the reversal)' % MAX_ROWS))
    for L in ins:
        for m in check_in(L, head['gstin'], head['t']): P.append(dict(row=L['row'], side='Inward', doc=L['inum'], gstin=L['stin'], msg=m))
    for L in outs:
        for m in check_out(L, head['t']): P.append(dict(row=L['row'], side='Outward', doc=L['inum'], gstin=L.get('ctin', ''), msg=m))
    bad = {id(x) for x in ins + outs if any(p['row'] == x['row'] and p['side'] == ('Inward' if x['side'] == 'in' else 'Outward') for p in P)}
    for L, m in cross_checks([x for x in ins if id(x) not in bad], [x for x in outs if id(x) not in bad]):
        P.append(dict(row=L['row'], side='Inward' if L['side'] == 'in' else 'Outward', doc=L['inum'], gstin=L.get('stin') or L.get('ctin', ''), msg=m))
    return P

# ---------------------------------------------------------------- JSON (layout of the utility's createJsonFile, version 3.0)
def to_json(head, ins, outs):
    q = json.dumps; docs = collections.OrderedDict(); odocs = collections.OrderedDict()
    for L in ins:
        d = L['idt'].strftime('%d-%m-%Y'); k = (L['stin'], L['dtype'].upper(), L['inum'], d)
        if k not in docs:
            s = '"istype":%s,"stin":%s,"supNm":%s,"idtype":%s,"inum":%s' % (q(L['istype']), q(L['stin']), q(L['name']), q(L['dtype']), q(L['inum']))
            if L['port']: s += ',"portcd":%s' % q(L['port'])
            s += ',"idt":%s' % q(d)
            if L['istype'] not in NO_2B_PERIOD: s += ',"rtnprd2B":%s' % q(L['p2b'])
            docs[k] = [s, []]
        h = ('"hnum":%s,"txRt":%s,"txVal":%s' % (q(str(L['hsn'])), num(L['rate']), num(L['val']))) if L['istype'] != T_ISD else '"txVal":%s' % num(L['val'])
        h += ',"iamt":%s,"camt":%s,"samt":%s,"cess":%s,"ttaxpd":%s,"catgry":%s,"itcavl":%s,"itcelg":%s,"itcamt":%s' % (
            num(L['iamt']), num(L['camt']), num(L['samt']), num(L['cess']), num(L['ttax']), q(L['cat']), q(L['blk']), q(L['elg']), num(L['amt']))
        docs[k][1].append('{' + h + '}')
    for L in outs:
        d = L['idt'].strftime('%d-%m-%Y'); k = (L['dtype'].upper(), L['inum'], d)
        if k not in odocs: odocs[k] = ['"ostype":%s,"odtype":%s,"oinum":%s,"oidt":%s' % (q(L['ostype']), q(L['dtype']), q(L['inum']), q(d)), []]
        odocs[k][1].append('{"hnum":%s,"txRt":%s,"txVal":%s,"iamt":%s,"samt":%s,"camt":%s,"cess":%s}' % (
            q(str(L['hsn'])), num(L['rate']), num(L['val']), num(L['iamt']), num(L['samt']), num(L['camt']), num(L['cess'])))
    items = []; sno = 1
    for s, h in docs.values(): items.append('{"sno":"%d",%s,"hsn":[%s]}' % (sno, s, ','.join(h))); sno += 1
    for s, h in odocs.values(): items.append('{"sno":"%d",%s,"ohsn":[%s]}' % (sno, s, ','.join(h))); sno += 1
    rv = lambda v: '{"tolIGST":%s,"tolCGST":%s,"tolSGST":%s,"tolCess":%s}' % tuple(q(format(float(x), '.2f')) for x in v)
    return '{"gstin":%s,"fromFp":%s,"toFp":%s,"refundRsn":"INVITC","version":"%s","rvslData":{"rvslCGST":%s,"rvslOthr":%s},"stmt01A":[%s]}' % (
        q(head['gstin']), q(head['f']), q(head['t']), VERSION, rv(head['rvsl']), rv(head['rvsl_oth']), ','.join(items))

# ---------------------------------------------------------------- the whole run
def detect(path):
    """('2B'|'1'|'preg'|'sreg'|'tool', gstin, period)"""
    low = path.lower()
    if low.endswith('.xlsx'):
        try:
            wb = W.from_path(path)
            if '_tool' in wb.sheet_names: return 'tool', None, None
        except Exception: pass
        r = is_register(path)
        if r: return ('preg' if r == 'purchase' else 'sreg'), None, None
    k, g, p = gst1a.classify(path)
    return k, g, p

def run(paths, rvsl=(0, 0, 0, 0), rvsl_oth=(0, 0, 0, 0), opts=None, settings=None):
    opts = opts or {}; settings = settings or {}
    info = []; f2b = []; fg1 = []; preg = []; sreg = []; tool = []; ids = set(); per2 = []; per1 = []; msgs = []
    for p in paths:
        try: k, g, fp = detect(p)
        except Exception as e: msgs.append('Could not read %s: %s' % (os.path.basename(p), e)); continue
        info.append(({'2B': 'GSTR-2B', '1': 'GSTR-1', 'preg': 'Purchase register', 'sreg': 'Sales register', 'tool': 'Edited Statement 1A (this tool)'}[k], os.path.basename(p), g or '', fp or ''))
        {'2B': f2b, '1': fg1, 'preg': preg, 'sreg': sreg, 'tool': tool}[k].append((p, fp))
        if g: ids.add(g)
        if k == '2B': per2.append(fp)
        if k == '1': per1.append(fp)
    if tool: return rerun(tool[0][0], info)
    if len(ids) > 1: msgs.append('The files belong to different GSTINs: %s' % ', '.join(sorted(ids)))
    if not f2b: msgs.append('No GSTR-2B file uploaded')
    if not fg1: msgs.append('No GSTR-1 file uploaded')
    if msgs: return dict(info=info, problems=[dict(row='-', side='Files', doc='', msg=m) for m in msgs], ins=[], outs=[], review=[], json=None, held=[])
    gstin = ids.pop(); allp = sorted(set(per1 + per2), key=lambda s: (s[2:], s[:2]))
    head = dict(gstin=gstin, f=opts.get('f') or allp[0], t=opts.get('t') or allp[-1], rvsl=list(rvsl), rvsl_oth=list(rvsl_oth))
    review = []
    if sorted(per1) != sorted(per2): review.append(dict(kind='Months differ', side='Files', gstin='', doc='', date=None,
                                                         detail='GSTR-2B months %s, GSTR-1 months %s' % (sorted(per2), sorted(per1))))
    # inward
    b2b = []; held = []
    for p, fp in f2b:
        a, e = gst1a.read_2b(p)
        for r in a:
            r['p2b'] = fp
            if r['src'] == 'B2B': b2b.append(r)
            elif r['src'] == 'CDNR' and opts.get('notes'): b2b.append(r)
        held += e
    reg = [x for p, _ in preg for x in read_register(p)]
    if not preg: review.append(dict(kind='No purchase register uploaded', side='Purchase', gstin='', doc='', date=None,
                                    detail='HSN, rate and category cannot be filled for purchases. Upload the Tally purchase register (HSN-wise).'))
    ins = build_inward([r for r in b2b if 'dtype' not in r], reg, settings, review)
    for r in [r for r in b2b if 'dtype' in r]:          # purchase notes (only when switched on)
        ig, cg, sg = split_tax(r['iamt'], r['camt'], r['samt'])
        ins.append(in_line(istype=T_RCMR if r['rcm'] else T_REG, stin=r['stin'], name=(r.get('name') or '').upper(), dtype=r['dtype'], inum=r['inum'],
                           idt=r['idt'], p2b=p2b(r['p2b']), val=r['val'], iamt=ig, camt=cg, samt=sg, rate=rate_of(r['val'], r['iamt'] + r['camt'] + r['samt']),
                           status='note - HSN and category to fill', src='GSTR-2B notes'))
    apply_eligibility(ins, settings)
    # outward
    g1s = []
    for p, fp in fg1:
        if p.lower().endswith('.json'): g1s.append(read_gstr1_lines(p))
        else: review.append(dict(kind='GSTR-1 Excel not used for the new format', side='Sales', gstin='', doc=os.path.basename(p), date=None,
                                  detail='Upload the GSTR-1 JSON: the new format needs the rate of each item line.'))
    sr = [x for p, _ in sreg for x in read_register(p)]
    if not sreg: review.append(dict(kind='No sales register uploaded', side='Sales', gstin='', doc='', date=None,
                                    detail='HSN for sales is taken from the GSTR-1 HSN summary only where one code has that rate; the rest stay blank. Upload the Tally sales register (HSN-wise).'))
    outs = build_outward(g1s, sr, opts, review)
    for p, fp in fg1:      # GSTR-1 sections the tool does not enter (amendments, exports, nil, advances, notes when off ...)
        if not p.lower().endswith('.json'): continue
        _, e, _, _ = gst1a.read_gstr1_json(p)
        held += [x for x in e if x['src'] != 'GSTR-1 B2CS']
        if not opts.get('notes'):
            j = json.load(open(p))
            for b in j.get('cdnr', []):
                for nt in b['nt']:
                    tv = r2(sum(i['itm_det'].get('txval', 0) for i in nt['itms']))
                    held.append(gst1a._entry('GSTR-1 cdnr', side='Sales', kind='Credit/debit note issued to a buyer', stin=b.get('ctin', ''), inum=nt['nt_num'],
                                             idt=gst1a.pdt(nt['nt_dt']), val=tv, iamt=r2(sum(i['itm_det'].get('iamt', 0) for i in nt['itms'])),
                                             camt=r2(sum(i['itm_det'].get('camt', 0) for i in nt['itms'])), samt=r2(sum(i['itm_det'].get('samt', 0) for i in nt['itms'])),
                                             action='Not entered: credit/debit notes are ignored (CA instruction)', ask='CA said ignore notes. Still right for this note?'))
    problems = finalize(head, ins, outs)
    for e in held:
        s_ = e.get('src', '')
        if s_ in ('B2B-CDNR', 'B2B-CDNRA', 'B2B-DNR', 'B2B-DNRA') and not opts.get('notes'): e['action'] = 'Not entered: credit/debit notes are ignored (CA instruction)'
        elif 'Reversal' in s_: e['action'] = 'Left out: ITC reversal (credit cannot be claimed)'
        elif 'Rejected' in s_: e['action'] = 'Left out: ITC rejected'
        elif s_ == 'B2BA': e['action'] = 'Not entered: the original invoice stays in the claim; this amendment is not applied'
        elif str(e.get('itc', '')).strip().lower() in ('no', 'temporarily not available'): e['action'] = 'Left out: 2B says ITC not available'
        else: e.setdefault('action', 'Not entered: needs a CA decision')
    held_rows = [gst1a.norm_exc(e) for e in held if not (e.get('src') == 'B2B-CDNR' and opts.get('notes') and str(e.get('itc', '')).lower() == 'yes')]
    if not any(v for v in list(rvsl) + list(rvsl_oth) if float(v)):
        review.append(dict(kind='Reversal boxes are 0', side='Header', gstin='', doc='', date=None,
                           detail='Enter the GSTR-3B Table 4(B)(1) and 4(B)(2) amounts if there were reversals in these months.'))
    learned = learn(ins, settings)
    return dict(info=info, head=head, ins=ins, outs=outs, problems=problems, review=review, held=held_rows, learned=learned,
                json=None if problems else to_json(head, ins, outs), opts=opts)

def learn(ins, settings):
    """what the tool can remember for next month: supplier -> (HSN, rate, stock group) seen in matched lines"""
    mem = collections.defaultdict(collections.Counter)
    for g, c in (settings.get('supplier_hsn') or {}).items():
        for k, v in c.items(): mem[g][k] += v
    for L in ins:
        if L['status'].startswith('matched') and L['hsn']: mem[L['stin']][json.dumps([L['hsn'], L['rate'], L['cat']])] += 1
    return dict(settings, supplier_hsn={g: dict(c) for g, c in mem.items()})

# ---------------------------------------------------------------- Excel (utility layout, so rows can be pasted into the utility)
IN_HEAD = ['Sr. No.*', 'Type of Inward Supply*', 'GSTIN of Supplier/ Self GSTIN*', 'Name of Supplier*', 'Type of Document*', 'No./B/E No.*', 'Port Code',
           'Date* (dd-mm-yyyy)', 'HSN/SAC', 'Tax Rate', 'Category of Inward Supplies*', 'Taxable Value*', 'Integrated Tax', 'Central Tax', 'State/UT Tax', 'Cess',
           'Total Tax Paid* (13+14+15+16)', 'Whether ITC Not Available Under Section 17(5)*', 'Eligible for ITC*', 'Amount of Eligible ITC*',
           'GSTR-2B Return Period* (mm-yyyy) or NA']
OUT_HEAD = ['Type of Outward Supply*', 'Type of Document*', 'No.*', 'Date* (dd-mm-yyyy)', 'HSN/SAC*', 'Taxable Value*', 'Tax Rate*', 'Integrated Tax', 'Central Tax',
            'State/UT Tax', 'Cess']
def _v(x): return '' if x is None else x
def to_excel(res, path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    H = Font(bold=True, color='FFFFFF'); F = PatternFill('solid', fgColor='1F3A5F'); BAD = PatternFill('solid', fgColor='FDECEC'); CHK = PatternFill('solid', fgColor='FFF4E5')
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Statement 1A'
    h = res['head']
    ws.append(['GSTIN', h['gstin']]); ws.append(['From Return Period (mmyyyy)', h['f']]); ws.append(['To Return Period (mmyyyy)', h['t']])
    ws.append(['', 'Integrated Tax', 'Central Tax', 'State/UT Tax', 'Cess'])
    ws.append(['Reversal as per Rules 38, 42 & 43 and Section 17(5) in GSTR-3B'] + [float(x) for x in h['rvsl']])
    ws.append(['Reversals - Others in GSTR-3B'] + [float(x) for x in h['rvsl_oth']])
    ws.append(['Rows below are in the utility\'s column order (A to AF): they can be pasted into the offline utility at row 20 to run its own validation. Columns AG onwards are notes from this tool.'])
    ws.append([]); top = ws.max_row + 1
    ws.append(IN_HEAD + OUT_HEAD + ['Problem (utility rule)', 'Inward: how filled', 'Inward: notes', 'Outward: how filled', 'Outward: notes'])
    for c in ws[top]: c.font = H; c.fill = F; c.alignment = Alignment(wrap_text=True, vertical='top')
    pb = collections.defaultdict(list)
    for p in res['problems']: pb[(p['row'], p['side'])].append(p['msg'])
    ins, outs = res['ins'], res['outs']
    for k in range(max(len(ins), len(outs))):
        L = ins[k] if k < len(ins) else None; O = outs[k] if k < len(outs) else None
        row = [k + 1]
        row += [L['istype'], L['stin'], L['name'], L['dtype'], L['inum'], L['port'], L['idt'].strftime('%d-%m-%Y') if L['idt'] else '', L['hsn'], _v(L['rate']), L['cat'],
                L['val'], _v(L['iamt']), _v(L['camt']), _v(L['samt']), _v(L['cess']), _v(L.get('ttax')), L['blk'], L['elg'], _v(L['amt']), L['p2b']] if L else [''] * 20
        row += [O['ostype'], O['dtype'], O['inum'], O['idt'].strftime('%d-%m-%Y') if O['idt'] else '', O['hsn'], O['val'], _v(O['rate']), _v(O['iamt']), _v(O['camt']),
                _v(O['samt']), _v(O['cess'])] if O else [''] * 11
        msg = pb.get((k + 20, 'Inward'), []) + pb.get((k + 20, 'Outward'), [])
        row += ['; '.join(msg), L['status'] if L else '', '; '.join(L['notes']) if L else '', O['status'] if O else '', '; '.join(O['notes']) if O else '']
        ws.append(row)
        if msg:
            for c in ws[ws.max_row]: c.fill = BAD
        elif (L and L['notes']) or (O and O['notes']):
            for c in ws[ws.max_row][32:]: c.fill = CHK
    last = ws.max_row
    for col, lst in (('B', IN_TYPES), ('E', DOC_TYPES), ('K', CATS), ('R', YNP), ('S', YNP), ('V', OUT_TYPES), ('W', DOC_TYPES)):
        dv = DataValidation(type='list', formula1='"%s"' % ','.join(lst), allow_blank=True)
        if col == 'B': dv = DataValidation(type='list', formula1="=Lists!$A$1:$A$8", allow_blank=True)
        ws.add_data_validation(dv); dv.add('%s%d:%s%d' % (col, top + 1, col, max(last, top + 1) + 200))
    ws.freeze_panes = ws.cell(row=top + 1, column=3)
    widths = [6, 34, 18, 26, 18, 16, 8, 11, 10, 6, 13, 13, 11, 11, 11, 8, 11, 10, 9, 11, 10, 10, 18, 16, 11, 10, 13, 6, 11, 11, 11, 8, 50, 26, 50, 26, 40]
    for i, w in enumerate(widths, 1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ls = wb.create_sheet('Lists'); [ls.append([t]) for t in IN_TYPES]; ls.sheet_state = 'hidden'
    # problems
    s = wb.create_sheet('Problems', 1); s.append(['Sheet row (utility row no.)', 'Side', 'Supplier/buyer GSTIN', 'Document', 'Problem (utility message)'])
    for c in s[1]: c.font = H; c.fill = F
    for p in res['problems']: s.append([p['row'], p['side'], p.get('gstin', ''), p['doc'], p['msg']])
    if not res['problems']: s.append(['', '', '', '', 'No problems - every line passes the utility rules'])
    for i, w in enumerate([12, 10, 18, 18, 100], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    # review
    s = wb.create_sheet('For review', 2); s.append(['What', 'Side', 'GSTIN', 'Document', 'Date', 'Detail', 'Decision', 'Notes'])
    for c in s[1]: c.font = H; c.fill = F
    for r in res['review']: s.append([r['kind'], r['side'], r['gstin'], r['doc'], r['date'].strftime('%d-%m-%Y') if r.get('date') else '', r['detail'], '', ''])
    for i, w in enumerate([40, 10, 18, 18, 11, 100, 16, 30], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    s.auto_filter.ref = 'A1:H%d' % max(2, s.max_row)
    # held (2B / GSTR-1 rows the tool does not enter)
    s = wb.create_sheet('Not entered (CA)', 3)
    s.append(['Source sheet', 'What it is', 'GSTIN', 'Name', 'Document', 'Date', 'Taxable value', 'IGST', 'CGST', 'SGST', 'Cess', 'What happened', 'Question for the CA', 'CA decision'])
    for c in s[1]: c.font = H; c.fill = F
    for d in res['held']:
        s.append([d['src'], d['kind'], d['stin'], d['name'], d['inum'], d['idt'].strftime('%d-%m-%Y') if d['idt'] else '', d['val'], d['iamt'], d['camt'], d['samt'], d['cess'],
                  d['action'] + ('. ' + d['note'] if d['note'] else ''), d['ask'], ''])
    for i, w in enumerate([16, 30, 17, 24, 16, 11, 13, 11, 11, 11, 8, 50, 50, 16], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    # totals
    t = wb.create_sheet('Totals')
    sgn = lambda L: -1 if L['dtype'] == CN else 1
    tin = lambda f: r2(sum(sgn(L) * (L[f] or 0) for L in ins)); tout = lambda f: r2(sum(sgn(L) * (L[f] or 0) for L in outs))
    t.append(['', 'Taxable value', 'IGST', 'CGST', 'SGST', 'Cess', 'Eligible ITC'])
    t.append(['Inward', tin('val'), tin('iamt'), tin('camt'), tin('samt'), tin('cess'), tin('amt')])
    t.append(['Outward', tout('val'), tout('iamt'), tout('camt'), tout('samt'), tout('cess')])
    t.append([]); t.append(['Lines', 'Inward', len(ins), 'Outward', len(outs), 'Problems', len(res['problems'])])
    m = wb.create_sheet('_tool'); m.append(['stmt1a_v3', VERSION, json.dumps(res.get('opts') or {})]); m.sheet_state = 'hidden'
    wb.save(path)

# ---------------------------------------------------------------- re-upload of the edited Excel: read it back, check again, write JSON
def rerun(path, info=None):
    wb = W.from_path(path); rows = wb.get_sheet_by_name('Statement 1A').to_python()
    g = lambda i: str(rows[i][1]).strip()
    num_ = lambda x: None if str(x).strip() == '' else gst1a.n(x)
    def s(x):
        x = str(x).strip(); return x[:-2] if x.endswith('.0') and x[:-2].isdigit() else x
    head = dict(gstin=g(0), f=s(rows[1][1]).zfill(6), t=s(rows[2][1]).zfill(6), rvsl=[str(x) for x in rows[4][1:5]], rvsl_oth=[str(x) for x in rows[5][1:5]])
    top = next(i for i, r in enumerate(rows) if str(r[0]).startswith('Sr. No.'))
    ins = []; outs = []
    for r in rows[top + 1:]:
        r = list(r) + [''] * (40 - len(r))
        if str(r[1]).strip():
            ins.append(in_line(istype=str(r[1]).strip(), stin=s(r[2]), name=str(r[3]).strip(), dtype=str(r[4]).strip(), inum=s(r[5]), port=s(r[6]), idt=gst1a._d(r[7]),
                               hsn=s(r[8]), rate=num_(r[9]), cat=str(r[10]).strip(), val=num_(r[11]), iamt=num_(r[12]), camt=num_(r[13]), samt=num_(r[14]),
                               cess=num_(r[15]) or 0.0, blk=str(r[17]).strip(), elg=str(r[18]).strip(), amt=num_(r[19]), p2b=s(r[20]), status=str(r[33]).strip() or 'edited',
                               notes=[x for x in str(r[34]).split('; ') if x]))
        if str(r[21]).strip():
            outs.append(out_line(ostype=str(r[21]).strip(), dtype=str(r[22]).strip(), inum=s(r[23]), idt=gst1a._d(r[24]), hsn=s(r[25]), val=num_(r[26]), rate=num_(r[27]),
                                 iamt=num_(r[28]), camt=num_(r[29]), samt=num_(r[30]), cess=num_(r[31]) or 0.0, status=str(r[35]).strip() or 'edited',
                                 notes=[x for x in str(r[36]).split('; ') if x]))
    for L in ins:   # eligible amount follows the edited values where the user left it blank
        if L['elg'] == 'Yes' and L['amt'] is None: L['amt'] = total_tax(L)
    problems = finalize(head, ins, outs)
    return dict(info=info or [], head=head, ins=ins, outs=outs, problems=problems, review=[], held=[], learned=None,
                json=None if problems else to_json(head, ins, outs), opts={}, edited=True)

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Statement 1A (utility v3.0): GSTR-2B + GSTR-1 + Tally registers -> JSON + Excel')
    ap.add_argument('files', nargs='+'); ap.add_argument('-o', '--out', default='stmt1a')
    ap.add_argument('--rvsl', default='0,0,0,0', help='GSTR-3B 4(B)(1): IGST,CGST,SGST,Cess'); ap.add_argument('--rvsl-oth', default='0,0,0,0', help='GSTR-3B 4(B)(2)')
    ap.add_argument('--include-notes', action='store_true'); ap.add_argument('--include-b2cs', action='store_true'); ap.add_argument('--settings')
    a = ap.parse_args()
    st = json.load(open(a.settings)) if a.settings and os.path.exists(a.settings) else {}
    res = run(a.files, a.rvsl.split(','), a.rvsl_oth.split(','), dict(notes=a.include_notes, b2cs=a.include_b2cs), st)
    for i in res['info']: print('  %-30s %s' % (i[0], i[1]))
    print('Inward lines %d | Outward lines %d | Problems %d | For review %d | Not entered (CA) %d' % (len(res['ins']), len(res['outs']), len(res['problems']), len(res['review']), len(res['held'])))
    for p in res['problems'][:15]: print('   row %s %s %s: %s' % (p['row'], p['side'], p['doc'], p['msg']))
    if res.get('head'): to_excel(res, a.out + '.xlsx'); print('Excel:', a.out + '.xlsx')
    if res['json']: open(a.out + '.json', 'w').write(res['json']); print('JSON:', a.out + '.json')
    else: print('JSON not written - fix the problems (edit the Excel and run it again: python3 stmt1a_v3.py %s.xlsx)' % a.out)
    if a.settings and res.get('learned'): json.dump(res['learned'], open(a.settings, 'w'), indent=1)
