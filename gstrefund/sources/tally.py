"""Read a Tally HSN-wise purchase or sales register into standard fields (invoice no., date, GSTIN, item, stock group, HSN, rate, amounts).
Another accounting package can be added as its own reader that returns the same fields."""
from python_calamine import CalamineWorkbook as W
import os
import re
from ..common import _d, n, rate_of

COLS = {'vno': ['voucher no'], 'vdt': ['voucher date'], 'inum': ['inv/ref no', 'supplier invoice no', 'reference no', 'invoice no', 'bill no'],
        'idt': ['inv/ref date', 'supplier invoice date', 'reference date', 'invoice date', 'bill date'],
        'party': ['party name', 'particulars', 'supplier', 'customer'], 'gstin': ['gstin'], 'item': ['stock item', 'item name', 'item'],
        'group': ['stock group', 'group', 'ledger'], 'hsn': ['hsn'], 'val': ['amount', 'taxable value', 'taxable'],
        'sgst_r': ['sgst %', 'sgst rate'], 'sgst': ['sgst amt', 'sgst amount'], 'cgst_r': ['cgst %', 'cgst rate'], 'cgst': ['cgst amt', 'cgst amount'],
        'igst_r': ['igst %', 'igst rate'], 'igst': ['igst amt', 'igst amount'], 'cess': ['cess amt', 'cess amount'], 'rate': ['gst rate', 'tax rate', 'rate'], 'scode': ['state code']}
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
def _txt(c):
    """a cell as text; a whole number stored as a number reads 105, not 105.0"""
    if isinstance(c, float) and c == int(c): return str(int(c))
    return str(c).strip()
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
            ig, cg, sg = n(g(r, 'igst')), n(g(r, 'cgst')), n(g(r, 'sgst'))
            if 'rate' in m and str(g(r, 'rate')).strip(): rt = n(g(r, 'rate'))
            elif ig or str(g(r, 'igst_r')).strip(): rt = n(g(r, 'igst_r'))
            else: rt = n(g(r, 'cgst_r')) + n(g(r, 'sgst_r'))
            val = n(g(r, 'val'))
            if not rt and (ig or cg or sg): rt = rate_of(val, ig + cg + sg)
            out.append(dict(inum=_txt(g(r, 'inum')), vno=_txt(g(r, 'vno')), idt=_d(g(r, 'idt')) or _d(g(r, 'vdt')),
                            party=party, gstin=str(g(r, 'gstin')).strip().upper(), item=str(g(r, 'item')).strip(),
                            group=str(g(r, 'group')).replace('\x04', '').strip(), hsn=hsn, rate=rt, val=val, igst=ig, cgst=cg, sgst=sg,
                            cess=n(g(r, 'cess')), scode=str(g(r, 'scode')).replace('.0', '').strip(), file=os.path.basename(path)))
    return out
def repeated_lines(lines):
    """voucher lines that appear more than once, identical in every column (often a line entered twice in Tally).
    -> list of (first line, how many times)"""
    import collections
    keys = ('vno', 'inum', 'idt', 'party', 'gstin', 'item', 'group', 'hsn', 'rate', 'val', 'igst', 'cgst', 'sgst', 'cess', 'file')
    c = collections.OrderedDict()
    for x in lines:
        k = tuple(x.get(f) for f in keys)
        if k in c: c[k][1] += 1
        else: c[k] = [x, 1]
    return [(x, n) for x, n in c.values() if n > 1]
