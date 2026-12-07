"""Full check on the simulated client (tests/make_sim_full.py): every built step, every utility macro rule, the page.
Run:  python3 tests/make_sim_full.py /tmp/simfull && python3 tests/test_full.py /tmp/simfull"""
import copy, datetime as dt, io, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gstrefund as v
from gstrefund.rules import RULES
from python_calamine import CalamineWorkbook as W

D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/simfull'
P = [os.path.join(D, f) for f in ('2b_full.xlsx', 'gstr1_full.json', 'purchase_full.xlsx', 'sales_full.xlsx')]
ME = '32AAXFM8853E1ZT'
bad = 0; ok = 0
def check(cond, what):
    global bad, ok
    print(('ok   ' if cond else 'FAIL ') + what); bad += (not cond); ok += bool(cond)
def kinds(res, k): return [x for x in res['review'] if x['kind'] == k]
def line(res, inum): return [L for L in res['ins'] if L['inum'] == inum]

# ======================= A-C. read 2B, ITC filter, cards =======================
r0 = v.run(P)
cards = {c['src'] + '|' + (c['name'] or c['inum']): c for c in r0['cards']}
srcs = sorted({c['src'] for c in r0['cards']})
check(srcs == sorted(['B2B (SEZ invoice)', 'B2BA', 'B2B-CDNR', 'B2B-DNR', 'ISD', 'IMPG', 'IMPGSEZ', 'ECO', 'Purchase register (no GSTIN)']),
      'B.2/B.3/C/D: a card for SEZ invoice, amendment, credit note, debit note, ISD, import, SEZ goods, e-commerce and each party without GSTIN')
check(not any(c['src'] in ('B2B(Rejected)', 'B2B (ITC Reversal)') for c in r0['cards']) and
      {e['src']: e['action'] for e in r0['held'] if e['src'] in ('B2B', 'B2B(Rejected)', 'B2B (ITC Reversal)')} ==
      {'B2B': 'Left out: 2B says ITC not available', 'B2B(Rejected)': 'Left out: ITC rejected', 'B2B (ITC Reversal)': 'Left out: ITC reversal (credit cannot be claimed)'},
      'C.1: ITC No / rejected / reversed are only listed - no card')
sez = cards['B2B (SEZ invoice)|SEZ SOFT SERVICES']
check(sez['enter_as'] == v.T_SEZS and not line(r0, 'Z-1'), 'B.2: SEZ invoice type read; held as a card (default Import of Services from SEZ), not entered as a normal purchase')
check(cards['IMPG|1234567']['port'] == 'INCOK1' and cards['IMPG|1234567']['itc'] == '' and cards['IMPGSEZ|SEZ GOODS UNIT']['port'] == 'INCOK4',
      'C.2: imports have no ITC column - still a card; port code read')
check(cards['B2B-CDNR|NOTE SUPPLIER']['dtype'] == v.CN and cards['B2B-DNR|DEBIT SUPPLIER']['dtype'] == v.DN, 'notes: document type read')
check(cards['B2BA|AMEND TRADERS']['orig_inum'] == 'A-1' and cards['B2BA|AMEND TRADERS']['val'] == 9000, 'amendment: original number and revised amounts read')
check(all(not c['decision'] for c in r0['cards']), 'no decision yet: nothing entered from the cards')
check(len(line(r0, 'A-1')) == 1 and not line(r0, 'A-1R'), 'before the decision the original invoice A-1 stays')

# ======================= E. cross-check =======================
dis = {x['doc']: x['detail'] for x in kinds(r0, '2B and purchase register disagree')}
check('T-1' in dis and 'IGST: 2B 1,800.00, register 0.00' in dis['T-1'] and 'CGST: 2B 0.00, register 900.00' in dis['T-1'],
      'E.3: tax type checked column by column (2B IGST, register CGST+SGST) - the combined total agrees but it is flagged')
