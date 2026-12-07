"""The whole run: read the files, build inward and outward, list what needs a person, check, and export. rerun() checks an edited Excel again."""
from python_calamine import CalamineWorkbook as W
import collections
import os
from .checks import finalize
from .common import T_IMPS, T_ISD, T_RCMU, _d, in_line, n, norm, num, out_line, r2, total_tax
from .export import to_json
from .inward import build_inward
from .outward import build_outward
from .rules import RULES, apply_eligibility, apply_hsn_fix, category_of, hsn_ok, learn
from .decisions import PARTY_SRC, apply_decisions, card_id, direct_line, make_cards, party_groups, party_lines
from .inward import supplier_history
from .sources.detect import detect
from .sources.gstr1 import read_gstr1_lines
from .sources.gstr2b import read_2b
from .review import gstr1_held, label_held
from .sources.tally import read_register, repeated_lines

def repeated_review(lines, which, official):
    """identical register lines, checked against the return: official = {(gstin, invoice no. key): taxable value} from 2B / GSTR-1.
    If the return agrees with the register only when the repeat is counted, the lines are real and nothing is listed."""
    side = 'Purchase' if which == 'purchase' else 'Sales'; src = '2B' if which == 'purchase' else 'GSTR-1'
    by_doc = collections.OrderedDict()
    for x, k in repeated_lines(lines): by_doc.setdefault((x['gstin'], x['inum'] or x['vno']), []).append((x, k))
    tot = collections.Counter()
    for x in lines: tot[(x['gstin'], x['inum'] or x['vno'])] += x['val']
    out = []
    for (g, no), reps in by_doc.items():
        extra = r2(sum(x['val'] * (k - 1) for x, k in reps)); T = r2(tot[(g, no)])
        O = official.get((g if which == 'purchase' else '', norm(no)))
        if O is not None and abs(T - O) <= 1: continue
        what = '; '.join('"%s" HSN %s, %s x %d' % (x['item'], x['hsn'] or '-', '{:,.2f}'.format(x['val']), k) for x, k in reps)
        if O is not None and abs(T - extra - O) <= 1:
            verdict = '%s shows %s, which is the register total without the repeat: the line is counted twice - correct Tally.' % (src, '{:,.2f}'.format(O))
        elif O is not None: verdict = '%s shows %s; the register has %s (%s without the repeat) - check the voucher.' % (src, '{:,.2f}'.format(O), '{:,.2f}'.format(T), '{:,.2f}'.format(T - extra))
        else: verdict = 'Not in the uploaded %s, so it cannot be checked - look at the voucher.' % src
        out.append(dict(kind='Same line more than once in the %s register' % which, side=side, gstin=g, doc=no, date=reps[0][0]['idt'],
                        detail='Voucher %s, %s: %s. %s' % (reps[0][0]['vno'], reps[0][0]['party'], what, verdict)))
    return out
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
        a, e = read_2b(p)
        for r in a:
            r['p2b'] = fp
            if r['src'] == 'B2B': b2b.append(r)       # notes and the other sheets come in through the CA's decisions
        for x in e: x['p2b_fp'] = fp
        held += e
    reg = apply_hsn_fix([x for p, _ in preg for x in read_register(p)], settings)
    if not preg: review.append(dict(kind='No purchase register uploaded', side='Purchase', gstin='', doc='', date=None,
                                    detail='HSN, rate and category cannot be filled for purchases. Upload the Tally purchase register (HSN-wise).'))
    decisions = settings.get('decisions') or {}
    held = label_held(held, opts)
    pg = party_groups(reg)
    cards = make_cards(held, pg, decisions, opts)
    via_reg, direct, entered, _ = apply_decisions(held, decisions, opts)
    for r in via_reg + direct:          # an accepted amendment replaces its original invoice in this claim
        if r.get('orig_inum') and r['src'] in ('B2BA', 'ECOA'):
            old_ = [x for x in b2b if x['stin'] == r['stin'] and norm(x['inum']) == norm(r['orig_inum'])]
            for x in old_: b2b.remove(x)
            if old_: r['edited'] = r.get('edited', []) + ['replaces invoice %s' % r['orig_inum']]
    off = collections.Counter()
    for r in b2b: off[(r['stin'], norm(r['inum']))] += r['val'] or 0
    review += repeated_review(reg, 'purchase', off)
    ins = build_inward(b2b + via_reg, reg, settings, review)
    hist = supplier_history(reg, settings)
    ins += [direct_line(r, hist) for r in direct]
    for party, xs in pg.items():
        d = decisions.get(card_id(dict(src=PARTY_SRC, name=party)))
        if d and d.get('action') == 'enter': ins += party_lines(xs, d, gstin, category_of, settings)
    apply_eligibility(ins, settings)
    # outward
    g1s = []
    for p, fp in fg1:
        if p.lower().endswith('.json'): g1s.append(read_gstr1_lines(p))
        else: review.append(dict(kind='GSTR-1 Excel not used for the new format', side='Sales', gstin='', doc=os.path.basename(p), date=None,
                                  detail='Upload the GSTR-1 JSON: the new format needs the rate of each item line.'))
    sr = [x for p, _ in sreg for x in read_register(p)]
    off = collections.Counter()
    for g in g1s:
        for d in g['inv']: off[('', norm(d['inum']))] += sum(it['val'] for it in d['items'])
    review += repeated_review(sr, 'sales', off)
    if not sreg: review.append(dict(kind='No sales register uploaded', side='Sales', gstin='', doc='', date=None,
                                    detail='HSN for sales is taken from the GSTR-1 HSN summary only where one code has that rate; the rest stay blank. Upload the Tally sales register (HSN-wise).'))
    outs = build_outward(g1s, sr, opts, review)
    held_rows = [e for e in held if e.get('card') not in entered] + label_held(gstr1_held(fg1, opts), opts)
    problems = finalize(head, ins, outs)
    if not any(v for v in list(rvsl) + list(rvsl_oth) if float(v)):
        review.append(dict(kind='Reversal boxes are 0', side='Header', gstin='', doc='', date=None,
                           detail='Enter the GSTR-3B Table 4(B)(1) and 4(B)(2) amounts if there were reversals in these months.'))
    learned = learn(ins, settings)
    return dict(info=info, head=head, ins=ins, outs=outs, problems=problems, review=review, held=held_rows, learned=learned,
                json=None if problems else to_json(head, ins, outs), opts=opts, cards=cards, rules=rule_list(settings),
                groups=group_list(reg, settings), hsnfix=hsn_list(ins, settings))
