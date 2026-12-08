"""Checks for gstrefund on simulated data (tests/make_sim.py) and on the utility's rules one by one.
Run: python3 tests/make_sim.py /tmp/sim && python3 tests/test_v3.py /tmp/sim"""
import sys, os, json, copy, datetime as dt, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import gstrefund as v
import openpyxl
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/sim'
F = [os.path.join(D, x) for x in ('2b.json', 'gstr1.json', 'purchase_register.xlsx', 'sales_register.xlsx')]
ok = 0
def check(cond, what):
    global ok
    if not cond: raise AssertionError(what)
    ok += 1

# ---------------- 1. the simulated client, every case
res = v.run(F)
I = {}
for L in res['ins']: I.setdefault(L['inum'], []).append(L)
O = {}
for L in res['outs']: O.setdefault(L['inum'], []).append(L)
P = {(p['side'], p['doc']): p['msg'] for p in res['problems']}
R = [(r['kind'], r['doc']) for r in res['review']]
H = [(d['src'], d['inum']) for d in res['held']]

check(I['A-101'][0]['status'] == 'matched' and I['A-101'][0]['hsn'] == '59031090' and I['A-101'][0]['elg'] == 'Yes' and I['A-101'][0]['amt'] == 1800, '1 exact match')
b = I['B/55']; check(len(b) == 2 and [x['iamt'] for x in b] == [2400, 1800] and sum(x['val'] for x in b) == 30000 and b[0]['camt'] is None, '2 two HSN lines, IGST only')
check(len(I['C-9']) == 1 and I['C-9'][0]['val'] == 5000, '3 same HSN lines merged')
check(I['37'][0]['status'].startswith('matched (') and ('Invoice no. differs between 2B and register', '37') in R, '4 leading zero match flagged')
check(I['E1'][0]['rate'] == 5 and I['E1'][0]['status'] == 'amounts differ' and ('2B and purchase register disagree', 'E1') in R, '5 rate taken from 2B, flagged')
check(I['F-3'][0]['hsn'] == '83089019' and 'supplier history' in I['F-3'][0]['status'], '6 filled from supplier history')
check(P.get(('Inward', 'G-1')) == 'Please Enter a HSN/SAC', '7 no HSN -> problem')
h = I['H-1'][0]; check(h['cat'] == 'Capital Goods' and h['elg'] == 'No' and h['amt'] == 0, '8 capital goods not eligible')
check(I['I-1'][0]['istype'] == v.T_RCMR, '9 reverse charge type')
check(P.get(('Inward', 'J-1', )) == 'Invalid HSN/SAC length. Please enter a code with 4, 6, or 8 digits only', '10 nine digit HSN')
check(any('17(5)' in n for n in I['K-1'][0]['notes']) and I['K-1'][0]['blk'] == 'No', '11 17(5) hint only, default No')
check(I['L-1'][0]['name'] == 'LIMA-SONS LTD', '12 name cleaned')
check('M-1' not in I and ('B2B', 'M-1') in H, '13 ITC not available held')
check(('In purchase register, not in the uploaded 2B', 'Z-9') in [(r['kind'], r['doc']) for r in res['waiting']] and ('In purchase register, not in the uploaded 2B', 'Z-9') not in R, '14 register only -> waiting list, not review')
check(('Purchase without GSTIN in the register', 'U-1') in R, '15 no GSTIN')
check(P.get(('Inward', 'P-12345678901234567', )).startswith('Invoice No field can take max 16'), '16 long invoice no')
check(P.get(('Inward', 'Q-1')) == 'Invoice Date cannot be greater than To Return period for inward supplies', '17 date after To period')
n = I['N-1'][0]; check(n['cat'] == 'Input Services' and n['elg'] == 'No', '18 services before Nov 2026 not eligible')
check(('ISD', 'ISD-1') in H and ('IMPG', '1234567') in H and ('B2B-CDNR', 'CN-1') in H, '19/20 ISD, imports, purchase notes held')
check(all(L['p2b'] == '11-2024' for L in res['ins']), '2B period from the 2B file')
# outward
check(O['S-1'][0]['hsn'] == '64029910' and O['S-1'][0]['status'] == 'HSN from sales register', 'a sales register HSN')
check([(x['rate'], x['hsn']) for x in O['S-2']] == [(12, '64039990'), (18, '42022290')], 'b multi-rate invoice, one line per rate')
check(sorted(x['val'] for x in O['S-3']) == [1000, 2000], 'c two HSN at one rate split by register value')
check(O['S-4'][0]['hsn'] == '64029990', 'd only HSN at that rate in GSTR-1 summary')
check(P.get(('Outward', 'S-5')) == 'Please Enter a HSN/SAC' and '64041000' in O['S-5'][0]['notes'][0], 'e several codes -> problem with choices')
l1 = O['L-1'][0]; check(l1['ostype'] == 'B2C-Large' and l1['camt'] is None and l1['iamt'] == 36000, 'f B2C-Large IGST only')
check(('B2C-Small sales not entered', '(b2cs)') in R, 'g B2C-Small held by default')
check(('GSTR-1 exp', '(section)') in H and ('GSTR-1 cdnr', 'CN-9') in H, 'h/i exports and sales notes held')
check(any(p['msg'].startswith('Outward Invoice with Duplicate Entry') for p in res['problems']), 'j duplicate outward number')
check(res['json'] is None, 'no JSON while problems remain')

