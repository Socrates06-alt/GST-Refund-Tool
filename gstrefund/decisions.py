"""CA decisions.

Every item the tool does not enter by itself becomes a card for the CA:
  - 2B items from sheets other than B2B (notes, amendments, ISD, imports, SEZ, e-commerce, sheets the tool does not know),
    when 2B does not already say the credit is not available;
  - B2B invoices that 2B marks as SEZ supplies;
  - purchases in the register without a GSTIN (reverse charge from unregistered persons, import of services).
The CA picks Enter or Leave out, and can Edit the values first. Decisions are kept per client (by GSTIN), keyed by the
document, so a decision made once is used again on the next run.
"""
import collections
import hashlib
from .common import (CN, DN, DOC, IGST_ONLY, NO_2B_PERIOD, T_IMPG, T_IMPS, T_ISD, T_RCMR, T_RCMU, T_REG, T_SEZG, T_SEZS,
                     _d, in_line, norm, p2b, r2, rate_of, split_tax)

NOTE_SHEETS = ('B2B-CDNR', 'B2B-CDNRA', 'B2B-DNR', 'B2B-DNRA')
SEZ_SRC = 'B2B (SEZ invoice)'
PARTY_SRC = 'Purchase register (no GSTIN)'
# what Enter makes of each source: (type of inward supply - None means from the reverse-charge flag, match with the purchase register?)
ENTER_AS = {'B2BA': (None, True), 'B2B-CDNR': (None, False), 'B2B-CDNRA': (None, False), 'B2B-DNR': (None, False), 'B2B-DNRA': (None, False),
            'ECO': (T_REG, True), 'ECOA': (T_REG, True), SEZ_SRC: (T_SEZS, True),
            'ISD': (T_ISD, False), 'ISDA': (T_ISD, False), 'IMPG': (T_IMPG, False), 'IMPGA': (T_IMPG, False),
            'IMPGSEZ': (T_SEZG, False), 'IMPGSEZA': (T_SEZG, False)}
EDIT_FIELDS = ('istype', 'dtype', 'name', 'inum', 'idt', 'port', 'hsn', 'rate', 'cat', 'val', 'iamt', 'camt', 'samt', 'cess')
NUM_FIELDS = ('rate', 'val', 'iamt', 'camt', 'samt', 'cess')


def card_id(e):
    if e.get('src') == PARTY_SRC: key = 'party|' + norm(e.get('name'))
    else: key = '|'.join([e.get('src') or '', str(e.get('stin') or '').upper(), norm(e.get('inum')),
                          e['idt'].isoformat() if e.get('idt') else '', '%.2f' % r2(e.get('val') or 0)])
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def needs_card(e):
    """2B says no / rejected / reversal -> only listed. Sales-side (GSTR-1) items are only listed."""
    return e.get('side') != 'Sales' and not str(e.get('action', '')).startswith('Left out')


def default_type(e):
    t, _ = ENTER_AS.get(e['src'], (None, False))
    if t: return t
    return T_RCMR if e.get('rcm') else T_REG


def default_dtype(e):
    t = str(e.get('doc_type') or '').strip().lower()
    if t == 'c' or 'credit' in t: return CN
    if t == 'd' or 'debit' in t or e['src'] in ('B2B-DNR', 'B2B-DNRA'): return DN
    return DOC


def clean_edits(form):
    """values typed on a card -> edits dict (blank fields are left out; numbers and dates parsed)"""
    out = {}
    for f in EDIT_FIELDS:
        v = str(form.get(f, '') or '').strip()
        if v == '': continue
        if f in NUM_FIELDS:
            try: out[f] = float(v.replace(',', ''))
            except ValueError: continue
        elif f == 'idt':
            d = _d(v)
            if d: out[f] = d.isoformat()
        else: out[f] = v.upper() if f in ('inum', 'port', 'name') else v
    return out


def decision_for(e, decisions, opts):
    d = decisions.get(e['card'])
    if d: return d
    if opts.get('notes') and e['src'] in NOTE_SHEETS and str(e.get('itc', '')).strip().lower() == 'yes':
        return dict(action='enter', edits={}, by='notes switch')   # "Enter credit/debit notes" on the upload page
    return None