rep = {x['doc']: x['detail'] for x in kinds(r0, 'Same line more than once in the purchase register')}
check('D-1' in rep and 'counted twice' in rep['D-1'], 'E.4: line entered twice - 2B total equals the register without the repeat -> flagged "counted twice"')
check('E-1' not in rep, 'E.4: two identical lines that 2B confirms (both real) -> not flagged')
check(not kinds(r0, 'Same line more than once in the sales register'), 'E.4: sales repeat confirmed by GSTR-1 -> not flagged')
check({x['doc'] for x in kinds(r0, 'In purchase register, not in the uploaded 2B')} >= {'Y-1'}, 'E.5: register bills not in 2B listed (not claimed)')

# ======================= F. settings pages data =======================
check([x['gstin'] for x in r0['hsnfix']] == ['32AAACH1007H1Z5'], 'F.3: HSN-by-supplier list shows the supplier whose register lines have no HSN')
check({g['group']: g['cat'] for g in r0['groups']}.get('Consumables') == 'Inputs', 'F.3: stock group list with the category the tool gives')
check(len(r0['rules']) == len(RULES) and not any(x['confirmed'] for x in r0['rules']), 'F.4: tool rules listed, none confirmed yet')

# ======================= decisions + settings applied =======================
E = {}
for c in r0['cards']:
    ed = {}
    if c['src'] == 'ISD': ed = dict(val=10000)
    if c['src'] == 'IMPG': ed = dict(name='SHENZHEN SHOE CO', hsn='64061020')
    if c['src'] == 'IMPGSEZ': ed = dict(hsn='64062000')
    if c['src'] == 'ECO': ed = dict(hsn='64029990', cat='Inputs')
    if c['src'] == 'B2B-DNR': ed = dict(hsn='54011000')
    if c['name'] == 'FOREIGN CLOUD INC': ed = dict(istype=v.T_IMPS)
    E[c['id']] = dict(action='enter', edits=ed)
st = dict(decisions=E, supplier_hsn_fix={'32AAACH1007H1Z5': {'hsn': '59039090'}}, group_category={'Consumables': 'Input Services'},
          rules_confirmed={k: '08-12-2026' for k, _ in RULES})
r1 = v.run(P, (0, 0, 0, 0), (0, 0, 0, 0), {}, copy.deepcopy(st))
check(r1['problems'] == [] and r1['json'], 'after the decisions and settings: no utility error, JSON made')
check(not line(r1, 'A-1') and line(r1, 'A-1R')[0]['val'] == 9000 and line(r1, 'A-1R')[0]['hsn'] == '64069090',
      'B.3: amendment entered - replaces the original A-1, matched with the register for HSN')
cn = line(r1, 'CN-5')[0]
check(cn['dtype'] == v.CN and cn['hsn'] == '54011000' and cn['camt'] == 90, 'B.3: credit note entered, HSN from the supplier\'s other purchases')
check(line(r1, 'DN-2')[0]['dtype'] == v.DN and line(r1, 'DN-2')[0]['hsn'] == '54011000', 'B.3: debit note entered with the HSN typed on the card (Edit)')
z = line(r1, 'Z-1')[0]
check(z['istype'] == v.T_SEZS and z['iamt'] == 3600 and z['camt'] is None and z['p2b'] == '' and z['hsn'] == '998314', 'B.2: SEZ invoice entered as Import of Services (SEZ to DTA), IGST only, 2B period blank')
eco = line(r1, 'EC-9')[0]
check(eco['istype'] == v.T_REG and eco['stin'] == '32AAACO1013O1Z9' and eco['hsn'] == '64029990', 'B.3: e-commerce document entered with the operator\'s GSTIN')
isd = line(r1, 'ISD-1')[0]
check(isd['istype'] == v.T_ISD and isd['val'] == 10000 and isd['hsn'] == '' and isd['rate'] is None and isd['cat'] == 'Input Services' and isd['camt'] == 500,
      'D.3: ISD credit entered: taxable value typed, no HSN/rate (locked in the utility), Input Services')
imp = line(r1, '1234567')[0]
check(imp['istype'] == v.T_IMPG and imp['stin'] == ME and imp['port'] == 'INCOK1' and imp['name'] == 'SHENZHEN SHOE CO' and imp['iamt'] == 9000 and imp['cat'] == 'Inputs',
      'D.3: import of goods entered: own GSTIN, port code, supplier name typed, IGST only, category from the HSN rule')
