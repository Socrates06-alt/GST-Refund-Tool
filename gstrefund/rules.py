"""The tool's own rules (to be confirmed by the CA): category from the stock group, 17(5) hints, eligibility, and what is remembered per client."""
import collections
import json
import re
from .common import P2B_RE, SERVICES_FROM, total_tax

BLOCKED_WORDS = ['motor car', 'car ', 'vehicle', 'food', 'beverage', 'catering', 'canteen', 'restaurant', 'hotel', 'club', 'gym',
                 'fitness', 'beauty', 'cosmetic', 'health insurance', 'life insurance', 'travel', 'tour', 'gift', 'construction',
                 'civil work', 'building', 'works contract']
def category_of(group, item, settings, hsn=''):
    h = re.sub(r'\D', '', str(hsn or ''))
    if h.startswith('99'): return 'Input Services', 'SAC %s (codes starting 99 are services)' % h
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
def learn(ins, settings):
    """what the tool can remember for next month: supplier -> (HSN, rate, stock group) seen in matched lines"""
    mem = collections.defaultdict(collections.Counter)
    for g, c in (settings.get('supplier_hsn') or {}).items():
        for k, v in c.items(): mem[g][k] += v
    for L in ins:
        if L['status'].startswith('matched') and L['hsn']: mem[L['stin']][json.dumps([L['hsn'], L['rate'], L['cat']])] += 1
    return dict(settings, supplier_hsn={g: dict(c) for g, c in mem.items()})