def make_cards(held, party_groups, decisions, opts):
    """-> cards (for the page and the Excel). Sets e['card'] on each held item that needs a decision."""
    cards = []
    for e in held:
        if not needs_card(e): continue
        e['card'] = card_id(e)
        d = decision_for(e, decisions, opts)
        can = e['src'] in ENTER_AS
        cards.append(dict(id=e['card'], src=e['src'], kind=e.get('kind', ''), stin=e.get('stin', ''), name=e.get('name', ''), inum=e.get('inum', ''),
                          orig_inum=e.get('orig_inum', ''), idt=e.get('idt'), val=e.get('val'), iamt=e.get('iamt'), camt=e.get('camt'), samt=e.get('samt'),
                          cess=e.get('cess'), itc=e.get('itc', ''), port=e.get('port', ''), ask=e.get('ask', ''), note=e.get('note', ''), raw=e.get('raw', ''),
                          period=e.get('p2b_fp', ''), decision=(d or {}).get('action', ''), edits=(d or {}).get('edits', {}), by=(d or {}).get('by', ''),
                          can_enter=can, enter_as=default_type(e) if can else '', dtype=default_dtype(e),
                          help=('Enter makes a 1A row; Edit fills what 2B does not give (HSN, rate, category%s).' % (
                              ', taxable value' if e['src'] in ('ISD', 'ISDA') else ', supplier name' if e['src'] in ('IMPG', 'IMPGA') else '')
                              if can else 'This sheet is not known to the tool: to enter it, fill every field under Edit.')))
    for party, xs in party_groups.items():
        e = dict(src=PARTY_SRC, name=party)
        cid = card_id(e); d = decisions.get(cid)
        vouchers = sorted({x['inum'] or x['vno'] for x in xs})
        cards.append(dict(id=cid, src=PARTY_SRC, kind='Purchase without a GSTIN in the register', stin='', name=party,
                          inum='%d voucher(s): %s' % (len(vouchers), ', '.join(vouchers[:5]) + (' ...' if len(vouchers) > 5 else '')), orig_inum='',
                          idt=min((x['idt'] for x in xs if x['idt']), default=None), val=r2(sum(x['val'] for x in xs)), iamt=r2(sum(x['igst'] for x in xs)),
                          camt=r2(sum(x['cgst'] for x in xs)), samt=r2(sum(x['sgst'] for x in xs)), cess=r2(sum(x['cess'] for x in xs)), itc='', port='',
                          ask='No GSTIN, so this is not in 2B. Is it reverse charge from an unregistered person, or an import of services? '
                              'Enter puts every voucher of this party in 1A; the choice is kept for next month.',
                          note='', raw='', period='', decision=(d or {}).get('action', ''), edits=(d or {}).get('edits', {}), by='',
                          can_enter=True, enter_as=(d or {}).get('edits', {}).get('istype') or T_RCMU, dtype=DOC,
                          help='Pick the type under Edit (reverse charge - unregistered, or import of services). HSN, rate and category come from the register.'))
    return cards


def _rec(e, fp):
    """a held 2B item -> a record shaped like a B2B row"""
    return dict(src=e['src'], stin=str(e.get('stin') or '').upper(), name=e.get('name', ''), inum=str(e.get('inum') or ''), idt=e.get('idt'),
                rcm=bool(e.get('rcm')), val=r2(e.get('val') or 0) if e.get('val') is not None else None, iamt=r2(e.get('iamt') or 0),
                camt=r2(e.get('camt') or 0), samt=r2(e.get('samt') or 0), cess=r2(e.get('cess') or 0), itc=e.get('itc', ''), p2b=fp,
                port=str(e.get('port') or '').upper(), orig_inum=e.get('orig_inum', ''), card=e['card'])


def apply_decisions(held, decisions, opts):
    """-> (records to match with the purchase register, records to enter as they are, ids entered, ids left out)"""
    via_reg, direct, entered, left = [], [], set(), set()
    for e in held:
        if not e.get('card'): continue
        d = decision_for(e, decisions, opts)
        if not d: continue
        if d['action'] == 'leave':
            left.add(e['card']); e['action'] = 'Left out (CA decision)'; continue
        ed = d.get('edits') or {}
        if e['src'] not in ENTER_AS and not all(ed.get(f) not in (None, '') for f in ('istype', 'inum', 'idt', 'val')):
            e['action'] = 'Not entered: the CA chose Enter, but the type, number, date and taxable value are not all filled under Edit'; continue
        r = _rec(e, e.get('p2b_fp', ''))
        r['istype'] = default_type(e) if e['src'] in ENTER_AS else ''
        r['dtype'] = default_dtype(e)
        for f, v in ed.items(): r[f] = _d(v) if f == 'idt' else v
        r['edited'] = sorted(ed)
        _, match = ENTER_AS.get(e['src'], (None, False))
        if match and not any(f in ed for f in ('hsn', 'rate', 'cat')) and r['dtype'] == DOC: via_reg.append(r)
        else: direct.append(r)
        entered.add(e['card']); e['action'] = 'Entered in 1A (CA decision)'
    return via_reg, direct, entered, left