sg = line(r1, '7654321')[0]
check(sg['istype'] == v.T_SEZG and sg['stin'] == '32AAACG1015G1Z7' and sg['port'] == 'INCOK4' and sg['p2b'] == '11-2026', 'D.3: goods from an SEZ entered with port code and 2B period')
lt = line(r1, 'LT-1')[0]
check(lt['istype'] == v.T_RCMU and lt['stin'] == ME and lt['camt'] == 100 and lt['samt'] == 100 and lt['p2b'] == '' and lt['hsn'] == '996511',
      'D.4: purchase without GSTIN entered as reverse charge (unregistered): own GSTIN, tax = 4000 x 5% within the state, no 2B period')
fc = line(r1, 'FC-1')[0]
check(fc['istype'] == v.T_IMPS and fc['iamt'] == 9000 and fc['camt'] is None and fc['cat'] == 'Input Services' and fc['elg'] == 'Yes',
      'D.4: import of services: IGST = 50000 x 18%, Input Services, eligible (invoice month Nov 2026)')
check(line(r1, 'H-1')[0]['hsn'] == '59039090', 'F.3: HSN typed for the supplier fills the register line that had none')
check(line(r1, 'K-1')[0]['cat'] == 'Input Services', 'F.3: stock group set to Input Services on the page')
check(all(x['confirmed'] for x in r1['rules']), 'F.4: rules confirmed for the client')
check(not kinds(r1, 'Purchase without GSTIN in the register'), 'decided parties no longer listed as "without GSTIN"')
check({e['src'] for e in r1['held']} == {'B2B', 'B2B(Rejected)', 'B2B (ITC Reversal)'}, 'entered cards leave the "not entered" list')
r2 = v.run(P, (0, 0, 0, 0), (0, 0, 0, 0), {}, dict(st, decisions={k: dict(action='leave', edits={}) for k in E}))
check(not line(r2, 'Z-1') and not line(r2, 'LT-1') and all(e['action'] == 'Left out (CA decision)' for e in r2['held'] if e.get('card')), 'Leave out keeps them out and says so')
r3 = v.run(P, opts=dict(notes=True))
check(line(r3, 'CN-5') and line(r3, 'DN-2') and not line(r3, 'Z-1'), '"Enter credit/debit notes" switch enters the note cards only')

# ======================= the JSON =======================
j = json.loads(r1['json']); docs = {d['inum']: d for d in j['stmt01A'] if 'inum' in d}
check(docs['1234567'].get('portcd') == 'INCOK1' and 'rtnprd2B' in docs['1234567'], 'JSON: import has port code and 2B period')
check('rtnprd2B' not in docs['FC-1'] and 'rtnprd2B' not in docs['LT-1'] and 'rtnprd2B' not in docs['Z-1'], 'JSON: no 2B period for import of services and reverse charge (unregistered)')
check('hnum' not in docs['ISD-1']['hsn'][0] and 'txRt' not in docs['ISD-1']['hsn'][0], 'JSON: ISD line without HSN and rate')
check(len(docs['S/7']['hsn']) == 2, 'JSON: one document, two HSN lines')
check(all('portcd' not in d for k, d in docs.items() if k not in ('1234567', '7654321')), 'JSON: port code only for imports of goods')

# ======================= Excel: order and the decisions sheet =======================
xl = os.path.join(tempfile.mkdtemp(), 'out.xlsx'); v.to_excel(r0, xl); wb = W.from_path(xl)
check(wb.sheet_names[:5] == ['Statement 1A', 'CA decisions', 'For review', 'Problems', 'Not entered (CA)'], 'Excel sheets in the order: decisions, cross-check, utility errors')
dec = wb.get_sheet_by_name('CA decisions').to_python()
check(sum(1 for r in dec[1:] if r[13] == 'Not decided') == len(r0['cards']) and any(str(r[1]).startswith('NOT YET') or str(r[1]) == 'NOT YET CONFIRMED' for r in dec), 'Excel: every card and every unconfirmed rule listed')
xl1 = os.path.join(tempfile.mkdtemp(), 'out1.xlsx'); v.to_excel(r1, xl1)
rr = v.run([xl1])
check(rr['problems'] == [] and json.loads(rr['json'])['stmt01A'] == j['stmt01A'], 'the Excel re-checks to the same JSON')