# ---------------- 2. the user fixes the Excel and uploads it again
xl = os.path.join(D, 'out.xlsx'); v.to_excel(res, xl)
wb = openpyxl.load_workbook(xl); ws = wb['Statement 1A']
top = next(r for r in range(1, 20) if str(ws.cell(r, 1).value).startswith('Sr. No.'))
for r in range(top + 1, ws.max_row + 1):
    no, ono = ws.cell(r, 6).value, ws.cell(r, 24).value
    if no == 'G-1': ws.cell(r, 9).value = '39191000'; ws.cell(r, 11).value = 'Inputs'; ws.cell(r, 19).value = 'Yes'
    if no == 'J-1': ws.cell(r, 9).value = '39201901'
    if no == 'P-12345678901234567': ws.cell(r, 6).value = 'P-1234'
    if no == 'Q-1':
        for c in range(2, 22): ws.cell(r, c).value = None
    if ono == 'S-5': ws.cell(r, 26).value = '64041000'
    if ono in ('S-6', 'L-1'): ws.cell(r, 26).value = '64039990'
    if ono == 'S-1' and ws.cell(r, 30).value not in (None, ''): ws.cell(r, 24).value = 'S-1B'    # the second S-1 (IGST) was a typo in the sales book
wb.save(xl)
res2 = v.run([xl])
check(res2['problems'] == [], 'edited Excel passes: %s' % res2['problems'][:3])
check(res2['json'] is not None, 'JSON written after fixes')
g = [L for L in res2['ins'] if L['inum'] == 'G-1'][0]; check(g['amt'] == 1260, 'eligible amount filled from total tax')

# ---------------- 3. the JSON is in the utility macro's layout
j = json.loads(res2['json'])
check(list(j) == ['gstin', 'fromFp', 'toFp', 'refundRsn', 'version', 'rvslData', 'stmt01A'] and j['version'] == '3.0' and j['refundRsn'] == 'INVITC', 'top keys')
check(j['rvslData'] == {'rvslCGST': {'tolIGST': '0.00', 'tolCGST': '0.00', 'tolSGST': '0.00', 'tolCess': '0.00'}, 'rvslOthr': {'tolIGST': '0.00', 'tolCGST': '0.00', 'tolSGST': '0.00', 'tolCess': '0.00'}}, 'reversal block')
ind = [d for d in j['stmt01A'] if 'istype' in d]; outd = [d for d in j['stmt01A'] if 'ostype' in d]
check([d['sno'] for d in j['stmt01A']] == [str(i) for i in range(1, len(j['stmt01A']) + 1)], 'sno 1..n, inward first')
check(list(ind[0]) == ['sno', 'istype', 'stin', 'supNm', 'idtype', 'inum', 'idt', 'rtnprd2B', 'hsn'], 'inward document keys')
check(list(ind[0]['hsn'][0]) == ['hnum', 'txRt', 'txVal', 'iamt', 'camt', 'samt', 'cess', 'ttaxpd', 'catgry', 'itcavl', 'itcelg', 'itcamt'], 'inward line keys')
check(list(outd[0]) == ['sno', 'ostype', 'odtype', 'oinum', 'oidt', 'ohsn'] and list(outd[0]['ohsn'][0]) == ['hnum', 'txRt', 'txVal', 'iamt', 'samt', 'camt', 'cess'], 'outward keys')
bb = [d for d in ind if d['inum'] == 'B/55'][0]; check(len(bb['hsn']) == 2, 'one document, two HSN lines')
s2 = [d for d in outd if d['oinum'] == 'S-2'][0]; check(len(s2['ohsn']) == 2, 'multi-rate sale = one document, two lines')
tin = round(sum(h['txVal'] for d in ind for h in d['hsn']), 2); check(tin == round(sum(L['val'] for L in res2['ins']), 2), 'JSON inward total = lines')
check(all(h['ttaxpd'] == round(h['iamt'] + h['camt'] + h['samt'] + h['cess'], 2) for d in ind for h in d['hsn']), 'ttaxpd = sum of taxes')
check(all(h['itcamt'] <= h['ttaxpd'] for d in ind for h in d['hsn']), 'itcamt <= ttaxpd')