def direct_line(r, hist=None):
    """one 1A row from a record (2B item or typed by the CA)"""
    t = r.get('istype') or T_REG
    notes = ['Entered on the CA\'s decision (%s)' % r['src']]
    if r.get('edited'): notes.append('Edited by the CA: ' + ', '.join(r['edited']))
    ig, cg, sg = r.get('iamt') or 0, r.get('camt') or 0, r.get('samt') or 0
    if t in IGST_ONLY and not (cg or sg): ig, cg, sg = r2(ig), None, None
    else: ig, cg, sg = split_tax(ig, cg, sg)
    tax = r2((ig or 0) + (cg or 0) + (sg or 0))
    rate = r.get('rate') if r.get('rate') is not None else (rate_of(r['val'], tax) if r.get('val') else None)
    hsn, cat = r.get('hsn', ''), r.get('cat', '')
    if not hsn and hist and t != T_ISD:     # from the supplier's other purchases at the same rate, if only one fits
        fit = [k for k in hist.get(r['stin'], {}) if k[0] and rate is not None and abs(k[1] - rate) < 0.01]
        if len(fit) == 1:
            hsn = fit[0][0]; cat = cat or fit[0][2]; notes.append('HSN %s and category from this supplier\'s other purchases at %s%% - please confirm' % (hsn, rate))
    if t == T_ISD and not cat: cat = 'Input Services'; notes.append('Category Input Services assumed for ISD credit (tool rule)')
    if not cat and hsn:
        cat = 'Input Services' if str(hsn).startswith('99') else 'Inputs'
        notes.append('Category %s from the HSN/SAC code (tool rule: chapter 99 = services)' % cat)
    if t in (T_IMPG, T_SEZG) and not r.get('port'): notes.append('Port code missing - type it under Edit')
    if r.get('val') is None: notes.append('2B gives no taxable value - type it under Edit')
    if r.get('orig_inum'): notes.append('Amends %s' % r['orig_inum'])
    name = (r.get('name') or '').upper()[:100]
    if not name and t == T_IMPG: name = 'IMPORT OF GOODS'; notes.append('Supplier name is not in 2B for imports - edit it to the foreign supplier\'s name')
    return in_line(istype=t, stin=r.get('stin', ''), name=name, dtype=r.get('dtype') or DOC, inum=str(r.get('inum') or '').upper(), idt=r.get('idt'),
                   port=r.get('port', ''), hsn=hsn, rate=rate, cat=cat, val=r.get('val'), iamt=ig, camt=cg, samt=sg, cess=r2(r.get('cess')),
                   p2b='' if t in NO_2B_PERIOD else (p2b(r.get('p2b')) or ''), src='CA decision: ' + r['src'], status='entered on CA decision', notes=notes)


def party_groups(reg):
    g = collections.OrderedDict()
    for x in reg:
        if not x['gstin']: g.setdefault(x['party'].strip().upper() or '(no name)', []).append(x)
    return g


def party_lines(xs, decision, own_gstin, category_of, settings):
    """1A rows for the vouchers of one party without GSTIN: one row per voucher + HSN + rate + category (like a matched bill)"""
    t = (decision.get('edits') or {}).get('istype') or T_RCMU
    if t not in (T_RCMU, T_IMPS): t = T_RCMU
    docs = collections.OrderedDict()
    for x in xs: docs.setdefault(x['inum'] or x['vno'], []).append(x)
    out = []
    for no, ys in docs.items():
        grp = collections.OrderedDict()
        for x in ys:
            cat, why = category_of(x['group'], x['item'], settings)
            a = grp.setdefault((x['hsn'], r2(x['rate']), cat), dict(val=0, ig=0, cg=0, sg=0, cess=0, why=why, state=x.get('scode', '')))
            a['val'] += x['val']; a['ig'] += x['igst']; a['cg'] += x['cgst']; a['sg'] += x['sgst']; a['cess'] += x['cess']
        for (hsn, rate, cat), a in grp.items():
            notes = ['Entered on the CA\'s decision: purchase without GSTIN, %s' % ('import of services' if t == T_IMPS else 'reverse charge from an unregistered person')]
            if a['why']: notes.append('Category: ' + a['why'])
            val = r2(a['val'])
            if a['ig'] or a['cg'] or a['sg']: ig, cg, sg = r2(a['ig']), r2(a['cg']), r2(a['sg'])
            else:   # supplier's bill has no tax under reverse charge: the tax you paid = taxable value x rate
                tax = r2(val * (rate or 0) / 100)
                same_state = str(a['state']).strip().zfill(2)[:2] == own_gstin[:2] if str(a['state']).strip() else None
                if t == T_IMPS or same_state is False: ig, cg, sg = tax, 0, 0
                else: ig, cg, sg = 0, r2(tax / 2), r2(tax - r2(tax / 2))
                notes.append('Tax worked out as taxable value x %s%%%s - check against GSTR-3B Table 3.1(d)' % (rate, '' if same_state is not None or t == T_IMPS else ' (state not in the register: within the state assumed)'))
            if t == T_IMPS: ig, cg, sg = r2(ig + cg + sg), None, None
            else: ig, cg, sg = split_tax(ig, cg, sg)
            out.append(in_line(istype=t, stin=own_gstin, name=ys[0]['party'].upper()[:100], dtype=DOC, inum=str(no).upper(), idt=ys[0]['idt'], hsn=hsn, rate=rate,
                               cat=cat, val=val, iamt=ig, camt=cg, samt=sg, cess=r2(a['cess']), p2b='', src='CA decision: ' + PARTY_SRC,
                               status='entered on CA decision', notes=notes))
    return out