# ======================= every utility macro rule =======================
base = v.in_line(istype=v.T_REG, stin='32AAACR1001R1Z5', name='A', inum='R-1', idt=dt.date(2026, 11, 5), hsn='5903', rate=18, cat='Inputs', val=1000,
                 camt=90, samt=90, blk='No', elg='Yes', amt=180, p2b='11-2026'); base['ttax'] = 180
def ci(**k): return v.check_in(dict(copy.deepcopy(base), **k), ME, '112026')
H = lambda **k: v.check_header(dict(dict(gstin=ME, f='112026', t='112026', rvsl=['0'] * 4, rvsl_oth=['0'] * 4), **k))
check(H(gstin='') == ['Mandatory Field'] and H(gstin='32ABC') == ['GSTIN is not available/incorrect'], 'macro: header GSTIN blank / wrong')
check(H(f='') == ['From Return Period- Value should be numeric'], 'macro: blank From period gives the macro\'s own (numeric) message')
check(H(f='132024') == ['Please enter valid From Return period'] and H(f='132026')[0] == 'From Return period cannot be future date', 'macro: From period month 13 (as the macro: Jan of next year, a later message wins)')
check(H(f='112016') == ['From Return period cannot be before 01-Jul-2017'], 'macro: year before 2017 (the later message of the macro wins)')
check(H(f='062017') == ['From Return period cannot be before 01-Jul-2017'], 'macro: period before Jul 2017')
check(H(t='112030') == ['To Return period cannot be future date'], 'macro: future period')
check(H(f='122026', t='112026') == ['To Return period cannot be less than From Return period'], 'macro: To before From')
check(H(f='11-2026') == ['From Return Period- Value should be numeric'], 'macro: period not numeric')
check(H(rvsl=['', '0', '0', '0'])[0].endswith("If there are no reversals, enter '0'") and 'Invalid value' in H(rvsl=['1.234', '0', '0', '0'])[0], 'macro: reversal blank / format')
check(ci(inum='000') == ['Invoice No cannot be 0 and special characters alone'], 'macro: invoice no. 000 counts as 0')
check(ci(idt=None) == ['As GSTIN is entered, Invoice Date for inward supplies received is mandatory'], 'macro: blank inward date')
check(ci(idt=None, idt_raw='31-02-2026') == ['Either Invalid date or please enter Inward supplies Invoice/Doc Date in dd-mm-yyyy format'], 'macro: invalid inward date')
check(ci(amt=100.123) == ['Eligible ITC can be a maximum of the sum total of Total Tax and Cess Paid, restricted to two decimal places'], 'macro: eligible amount decimals')
check(ci(amt=200) == ['Eligible ITC cannot exceed the Total Tax and Cess Paid'], 'macro: eligible above total tax')
check(ci(istype=v.T_IMPG, stin=ME, port='', dtype=v.DOC) == ['Please Enter Port Code'] and ci(istype=v.T_IMPG, stin=ME, port='INC', dtype=v.DOC) == ['Please Enter valid Port Code'], 'macro: port code')
check(ci(istype=v.T_IMPG, stin=ME, port='INCOK1', dtype=v.CN) == ['Valid Document Type for selected Type of Inward Supply is Invoice/Bill of Entry'], 'macro: imports must be Invoice/Bill of Entry')
check(ci(istype=v.T_IMPG, stin=ME, port='INCOK1', camt=90, samt=90) == ['Please enter only Integrated tax value for inward supplies'], 'macro: imports IGST only')
check(ci(stin=ME) == ['GSTIN of Supplier field shall not be same as the GSTIN of refund applicant'], 'macro: supplier GSTIN = own GSTIN')
check(ci(istype=v.T_ISD, hsn='', rate=None, iamt=10, camt=90, samt=90, amt=190, ttax=190) == [], 'macro: ISD needs no HSN or rate and may carry IGST with CGST/SGST')
o = v.out_line(ostype='B2B', inum='00', idt=dt.date(2026, 11, 5), hsn='6402', rate=5, val=100, camt=2.5, samt=2.5)
check(v.check_out(o, '112026') == ['Invoice No cannot be 0 and special characters alone for outward supplies issued'], 'macro: outward invoice no. 00')
check(v.check_out(dict(o, inum='S1', idt=None), '112026') == ['Please enter Invoice Date for outward supplies issued'], 'macro: blank outward date')
# across lines - as the macro: every line of the document is marked; duplicates only when nothing is marked
L = lambda row, **k: dict(copy.deepcopy(base), row=row, **k)
a, b, c = L(20), L(21, hsn='6406', name='B'), L(22, hsn='6407')
m = v.cross_checks([a, b, c], [])
check(sorted(x['row'] for x, _ in m) == [20, 21, 22] and {mm for _, mm in m} == {'Name of Supplier should be same across all line items of the document'},
      'macro: a name difference marks every line of the document')