def rule_list(settings):
    ok = settings.get('rules_confirmed') or {}
    return [dict(key=k, text=t, confirmed=ok.get(k, '')) for k, t in RULES]
def group_list(reg, settings):
    """stock groups in the purchase register, with the category the tool gives them (for the stock group page)"""
    c = collections.Counter(x['group'] for x in reg); saved = {k.lower() for k in (settings.get('group_category') or {})}
    out = []
    for g, k in sorted(c.items(), key=lambda kv: -kv[1]):
        cat, why = category_of(g, '', settings)
        out.append(dict(group=g, lines=k, cat=cat, why=why or 'default', saved=g.strip().lower() in saved))
    return out
def hsn_list(ins, settings):
    """suppliers with purchase lines whose HSN is blank or invalid (for the HSN-by-supplier page)"""
    fix = settings.get('supplier_hsn_fix') or {}; g = collections.OrderedDict()
    for L in ins:
        if L['istype'] == T_ISD or hsn_ok(L['hsn']): continue
        key = L['stin'] if L['istype'] not in (T_RCMU, T_IMPS) else 'party:' + L['name']
        a = g.setdefault(key, dict(key=key, gstin=L['stin'] if not key.startswith('party:') else '', name=L['name'], lines=0, rates=set(), fix=(fix.get(key) or {}).get('hsn', '')))
        a['lines'] += 1; a['rates'].add(L['rate'])
    for a in g.values(): a['rates'] = ', '.join('%s%%' % num(r) for r in sorted(x for x in a['rates'] if x is not None))
    return sorted(g.values(), key=lambda a: -a['lines'])
def rerun(path, info=None):
    wb = W.from_path(path); rows = wb.get_sheet_by_name('Statement 1A').to_python()
    g = lambda i: str(rows[i][1]).strip()
    def num_(x):     # as typed: not rounded, so the utility's 2-decimal rule is checked on what the user entered
        if str(x).strip() == '': return None
        try: return float(str(x).replace(',', '').strip())
        except ValueError: return n(x)
    def s(x):
        x = str(x).strip(); return x[:-2] if x.endswith('.0') and x[:-2].isdigit() else x
    head = dict(gstin=g(0), f=s(rows[1][1]).zfill(6), t=s(rows[2][1]).zfill(6), rvsl=[str(x) for x in rows[4][1:5]], rvsl_oth=[str(x) for x in rows[5][1:5]])
    top = next(i for i, r in enumerate(rows) if str(r[0]).startswith('Sr. No.'))
    ins = []; outs = []
    for r in rows[top + 1:]:
        r = list(r) + [''] * (40 - len(r))
        if str(r[1]).strip():
            ins.append(in_line(istype=str(r[1]).strip(), stin=s(r[2]), name=str(r[3]).strip(), dtype=str(r[4]).strip(), inum=s(r[5]), port=s(r[6]), idt=_d(r[7]), idt_raw=str(r[7]).strip(),
                               hsn=s(r[8]), rate=num_(r[9]), cat=str(r[10]).strip(), val=num_(r[11]), iamt=num_(r[12]), camt=num_(r[13]), samt=num_(r[14]),
                               cess=num_(r[15]) or 0.0, blk=str(r[17]).strip(), elg=str(r[18]).strip(), amt=num_(r[19]), p2b=s(r[20]), status=str(r[33]).strip() or 'edited',
                               notes=[x for x in str(r[34]).split('; ') if x]))
        if str(r[21]).strip():
            outs.append(out_line(ostype=str(r[21]).strip(), dtype=str(r[22]).strip(), inum=s(r[23]), idt=_d(r[24]), idt_raw=str(r[24]).strip(), hsn=s(r[25]), val=num_(r[26]), rate=num_(r[27]),
                                 iamt=num_(r[28]), camt=num_(r[29]), samt=num_(r[30]), cess=num_(r[31]) or 0.0, status=str(r[35]).strip() or 'edited',
                                 notes=[x for x in str(r[36]).split('; ') if x]))
    for L in ins:   # eligible amount follows the edited values where the user left it blank
        if L['elg'] == 'Yes' and L['amt'] is None: L['amt'] = total_tax(L)
    problems = finalize(head, ins, outs)
    return dict(info=info or [], head=head, ins=ins, outs=outs, problems=problems, review=[], held=[], learned=None,
                json=None if problems else to_json(head, ins, outs), opts={}, edited=True, cards=[], rules=[], groups=[], hsnfix=[])
