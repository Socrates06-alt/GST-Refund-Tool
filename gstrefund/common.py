"""Shared pieces: the utility's dropdown lists and formats, number/date helpers, and the 1A line layouts."""
import datetime as dt
import re

def pdt(s):
    s=str(s).strip()
    for f in ('%d/%m/%Y','%d-%m-%Y','%d-%b-%Y','%d-%b-%y','%Y-%m-%d'):
        try: return dt.datetime.strptime(s,f).date()
        except: pass
def n(v):
    try: return round(float(v),2)
    except: return 0.0
def norm(s): return re.sub(r'[^A-Z0-9]','',str(s).upper())
def _d(x):
    if isinstance(x,(dt.datetime,)): return x.date()
    if isinstance(x,dt.date): return x
    return pdt(x)
VERSION = '3.0'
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
    return re.sub(r'(?<![0-9])0+(?=[0-9])', '', norm(s))
def rate_of(val, tax):
    if not val: return None
    r = tax / val * 100
    for s in (0, 0.1, 0.25, 1, 1.5, 3, 5, 6, 7.5, 12, 18, 28, 40):
        if abs(r - s) < 0.06: return s
    return round(r, 2)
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
def _alloc(total, weights):
    """split an amount over lines by weight, rounding so the parts add up exactly"""
    sw = sum(weights)
    if not sw: weights = [1] * len(weights); sw = len(weights)
    parts = [r2(total * w / sw) for w in weights]
    parts[max(range(len(parts)), key=lambda i: weights[i])] += r2(total - sum(parts))
    return [r2(p) for p in parts]
