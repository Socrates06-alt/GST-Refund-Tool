"""Inward side (A-U): take each 2B bill, match it to the purchase register, cross-check the amounts, split by HSN / rate / category, fill the row."""
import collections
import json
from .common import DOC, T_RCMR, T_REG, _alloc, in_line, norm, num, p2b, r2, rate_of, split_tax, zstrip
from .rules import blocked_hint, category_of
from .decisions import PARTY_SRC, card_id

AMT_COLS = (('val', 'val', 'Taxable value'), ('iamt', 'igst', 'IGST'), ('camt', 'cgst', 'CGST'), ('samt', 'sgst', 'SGST'), ('cess', 'cess', 'Cess'))
def amount_diffs(r, lines, tol=1):
    """compare a 2B document with its register lines column by column (taxable value, IGST, CGST, SGST, cess), each within Rs 1.
    -> list of differences in words; empty when they agree"""
    out = []
    for k2b, kreg, nm in AMT_COLS:
        a, b = r2(r.get(k2b) or 0), r2(sum(x.get(kreg) or 0 for x in lines))
        if abs(a - b) > tol: out.append('%s: 2B %s, register %s' % (nm, '{:,.2f}'.format(a), '{:,.2f}'.format(b)))
    return out
def supplier_history(reg, settings):
    """supplier GSTIN -> Counter of (HSN, rate, category) seen in the register and remembered from earlier months"""
    hist = collections.defaultdict(collections.Counter)
    for x in reg: hist[x['gstin']][(x['hsn'], r2(x['rate']), category_of(x['group'], x['item'], settings)[0])] += 1
    for g, c in (settings.get('supplier_hsn') or {}).items():     # remembered from earlier months
        for k, v in c.items():
            h_, rt_, cat_ = json.loads(k); hist[g][(h_, r2(rt_), cat_)] += v
    return hist
def build_inward(b2b, reg, settings, review):
    """b2b: list of 2B invoices (rows from sources/gstr2b, with p2b). reg: purchase register lines. Returns lines."""
    regk = collections.defaultdict(list); regz = collections.defaultdict(list)
    for x in reg:
        regk[(x['gstin'], norm(x['inum']))].append(x); regz[(x['gstin'], zstrip(x['inum']))].append(x)
    hist = supplier_history(reg, settings)
    # 2B can list one invoice on more than one row - add them up
    inv = collections.OrderedDict()
    for r in b2b:
        k = (r['stin'], norm(r['inum']), r.get('p2b'), r.get('dtype') or DOC)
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
    for (g, nk, per, _dt), r in inv.items():
        h = regk.get((g, nk)) or regz.get((g, zstrip(r['inum'])))
        if h: numbered.update((x['gstin'], x['inum']) for x in h)
    cand = {}; claims = collections.Counter()
    for k, r in inv.items():
        g = k[0]
        if regk.get((g, k[1])) or regz.get((g, zstrip(r['inum']))) or not r['idt']: continue
        if r.get('dtype', DOC) != DOC: continue      # notes are matched by number only
        cs = [gk for gk in byg.get(g, []) if gk not in numbered and rgrp[gk][0]['idt'] == r['idt'] and not amount_diffs(r, rgrp[gk])]
        if len(cs) == 1: cand[k] = cs[0]; claims[cs[0]] += 1
    fallback = {k: rgrp[gk] for k, gk in cand.items() if claims[gk] == 1}
    used = set(); lines = []
    for (g, nk, per, _dt), r in inv.items():
        typ = r.get('istype') or (T_RCMR if r['rcm'] else T_REG)
        base = dict(istype=typ, stin=g, name=(r.get('name') or '').upper()[:100], dtype=r.get('dtype') or DOC, inum=r['inum'].upper(), idt=r['idt'],
                    p2b=p2b(per) or '', port=r.get('port', ''), src=('CA decision: ' + r['src']) if r.get('card') else 'GSTR-2B ' + (per or ''))
        extra = ['Entered on the CA\'s decision (%s)' % r['src']] if r.get('card') else []
        if r.get('edited'): extra.append('Edited by the CA: ' + ', '.join(r['edited']))
        if r.get('orig_inum'): extra.append('Amends %s' % r['orig_inum'])
        hit = regk.get((g, nk)); how = 'matched'
        if not hit:
            hit = regz.get((g, zstrip(r['inum'])))
            if hit: how = 'matched (invoice no. written as "%s" in the register)' % hit[0]['inum']
        if not hit and (g, nk, per, _dt) in fallback:
            hit = fallback[(g, nk, per, _dt)]; how = 'matched (supplier, date and amounts agree; invoice no. written as "%s" in the register)' % hit[0]['inum']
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
            diffs = amount_diffs(r, hit); same = not diffs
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
                                   detail='%s. 2B amounts used, split over the register lines.' % '; '.join(diffs)))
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
                if any(x.get('hsn_fix') for x in hit if x['hsn'] == k2[0]): L['notes'].append('HSN typed on the page for this supplier (register had none or an invalid one)')
                L['notes'][:0] = extra
                lines.append(L)
        else:
            # not in the register: one line with the 2B amounts; HSN / rate / category from this supplier's history if it is clear
            rt = rate_of(r['val'], tax2b); h = hist.get(g); cand = [k for k in h if k[0]] if h else []
            same_rate = [k for k in cand if rt is not None and abs(k[1] - rt) < 0.01]
            hsn = cat = ''; note = list(extra); fix = (settings.get('supplier_hsn_fix') or {}).get(g)
            if fix and fix.get('hsn'):
                hsn, cat = fix['hsn'], fix.get('cat') or (same_rate[0][2] if len(same_rate) == 1 else ('Input Services' if fix['hsn'].startswith('99') else 'Inputs'))
                note.append('HSN %s typed on the page for this supplier' % hsn); status = 'not in register - HSN from your setting'
            elif len(same_rate) == 1:
                hsn, cat = same_rate[0][0], same_rate[0][2]
                note.append('HSN %s and category taken from this supplier\'s other purchases at %s%% - please confirm' % (hsn, num(rt)))
                status = 'not in register - filled from supplier history'
            else:
                status = 'not in register'
                if len(cand) > 1 and not hsn: note.append('Supplier has several HSN codes in the register: %s' % ', '.join(sorted({k[0] for k in cand})))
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
        elif card_id(dict(src=PARTY_SRC, name=xs[0]['party'].strip().upper() or '(no name)')) not in (settings.get('decisions') or {}):
            review.append(dict(kind='Purchase without GSTIN in the register', side='Purchase', gstin='', doc=i, date=xs[0]['idt'],
                               detail='%s - taxable %s, tax %s. Not entered yet: the CA decides on its card (reverse charge from an unregistered person, import of services, or leave out).' % (xs[0]['party'], num(tv), num(tx))))
    return lines
