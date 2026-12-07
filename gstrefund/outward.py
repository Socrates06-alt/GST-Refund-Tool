"""Outward side (V-AF): take each GSTR-1 document, find its HSN in the sales register, one row per HSN and rate."""
import collections
from .common import B2C_SMALL_DT, B2C_SMALL_NO, DOC, _alloc, norm, num, out_line, r2, split_tax

def build_outward(g1s, sreg, opts, review):
    lines = []
    regk = collections.defaultdict(list)
    for x in sreg:
        for k in {norm(x['inum']), norm(x['vno'])} - {''}: regk[k].append(x)
    for g in g1s:
        byrate = collections.defaultdict(set)
        for h in g['hsn']['all'] + g['hsn']['b2b'] + g['hsn']['b2c']: byrate[h.get('rt')].add(str(h.get('hsn_sc', '')).strip())
        b2c_rate = collections.defaultdict(set)
        for h in g['hsn']['b2c']: b2c_rate[h.get('rt')].add(str(h.get('hsn_sc', '')).strip())
        for d in g['inv']:
            if d['sec'] == 'cdnr' and not opts.get('notes'): continue
            hit = regk.get(norm(d['inum']), [])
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