m = v.cross_checks([a, b, L(23), L(30, inum='X-9'), L(31, inum='X-9')], [])
check(not any('Duplicate' in mm for _, mm in m), 'macro: duplicate check skipped while any document has a "same across" mark')
m = v.cross_checks([L(30, inum='X-9'), L(31, inum='X-9')], [])
check([mm for _, mm in m] == ['Inward Invoice with Duplicate Entry in row Number 30'], 'macro: duplicate line')
m = v.cross_checks([L(40, inum='N-1', dtype=v.CN), L(41, inum='N-1', dtype=v.DN, hsn='6406')], [])
check([mm for _, mm in m] == ['Inward Invoice with Duplicate Entry in row Number 40'], 'macro: credit and debit note with one number')
m = v.cross_checks([L(50, inum='P-1', istype=v.T_IMPG, port='INCOK1'), L(51, inum='P-1', istype=v.T_IMPG, port='INMAA1', hsn='6406')], [])
check({mm for _, mm in m} == {'Port Code should be same across all line items of the document'}, 'macro: port code same across the document')
m = v.cross_checks([L(60, inum='Q-1'), L(61, inum='Q-1', p2b='', hsn='6406')], [])
check(m == [], 'macro: a blank 2B period is not compared')
ob = lambda row, **k: v.out_line(**dict(dict(ostype='B2B', inum='S-1', idt=dt.date(2026, 11, 5), hsn='6402', rate=5, val=100, camt=2.5, samt=2.5), **k), row=row)
m = v.cross_checks([], [ob(20), ob(21, ostype='B2C-Large', hsn='6403')])
check({x['row'] for x, _ in m} == {20, 21} and {mm for _, mm in m} == {'Outward Type should be same across all line items of the document'}, 'macro: outward type same across the document')
# what the utility fills or locks
h = dict(gstin=ME, f='112026', t='112026', rvsl=['0'] * 4, rvsl_oth=['0'] * 4)
x1 = v.in_line(istype=v.T_REG, stin='32AAACR1001R1Z5', name='A', inum='R-9', idt=dt.date(2026, 11, 5), port='INCOK1', hsn='5903', rate=18, cat='Inputs', val=100, camt=9, samt=9, elg='Yes', amt=18, p2b='11-2026')
x2 = v.in_line(istype=v.T_IMPS, stin='', name='B', inum='F-9', idt=dt.date(2026, 11, 5), hsn='9983', rate=18, cat='Input Services', val=100, iamt=18, elg='No', amt=5, p2b='NA')
x3 = v.in_line(istype=v.T_ISD, stin='32AAACI1014I1Z3', name='C', inum='I-9', idt=dt.date(2026, 11, 5), hsn='9983', rate=18, cat='Input Services', val=100, camt=9, samt=9, elg='Yes', amt=18, p2b='11-2026')
v.finalize(h, [x1, x2, x3], [])
check(x1['port'] == '' and x2['stin'] == ME and x2['p2b'] == '' and x2['amt'] == 0 and x3['hsn'] == '' and x3['rate'] is None,
      'macro: port blank except imports of goods; own GSTIN and blank 2B period for import of services; Eligible No -> 0; ISD HSN/rate blank')

