"""Outputs: the portal JSON (layout of the utility's macro, version 3.0) and the Excel for review."""
import collections
import json
from .common import CATS, CN, DOC_TYPES, IN_TYPES, NO_2B_PERIOD, OUT_TYPES, T_ISD, VERSION, YNP, num, r2

def to_json(head, ins, outs):
    q = json.dumps; docs = collections.OrderedDict(); odocs = collections.OrderedDict()
    for L in ins:
        d = L['idt'].strftime('%d-%m-%Y'); k = (L['stin'], L['dtype'].upper(), L['inum'], d)
        if k not in docs:
            s = '"istype":%s,"stin":%s,"supNm":%s,"idtype":%s,"inum":%s' % (q(L['istype']), q(L['stin']), q(L['name']), q(L['dtype']), q(L['inum']))
            if L['port']: s += ',"portcd":%s' % q(L['port'])
            s += ',"idt":%s' % q(d)
            if L['istype'] not in NO_2B_PERIOD: s += ',"rtnprd2B":%s' % q(L['p2b'])
            docs[k] = [s, []]
        h = ('"hnum":%s,"txRt":%s,"txVal":%s' % (q(str(L['hsn'])), num(L['rate']), num(L['val']))) if L['istype'] != T_ISD else '"txVal":%s' % num(L['val'])
        h += ',"iamt":%s,"camt":%s,"samt":%s,"cess":%s,"ttaxpd":%s,"catgry":%s,"itcavl":%s,"itcelg":%s,"itcamt":%s' % (
            num(L['iamt']), num(L['camt']), num(L['samt']), num(L['cess']), num(L['ttax']), q(L['cat']), q(L['blk']), q(L['elg']), num(L['amt']))
        docs[k][1].append('{' + h + '}')
    for L in outs:
        d = L['idt'].strftime('%d-%m-%Y'); k = (L['dtype'].upper(), L['inum'], d)
        if k not in odocs: odocs[k] = ['"ostype":%s,"odtype":%s,"oinum":%s,"oidt":%s' % (q(L['ostype']), q(L['dtype']), q(L['inum']), q(d)), []]
        odocs[k][1].append('{"hnum":%s,"txRt":%s,"txVal":%s,"iamt":%s,"samt":%s,"camt":%s,"cess":%s}' % (
            q(str(L['hsn'])), num(L['rate']), num(L['val']), num(L['iamt']), num(L['samt']), num(L['camt']), num(L['cess'])))
    items = []; sno = 1
    for s, h in docs.values(): items.append('{"sno":"%d",%s,"hsn":[%s]}' % (sno, s, ','.join(h))); sno += 1
    for s, h in odocs.values(): items.append('{"sno":"%d",%s,"ohsn":[%s]}' % (sno, s, ','.join(h))); sno += 1
    rv = lambda v: '{"tolIGST":%s,"tolCGST":%s,"tolSGST":%s,"tolCess":%s}' % tuple(q(format(float(x), '.2f')) for x in v)
    return '{"gstin":%s,"fromFp":%s,"toFp":%s,"refundRsn":"INVITC","version":"%s","rvslData":{"rvslCGST":%s,"rvslOthr":%s},"stmt01A":[%s]}' % (
        q(head['gstin']), q(head['f']), q(head['t']), VERSION, rv(head['rvsl']), rv(head['rvsl_oth']), ','.join(items))
IN_HEAD = ['Sr. No.*', 'Type of Inward Supply*', 'GSTIN of Supplier/ Self GSTIN*', 'Name of Supplier*', 'Type of Document*', 'No./B/E No.*', 'Port Code',
           'Date* (dd-mm-yyyy)', 'HSN/SAC', 'Tax Rate', 'Category of Inward Supplies*', 'Taxable Value*', 'Integrated Tax', 'Central Tax', 'State/UT Tax', 'Cess',
           'Total Tax Paid* (13+14+15+16)', 'Whether ITC Not Available Under Section 17(5)*', 'Eligible for ITC*', 'Amount of Eligible ITC*',
           'GSTR-2B Return Period* (mm-yyyy) or NA']
OUT_HEAD = ['Type of Outward Supply*', 'Type of Document*', 'No.*', 'Date* (dd-mm-yyyy)', 'HSN/SAC*', 'Taxable Value*', 'Tax Rate*', 'Integrated Tax', 'Central Tax',
            'State/UT Tax', 'Cess']
