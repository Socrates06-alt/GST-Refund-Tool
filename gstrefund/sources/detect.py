"""Look inside an uploaded file and say what it is: GSTR-2B, GSTR-1, purchase register, sales register, or an edited Excel from this tool."""
from python_calamine import CalamineWorkbook as W
import json
from ..sources.gstr1 import read_gstr1
from ..sources.gstr2b import detect_2b
from ..sources.tally import is_register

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
    k, g, p = classify(path)
    return k, g, p