# ======================= the page: cards, Enter / Leave out / Edit, settings =======================
os.environ['CLIENT_DATA'] = tempfile.mkdtemp()
import importlib, app as A
importlib.reload(A)
c = A.app.test_client()
f = lambda p: (open(p, 'rb'), os.path.basename(p))
base_form = {'r1_%d' % i: '0' for i in range(4)} | {'r2_%d' % i: '0' for i in range(4)}
html = c.post('/', data=base_form | dict(f2b=f(P[0]), fg1=f(P[1]), fpreg=f(P[2]), fsreg=f(P[3])), content_type='multipart/form-data').get_data(as_text=True)
k = next(iter(A.STORE))
check('<h2>1. Decisions' in html and '<h2>2. Cross-check' in html and '<h2>3. Utility errors' in html and
      html.index('<h2>1. Decisions') < html.index('<h2>2. Cross-check') < html.index('<h2>3. Utility errors'), 'page: decisions, then cross-check, then utility errors')
cid = next(x['id'] for x in A.STORE[k]['res']['cards'] if x['src'] == 'B2B-CDNR')
c.post('/v3/%s/decide' % k, data=dict(id=cid, action='enter'))
check(any(L['inum'] == 'CN-5' for L in A.STORE[k]['res']['ins']), 'page: Enter on a card puts the note in 1A')
iid = next(x['id'] for x in A.STORE[k]['res']['cards'] if x['src'] == 'ISD')
c.post('/v3/%s/decide' % k, data=dict(id=iid, action='edit', val='10000'))
isd = [L for L in A.STORE[k]['res']['ins'] if L['inum'] == 'ISD-1']
check(isd and isd[0]['val'] == 10000, 'page: Edit + Save and enter uses the typed taxable value')
c.post('/v3/%s/decide' % k, data=dict(id=cid, action='leave'))
check(not any(L['inum'] == 'CN-5' for L in A.STORE[k]['res']['ins']), 'page: Leave out takes it out again')
c.post('/v3/%s/decide' % k, data=dict(id=cid, action='clear'))
check(next(x for x in A.STORE[k]['res']['cards'] if x['id'] == cid)['decision'] == '', 'page: Undo clears the decision')
c.post('/v3/%s/hsn' % k, data={'h|32AAACH1007H1Z5': '59039090'})
check(any(L['inum'] == 'H-1' and L['hsn'] == '59039090' for L in A.STORE[k]['res']['ins']), 'page: HSN by supplier saved and used')
c.post('/v3/%s/groups' % k, data={'g|Consumables': 'Input Services'})
check(any(L['inum'] == 'K-1' and L['cat'] == 'Input Services' for L in A.STORE[k]['res']['ins']), 'page: stock group category saved and used')
c.post('/v3/%s/rules' % k, data={x: 'on' for x, _ in RULES})
check(all(x['confirmed'] for x in A.STORE[k]['res']['rules']), 'page: rules confirmed')
c.post('/v3/%s/decide_all' % k, data=dict(src='Purchase register (no GSTIN)', action='enter'))
check(any(L['inum'] == 'LT-1' for L in A.STORE[k]['res']['ins']), 'page: "Enter all open" for a group of cards')
saved = json.load(open(os.path.join(os.environ['CLIENT_DATA'], ME + '.json')))
check(set(saved) >= {'decisions', 'supplier_hsn_fix', 'group_category', 'rules_confirmed', 'supplier_hsn'}, 'page: everything is kept per client for next month')
html = c.post('/', data=base_form | dict(f2b=f(P[0]), fg1=f(P[1]), fpreg=f(P[2]), fsreg=f(P[3])), content_type='multipart/form-data').get_data(as_text=True)
k2 = [x for x in A.STORE if x != k][0]
check(any(L['inum'] == 'LT-1' for L in A.STORE[k2]['res']['ins']) and any(L['inum'] == 'ISD-1' for L in A.STORE[k2]['res']['ins']), 'next upload: saved decisions are used again')
check(c.get('/v3/%s/dl/xlsx' % k2).status_code in (200, 404) and c.get('/v3/dl/%s/xlsx' % k2).status_code == 200, 'page: Excel download')

print('%d checks passed, %d failed' % (ok, bad)); sys.exit(bad > 0)