# ---------------- 4. switches: notes on, B2C-Small on
res3 = v.run(F, opts=dict(notes=True, b2cs=True))
sm = [L for L in res3['outs'] if L['ostype'] == 'B2C-Small']
check(len(sm) == 2 and all(L['inum'] == 'B2COTH' and L['idt'] == dt.date(2017, 7, 1) for L in sm), 'B2C-Small one consolidated document, one line per rate')
check(sum(L['val'] for L in sm) == 16000 and [L['hsn'] for L in sm if L['rate'] == 5] == ['64029990'], 'B2C-Small totals and HSN')
check(any(L['dtype'] == v.CN and L['inum'] == 'CN-9' for L in res3['outs']), 'sales credit note entered when switched on')
check(any(L['dtype'] == v.CN and L['inum'] == 'CN-1' for L in res3['ins']), 'purchase credit note entered when switched on')

# ---------------- 5. input services after 1 Nov 2026
j2 = json.load(open(F[0])); j2['data']['rtnprd'] = '112026'
for b in j2['data']['docdata']['b2b']:
    for i in b['inv']: i['dt'] = i['dt'][:6] + '2026'
os.makedirs(D + '/2026', exist_ok=True); json.dump(j2, open(D + '/2026/2b.json', 'w'))
g2 = json.load(open(F[1])); g2['fp'] = '112026'
for b in g2['b2b']:
    for i in b['inv']: i['idt'] = i['idt'][:6] + '2026'
json.dump(g2, open(D + '/2026/gstr1.json', 'w'))
wbp = openpyxl.load_workbook(F[2]); wsp = wbp.active
for r in wsp.iter_rows(min_row=3):
    for c in (r[1], r[3]):
        if isinstance(c.value, str) and c.value.endswith('-24'): c.value = c.value[:-2] + '26'
wbp.save(D + '/2026/purchase_register.xlsx')
res4 = v.run([D + '/2026/2b.json', D + '/2026/gstr1.json', D + '/2026/purchase_register.xlsx'])
n2 = [L for L in res4['ins'] if L['inum'] == 'N-1'][0]
check(n2['p2b'] == '11-2026' and n2['elg'] == 'Yes' and n2['amt'] == 900, 'services availed Nov 2026 are eligible')

# ---------------- 5b. memory: next month, no register line for an invoice -> HSN from what was learned
res5 = v.run(F[:2], settings=res['learned'])
a5 = [L for L in res5['ins'] if L['inum'] == 'A-101'][0]
check(a5['hsn'] == '59031090' and a5['cat'] == 'Inputs' and 'supplier history' in a5['status'], 'remembered HSN used when the register is missing')
check(('No purchase register uploaded', '') in [(r['kind'], r['doc']) for r in res5['review']], 'missing register is flagged')

# ---------------- 6. the utility rules one by one
G = '32AAXFM8853E1ZT'
base = v.in_line(istype=v.T_REG, stin='32AAACA1111A1Z5', name='X', inum='A1', idt=dt.date(2024, 11, 5), hsn='5903', rate=18, cat='Inputs', val=100, camt=9, samt=9, blk='No', elg='Yes', amt=18, p2b='11-2024')
def ci(**k):
    L = dict(copy.deepcopy(base), **k); L['ttax'] = k.get('ttax', v.total_tax(L)); return v.check_in(L, G, '112024')
