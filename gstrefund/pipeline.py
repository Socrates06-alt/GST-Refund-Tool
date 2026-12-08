"""The whole run: read the files, build inward and outward, list what needs a person, check, and export. rerun() checks an edited Excel again."""
from python_calamine import CalamineWorkbook as W
import os
from .checks import finalize
from .common import T_RCMR, T_REG, _d, in_line, n, out_line, p2b, rate_of, split_tax, total_tax
from .export import to_json
from .inward import build_inward
from .outward import build_outward
from .rules import apply_eligibility, learn
from .sources.detect import detect
from .sources.gstr1 import read_gstr1_lines
from .sources.gstr2b import read_2b
from .review import gstr1_held, label_held
WAITING = 'In purchase register, not in the uploaded 2B'
from .sources.tally import read_register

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
    if msgs: return dict(info=info, problems=[dict(row='-', side='Files', doc='', msg=m) for m in msgs], ins=[], outs=[], review=[], waiting=[], json=None, held=[])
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
    held += gstr1_held(fg1, opts)
    problems = finalize(head, ins, outs)
    held_rows = label_held(held, opts)
    if not any(v for v in list(rvsl) + list(rvsl_oth) if float(v)):
        review.append(dict(kind='Reversal boxes are 0', side='Header', gstin='', doc='', date=None,
                           detail='Enter the GSTR-3B Table 4(B)(1) and 4(B)(2) amounts if there were reversals in these months.'))
    learned = learn(ins, settings)
    waiting = [x for x in review if x['kind'] == WAITING]          # in the register, not in 2B: no effect on this claim
    review = [x for x in review if x['kind'] != WAITING]
    return dict(info=info, head=head, ins=ins, outs=outs, problems=problems, review=review, waiting=waiting, held=held_rows, learned=learned,
                json=None if problems else to_json(head, ins, outs), opts=opts)
def rerun(path, info=None):
    wb = W.from_path(path); rows = wb.get_sheet_by_name('Statement 1A').to_python()
    g = lambda i: str(rows[i][1]).strip()
    num_ = lambda x: None if str(x).strip() == '' else n(x)
    def s(x):
        x = str(x).strip(); return x[:-2] if x.endswith('.0') and x[:-2].isdigit() else x
    head = dict(gstin=g(0), f=s(rows[1][1]).zfill(6), t=s(rows[2][1]).zfill(6), rvsl=[str(x) for x in rows[4][1:5]], rvsl_oth=[str(x) for x in rows[5][1:5]])
    top = next(i for i, r in enumerate(rows) if str(r[0]).startswith('Sr. No.'))
    ins = []; outs = []
    for r in rows[top + 1:]:
        r = list(r) + [''] * (40 - len(r))
        if str(r[1]).strip():
            ins.append(in_line(istype=str(r[1]).strip(), stin=s(r[2]), name=str(r[3]).strip(), dtype=str(r[4]).strip(), inum=s(r[5]), port=s(r[6]), idt=_d(r[7]),
                               hsn=s(r[8]), rate=num_(r[9]), cat=str(r[10]).strip(), val=num_(r[11]), iamt=num_(r[12]), camt=num_(r[13]), samt=num_(r[14]),
                               cess=num_(r[15]) or 0.0, blk=str(r[17]).strip(), elg=str(r[18]).strip(), amt=num_(r[19]), p2b=s(r[20]), status=str(r[33]).strip() or 'edited',
                               notes=[x for x in str(r[34]).split('; ') if x]))
        if str(r[21]).strip():
            outs.append(out_line(ostype=str(r[21]).strip(), dtype=str(r[22]).strip(), inum=s(r[23]), idt=_d(r[24]), hsn=s(r[25]), val=num_(r[26]), rate=num_(r[27]),
                                 iamt=num_(r[28]), camt=num_(r[29]), samt=num_(r[30]), cess=num_(r[31]) or 0.0, status=str(r[35]).strip() or 'edited',
                                 notes=[x for x in str(r[36]).split('; ') if x]))
    for L in ins:   # eligible amount follows the edited values where the user left it blank
        if L['elg'] == 'Yes' and L['amt'] is None: L['amt'] = total_tax(L)
    problems = finalize(head, ins, outs)
    return dict(info=info or [], head=head, ins=ins, outs=outs, problems=problems, review=[], waiting=[], held=[], learned=None,
                json=None if problems else to_json(head, ins, outs), opts={}, edited=True)
