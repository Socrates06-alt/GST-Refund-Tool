"""The tool's own rules (to be confirmed by the CA): category from the stock group, 17(5) hints, eligibility, and what is remembered per client."""
import collections
import json
import re
from .common import P2B_RE, SERVICES_FROM, total_tax

BLOCKED_WORDS = ['motor car', 'car ', 'vehicle', 'food', 'beverage', 'catering', 'canteen', 'restaurant', 'hotel', 'club', 'gym',
                 'fitness', 'beauty', 'cosmetic', 'health insurance', 'life insurance', 'travel', 'tour', 'gift', 'construction',
                 'civil work', 'building', 'works contract']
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
                m, y = int(L['p2b'][:2]), int(L['p2b'][3:]); ok = (y, m) >= SERVICES_FROM; basis = '2B period'
            elif L.get('idt'):      # no 2B period (reverse charge - unregistered, import of services): the invoice month
                ok = (L['idt'].year, L['idt'].month) >= SERVICES_FROM; basis = 'invoice month'
            else: basis = '2B period'
            L['elg'], L['amt'] = ('Yes', tt) if ok else ('No', 0.0)
            L['notes'].append('Input services: counted only for credit availed on or after 1 Nov 2026 (%s used as the date availed)' % basis)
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

def hsn_ok(h): return str(h).isdigit() and len(str(h)) in (4, 6, 8)
def apply_hsn_fix(reg, settings):
    """HSN typed on the page for a supplier (by GSTIN, or by party name when there is no GSTIN) fills register lines whose HSN is blank or invalid"""
    fix = settings.get('supplier_hsn_fix') or {}
    for x in reg:
        f = fix.get(x['gstin']) or fix.get('party:' + x['party'].strip().upper())
        if f and f.get('hsn') and not hsn_ok(x['hsn']): x['hsn'] = f['hsn']; x['hsn_fix'] = True
    return reg

# the tool's own rules - each one is shown to the CA until confirmed for the client (confirmations are kept per GSTIN)
RULES = [
    ('capital_goods', 'Capital goods are not counted for the refund: Eligible for ITC = No, amount 0.'),
    ('services_date', 'Input services count only for credit availed on or after 1 Nov 2026. The 2B period is used as the date the credit was availed '
                      '(the invoice month where there is no 2B period: reverse charge - unregistered, import of services).'),
    ('blocked_default', 'Section 17(5) is set to No on every line. The tool only hints from item and stock group names (car, food, travel ...).'),
    ('group_words', 'Category from the Tally stock group: names with asset / capital / machinery = Capital Goods, service / expense = Input Services, '
                    'anything else = Inputs (unless set on the stock group page).'),
    ('isd_category', 'Credit from an Input Service Distributor (ISD) is entered as Input Services.'),
    ('hsn_category', 'Where no Tally stock group gives the category (2B items entered on a CA decision, HSN typed on the page): '
                     'HSN/SAC chapter 99 = Input Services, anything else = Inputs.'),
    ('rcm_tax', 'Purchases without GSTIN entered on a CA decision: if the Tally line has no tax, the tax is taxable value x rate; '
                'within the state (CGST + SGST) when the register state code is your state or blank, otherwise IGST; import of services is IGST.'),
    ('tolerance', '2B and the purchase register are taken to agree when each amount (taxable value, IGST, CGST, SGST, cess) differs by Rs 1 or less.'),
]
def rules_review(settings):
    ok = settings.get('rules_confirmed') or {}
    return [dict(kind='Tool rule not yet confirmed by the CA', side='Rules', gstin='', doc=k, date=None, detail=t) for k, t in RULES if k not in ok]