check(ci() == [], 'good line passes')
check(ci(stin=G) == ['GSTIN of Supplier field shall not be same as the GSTIN of refund applicant'], 'own GSTIN')
check(ci(istype=v.T_IMPG, iamt=None) == ['Please Enter Port Code'], 'import needs port code')
check(ci(istype=v.T_IMPG, port='INCOK1', dtype=v.DN) == ['Valid Document Type for selected Type of Inward Supply is Invoice/Bill of Entry'], 'import doc type')
check(ci(istype=v.T_IMPG, port='INCOK1') == ['Please enter only Integrated tax value for inward supplies'], 'import IGST only')
check(ci(istype=v.T_IMPG, port='INCOK', iamt=18, camt=None, samt=None) == ['Please Enter valid Port Code'], 'port code 6 chars')
check(ci(istype=v.T_ISD, hsn='', rate=None, iamt=1, camt=9, samt=9) == [], 'ISD: no HSN, all three taxes allowed')
check(ci(iamt=1) == ['Please enter either Integrated tax or (Central and State) tax value for inward supplies'], 'not all three')
check(ci(samt=None) == ['Please enter either Integrated tax or (Central and State)tax  value for inward supplies'], 'CGST without SGST')
check(ci(ttax=17) == ['Total Tax Paid must be equal to the sum of IGST, CGST, SGST/UT and Cess amounts entered in Columns 13, 14, 15 and 16'], 'total tax')
check(ci(amt=19) == ['Eligible ITC cannot exceed the Total Tax and Cess Paid'], 'eligible amount cap')
check(ci(elg='Partially', amt=None) == ['Please enter the amount of eligible ITC. If no amount is eligible, enter 0'], 'partial needs amount')
check(ci(p2b='2024-11') == ["Invalid input. The GSTR-2B Return Period field shall accept either a valid period in MM-YYYY format or the value 'NA'"], '2B period format')
check(ci(p2b='') == ['Please Enter 2B return period'] and ci(istype=v.T_RCMU, stin=G, p2b='') == [], '2B period needed except unregistered RCM')
check(ci(rate=123) == ['Tax rate can take only 2 +ve digits numeric value followed by 2 decimal value'], 'rate format')
check(ci(cat='') == ['Please select Category of Inward Supplies'], 'category')
check(ci(name='A/B') == ['Invalid format. Only alphanumeric, numeric, alphabets, and all special characters are allowed, except inverted commas (") and slash (/)'], 'name characters')
check(ci(val=10) == ['Sum of tax paid(IGST,CGST,SGST) on inward supplies should be less than or equal to taxable value of inward supplies'], 'taxable not less than tax')
check(ci(idt=dt.date(2017, 6, 30)) == ['Invoice Date cannot be before 01-Jul-2017 for inward supplies'], 'date before GST')
ob = v.out_line(ostype='B2B', inum='S1', idt=dt.date(2024, 11, 5), hsn='6402', rate=5, val=100, camt=2.5, samt=2.5)
def co(**k): return v.check_out(dict(copy.deepcopy(ob), **k), '112024')
check(co() == [] and co(ostype='B2C-Large', iamt=5, camt=None, samt=None) == [], 'good outward lines')
check(co(ostype='B2C-Large', iamt=None) != [], 'B2C-Large CGST refused')
check(co(hsn='') == ['Please Enter a HSN/SAC'] and co(rate=None) == ['Please Enter a tax rate'], 'outward HSN and rate mandatory')
check(co(ostype='B2C-Small', inum='B2COTH', idt=dt.date(2017, 7, 1), iamt=1) == [], 'B2C-Small any tax mix')
# cross-line rules
a = dict(copy.deepcopy(base), row=20); b = dict(copy.deepcopy(base), row=21, hsn='6406')
check(v.cross_checks([a, b], []) == [], 'same invoice, different HSN is fine')
c = dict(copy.deepcopy(base), row=22)
check(v.cross_checks([a, c], [])[0][1] == 'Inward Invoice with Duplicate Entry in row Number 20', 'same invoice + HSN + rate + category = duplicate')
d = dict(copy.deepcopy(base), row=23, hsn='6406', idt=dt.date(2024, 11, 6))
check(v.cross_checks([a, d], [])[0][1].startswith('Inward Invoice date inconsistency'), 'date must match across lines')
e = dict(copy.deepcopy(base), row=24, hsn='6406', p2b='12-2024')
check(v.cross_checks([a, e], [])[0][1] == 'GSTR2B Period should be same across all line items of the document', '2B period must match')
cn = dict(copy.deepcopy(base), row=25, dtype=v.CN); dn = dict(copy.deepcopy(base), row=26, dtype=v.DN)
check(any('Credit note and debit note' in m for _, m in v.cross_checks([cn, dn], [])), 'credit/debit note same number')
head = dict(gstin=G, f='112024', t='102024', rvsl=[0, 0, 0, 0], rvsl_oth=[0, 0, 0, 'x'])
check('To Return period cannot be less than From Return period' in v.check_header(head) and any('Invalid value' in m for m in v.check_header(head)), 'header checks')

# ---------------- 7. command line
r = subprocess.run([sys.executable, '-m', 'gstrefund', xl, '-o', os.path.join(D, 'cli')], capture_output=True, text=True, cwd=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
check('JSON:' in r.stdout and os.path.exists(os.path.join(D, 'cli.json')), 'CLI writes JSON from the edited Excel')
print('ALL %d CHECKS PASSED' % ok)