def _v(x): return '' if x is None else x
def to_excel(res, path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    H = Font(bold=True, color='FFFFFF'); F = PatternFill('solid', fgColor='1F3A5F'); BAD = PatternFill('solid', fgColor='FDECEC'); CHK = PatternFill('solid', fgColor='FFF4E5')
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Statement 1A'
    h = res['head']
    ws.append(['GSTIN', h['gstin']]); ws.append(['From Return Period (mmyyyy)', h['f']]); ws.append(['To Return Period (mmyyyy)', h['t']])
    ws.append(['', 'Integrated Tax', 'Central Tax', 'State/UT Tax', 'Cess'])
    ws.append(['Reversal as per Rules 38, 42 & 43 and Section 17(5) in GSTR-3B'] + [float(x) for x in h['rvsl']])
    ws.append(['Reversals - Others in GSTR-3B'] + [float(x) for x in h['rvsl_oth']])
    ws.append(['Rows below are in the utility\'s column order (A to AF): they can be pasted into the offline utility at row 20 to run its own validation. Columns AG onwards are notes from this tool.'])
    ws.append([]); top = ws.max_row + 1
    ws.append(IN_HEAD + OUT_HEAD + ['Problem (utility rule)', 'Inward: how filled', 'Inward: notes', 'Outward: how filled', 'Outward: notes'])
    for c in ws[top]: c.font = H; c.fill = F; c.alignment = Alignment(wrap_text=True, vertical='top')
    pb = collections.defaultdict(list)
    for p in res['problems']: pb[(p['row'], p['side'])].append(p['msg'])
    ins, outs = res['ins'], res['outs']
    for k in range(max(len(ins), len(outs))):
        L = ins[k] if k < len(ins) else None; O = outs[k] if k < len(outs) else None
        row = [k + 1]
        row += [L['istype'], L['stin'], L['name'], L['dtype'], L['inum'], L['port'], L['idt'].strftime('%d-%m-%Y') if L['idt'] else '', L['hsn'], _v(L['rate']), L['cat'],
                L['val'], _v(L['iamt']), _v(L['camt']), _v(L['samt']), _v(L['cess']), _v(L.get('ttax')), L['blk'], L['elg'], _v(L['amt']), L['p2b']] if L else [''] * 20
        row += [O['ostype'], O['dtype'], O['inum'], O['idt'].strftime('%d-%m-%Y') if O['idt'] else '', O['hsn'], O['val'], _v(O['rate']), _v(O['iamt']), _v(O['camt']),
                _v(O['samt']), _v(O['cess'])] if O else [''] * 11
        msg = pb.get((k + 20, 'Inward'), []) + pb.get((k + 20, 'Outward'), [])
        row += ['; '.join(msg), L['status'] if L else '', '; '.join(L['notes']) if L else '', O['status'] if O else '', '; '.join(O['notes']) if O else '']
        ws.append(row)
        if msg:
            for c in ws[ws.max_row]: c.fill = BAD
        elif (L and L['notes']) or (O and O['notes']):
            for c in ws[ws.max_row][32:]: c.fill = CHK
    last = ws.max_row
    for col, lst in (('B', IN_TYPES), ('E', DOC_TYPES), ('K', CATS), ('R', YNP), ('S', YNP), ('V', OUT_TYPES), ('W', DOC_TYPES)):
        dv = DataValidation(type='list', formula1='"%s"' % ','.join(lst), allow_blank=True)
        if col == 'B': dv = DataValidation(type='list', formula1="=Lists!$A$1:$A$8", allow_blank=True)
        ws.add_data_validation(dv); dv.add('%s%d:%s%d' % (col, top + 1, col, max(last, top + 1) + 200))
    ws.freeze_panes = ws.cell(row=top + 1, column=3)
    widths = [6, 34, 18, 26, 18, 16, 8, 11, 10, 6, 13, 13, 11, 11, 11, 8, 11, 10, 9, 11, 10, 10, 18, 16, 11, 10, 13, 6, 11, 11, 11, 8, 50, 26, 50, 26, 40]
    for i, w in enumerate(widths, 1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ls = wb.create_sheet('Lists'); [ls.append([t]) for t in IN_TYPES]; ls.sheet_state = 'hidden'
    # 1. decisions for the CA (cards) and the tool's rules to confirm
    s = wb.create_sheet('CA decisions', 1)
    s.append(['Source', 'What it is', 'GSTIN', 'Name', 'Document', 'Date', 'Taxable value', 'IGST', 'CGST', 'SGST', 'Cess', 'ITC in 2B', 'Enter as',
              'Decision', 'Edited', 'Question for the CA'])
    for c in s[1]: c.font = H; c.fill = F
    for d in res.get('cards') or []:
        s.append([d['src'], d['kind'], d['stin'], d['name'], d['inum'], d['idt'].strftime('%d-%m-%Y') if d['idt'] else '', d['val'], d['iamt'], d['camt'], d['samt'],
                  d['cess'], d['itc'], d['edits'].get('istype') or d['enter_as'], {'enter': 'Enter', 'leave': 'Leave out'}.get(d['decision'], 'Not decided'),
                  ', '.join('%s=%s' % kv for kv in d['edits'].items()), d['ask']])
    if not res.get('cards'): s.append(['', 'Nothing to decide'])
    s.append([]); s.append(['Tool rule', 'Confirmed by the CA on']); [setattr(c, 'font', Font(bold=True)) for c in s[s.max_row]]
    for r_ in res.get('rules') or []: s.append([r_['text'], r_['confirmed'] or 'NOT YET CONFIRMED'])
    for i, w in enumerate([18, 30, 17, 24, 18, 11, 13, 11, 11, 11, 8, 9, 30, 12, 30, 60], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    # 3. problems (utility rules)
    s = wb.create_sheet('Problems', 3); s.append(['Sheet row (utility row no.)', 'Side', 'Supplier/buyer GSTIN', 'Document', 'Problem (utility message)'])
    for c in s[1]: c.font = H; c.fill = F
    for p in res['problems']: s.append([p['row'], p['side'], p.get('gstin', ''), p['doc'], p['msg']])
    if not res['problems']: s.append(['', '', '', '', 'No problems - every line passes the utility rules'])
    for i, w in enumerate([12, 10, 18, 18, 100], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    # 2. cross-check (for review)
    s = wb.create_sheet('For review', 2); s.append(['What', 'Side', 'GSTIN', 'Document', 'Date', 'Detail', 'Decision', 'Notes'])
    for c in s[1]: c.font = H; c.fill = F
    for r in res['review']: s.append([r['kind'], r['side'], r['gstin'], r['doc'], r['date'].strftime('%d-%m-%Y') if r.get('date') else '', r['detail'], '', ''])
    for i, w in enumerate([40, 10, 18, 18, 11, 100, 16, 30], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    s.auto_filter.ref = 'A1:H%d' % max(2, s.max_row)
    # held (2B / GSTR-1 rows the tool does not enter)
    s = wb.create_sheet('Not entered (CA)', 4)
    s.append(['Source sheet', 'What it is', 'GSTIN', 'Name', 'Document', 'Date', 'Taxable value', 'IGST', 'CGST', 'SGST', 'Cess', 'What happened', 'Question for the CA', 'CA decision'])
    for c in s[1]: c.font = H; c.fill = F
    for d in res['held']:
        s.append([d['src'], d['kind'], d['stin'], d['name'], d['inum'], d['idt'].strftime('%d-%m-%Y') if d['idt'] else '', d['val'], d['iamt'], d['camt'], d['samt'], d['cess'],
                  d['action'] + ('. ' + d['note'] if d['note'] else ''), d['ask'], ''])
    for i, w in enumerate([16, 30, 17, 24, 16, 11, 13, 11, 11, 11, 8, 50, 50, 16], 1): s.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    # totals
    t = wb.create_sheet('Totals')
    sgn = lambda L: -1 if L['dtype'] == CN else 1
    tin = lambda f: r2(sum(sgn(L) * (L[f] or 0) for L in ins)); tout = lambda f: r2(sum(sgn(L) * (L[f] or 0) for L in outs))
    t.append(['', 'Taxable value', 'IGST', 'CGST', 'SGST', 'Cess', 'Eligible ITC'])
    t.append(['Inward', tin('val'), tin('iamt'), tin('camt'), tin('samt'), tin('cess'), tin('amt')])
    t.append(['Outward', tout('val'), tout('iamt'), tout('camt'), tout('samt'), tout('cess')])
    t.append([]); t.append(['Lines', 'Inward', len(ins), 'Outward', len(outs), 'Problems', len(res['problems'])])
    order = ['Statement 1A', 'CA decisions', 'For review', 'Problems', 'Not entered (CA)', 'Totals', 'Lists', '_tool']   # decisions, cross-check, utility errors
    m = wb.create_sheet('_tool'); m.append(['stmt1a_v3', VERSION, json.dumps(res.get('opts') or {})]); m.sheet_state = 'hidden'
    wb._sheets.sort(key=lambda w: order.index(w.title) if w.title in order else 99); wb.active = 0
    wb.save(path)
