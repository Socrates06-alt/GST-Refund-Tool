"""The offline utility's own validation rules (same messages as its macro), line by line and across lines of a document."""
import datetime as dt
import re
from .common import AMT_RE, B2C_SMALL_DT, B2C_SMALL_NO, CATS, DOC, DOC_TYPES, GSTIN_RE, IGST_ONLY, INV_RE, IN_TYPES, MAX_ROWS, NEED_SUP_GSTIN, NO_2B_PERIOD, OUT_TYPES, P2B_RE, PORT_NEEDED, PORT_RE, RATE_RE, RVSL_RE, SELF_GSTIN, T_ISD, YNP, fp_date, fy, num, r2, total_tax

def _dt_errs(d, to_fp, side):
    e = []
    if d is None: return ['Either Invalid date or please enter %s supplies Invoice/Doc Date in dd-mm-yyyy format' % ('Inward' if side == 'in' else 'outward')]
    w = 'inward' if side == 'in' else 'outward'
    if d > dt.date.today(): e.append('Future date is not allowed for Invoice Details/Date of %s supplies' % w)
    if d < dt.date(2017, 7, 1): e.append('Invoice Date cannot be before 01-Jul-2017 for %s supplies' % w)
    if to_fp and dt.date(d.year, d.month, 1) > fp_date(to_fp): e.append('Invoice Date cannot be greater than To Return period for %s supplies' % w)
    return e
def _amt_ok(x):
    """the macro's amount format: up to 15 digits and 2 decimals (the value as typed - not rounded first)"""
    return x is None or AMT_RE.match(('%.6f' % abs(x)).rstrip('0').rstrip('.') or '0')   # 6 places: float noise is not a typed decimal
def _isnum(x): return bool(re.match(r'^\s*[-+]?(\d+\.?\d*|\.\d+)\s*$', str(x)))
def _dateserial(y, m, d=1):
    """VBA DateSerial: month 13 is January of the next year, month 0 is December of the year before"""
    y += (m - 1) // 12; m = (m - 1) % 12 + 1
    try: return dt.date(y, m, d)
    except ValueError: return None
def _period_msgs(f, t):
    """the macro's checks on the two return periods, in its order (a later message replaces an earlier one)"""
    M = {}; numeric = True; dates = {}
    for k, p, nm in (('f', f, 'From'), ('t', t, 'To')):
        m = ''
        if p == '': m = 'Mandatory Field'
        if not re.match(r'^[0-1]{1}[0-9]{1}[0-9]{4}$', p): m = '%s Return Period is invalid' % nm
        M[k] = m
    for k, p in (('f', f), ('t', t)):
        if not _isnum(p): M[k] = 'From Return Period- Value should be numeric' if k == 'f' else 'To Period- Value should be numeric'; numeric = False
    for k, p, nm in (('f', f, 'From'), ('t', t, 'To')):
        if p == '' or not numeric: continue
        mo, yr = int(float(p[:2]) if _isnum(p[:2]) else 0), int(float(p[-4:]) if _isnum(p[-4:]) else 0)
        d = dates[k] = _dateserial(yr, mo)
        if yr < 2017: M[k] = '%s Return period cannot be earlier than 01-Jul-2017' % nm
        if mo > 12: M[k] = 'Please enter valid %s Return period' % nm
        if d and d > dt.date.today(): M[k] = '%s Return period cannot be future date' % nm
        if d and d < dt.date(2017, 7, 1): M[k] = '%s Return period cannot be before 01-Jul-2017' % nm
        if mo <= 0: M[k] = 'Please enter valid %s Return period' % nm
        if k == 't' and dates.get('f') and d and d < dates['f']: M[k] = 'To Return period cannot be less than From Return period'
    return [m for m in (M['f'], M['t']) if m]
def check_header(h):
    e = []
    g = (h['gstin'] or '').strip().upper()
    if g == '': e.append('Mandatory Field')
    elif not GSTIN_RE.match(g): e.append('GSTIN is not available/incorrect')
    e += _period_msgs(str(h.get('f') or '').strip(), str(h.get('t') or '').strip())
    for key, nm in (('rvsl', 'Reversal under Rules 38, 42, 43 and 17(5)'), ('rvsl_oth', 'Reversals - Others')):
        vals = [str(v).strip() for v in h[key]]
        if any(v == '' for v in vals): e.append("%s: Please enter the amount of reversals reported in GSTR-3B. If there are no reversals, enter '0'" % nm)
        elif not all(RVSL_RE.match(v) for v in vals): e.append('%s: Invalid value. Enter a numeric value with a maximum length of 15 digits and up to 2 decimal places' % nm)
    return e
def _zero_no(x):
    """the macro's 'Invoice No cannot be 0': 0, 00, 0.0 ... or /0"""
    return x == '/0' or bool(re.match(r'^\d+(\.\d+)?$', x) and float(x) == 0)
def check_in_early(L, gstin, to_fp):
    """the checks the macro runs before it records the document for the 'same across all line items' checks"""
    t = L['istype']; E = []
    if t not in IN_TYPES: return ['Please select Type of Inward Supply']
    if t in NEED_SUP_GSTIN:
        if not L['stin']: return ['Please Enter GSTIN of Supplier']
        if L['stin'] == gstin: return ['GSTIN of Supplier field shall not be same as the GSTIN of refund applicant']
        if not GSTIN_RE.match(L['stin']): return ['GSTIN of Supplier is not available/incorrect']
    if not L['name'].strip(): return ['Please Enter Supplier Name']
    if len(L['name']) > 100: return ['Supplier name must not exceed 100 characters']
    if '"' in L['name'] or '/' in L['name']: return ['Invalid format. Only alphanumeric, numeric, alphabets, and all special characters are allowed, except inverted commas (") and slash (/)']
    if L['dtype'] not in DOC_TYPES: return ['Please Select Type of Document']
    if t in PORT_NEEDED and L['dtype'] != DOC: return ['Valid Document Type for selected Type of Inward Supply is Invoice/Bill of Entry']
    if not L['inum']: return ['As GSTIN is entered, Invoice No for inward supplies received is mandatory']
    if not INV_RE.match(L['inum']): return ['Invoice No field can take max 16 digit value of alphanumeric and special character(/-)']
    if _zero_no(L['inum']): return ['Invoice No cannot be 0 and special characters alone']
    if t in PORT_NEEDED:
        if not L['port']: return ['Please Enter Port Code']
        if not PORT_RE.match(L['port']): return ['Please Enter valid Port Code']
    if L['idt'] is None and not str(L.get('idt_raw') or '').strip(): return ['As GSTIN is entered, Invoice Date for inward supplies received is mandatory']
    E = _dt_errs(L['idt'], to_fp, 'in')
    if E: return E[:1]
    return []
def check_in(L, gstin, to_fp):
    E = check_in_early(L, gstin, to_fp)
    if E: return E
    t = L['istype']
    if t != T_ISD:
        if not str(L['hsn']).strip(): return ['Please Enter a HSN/SAC']
        if not str(L['hsn']).isdigit() or len(str(L['hsn'])) not in (4, 6, 8): return ['Invalid HSN/SAC length. Please enter a code with 4, 6, or 8 digits only']
        if L['rate'] is None or str(L['rate']).strip() == '': return ['Please Enter a tax rate']
        if not RATE_RE.match(num(L['rate'])): return ['Tax rate can take only 2 +ve digits numeric value followed by 2 decimal value']
    if L['cat'] not in CATS: return ['Please select Category of Inward Supplies']
    if L['val'] is None: return ['As GSTIN is entered, Invoice Value for inward supplies received is mandatory']
    if L['val'] < 0: return ['Invoice Value for inward supplies received cannot be negative']
    if not _amt_ok(L['val']): return ['Invoice Value of inward supplies can take upto 15 digits numeric value followed by 2 decimal value']
    ig, cg, sg = L['iamt'], L['camt'], L['samt']
    if t in IGST_ONLY:
        if ig is None or cg is not None or sg is not None: return ['Please enter only Integrated tax value for inward supplies']
        if ig < 0: return ['Integrated tax value for inward supplies received cannot be negative']
    else:
        if t != T_ISD and ig is not None and cg is not None and sg is not None: return ['Please enter either Integrated tax or (Central and State) tax value for inward supplies']
        if ig is not None and ig < 0: return ['Integrated tax value cannot be negative for inward supplies']
        if ig is None and (cg is None or sg is None): return ['Please enter either Integrated tax or (Central and State)tax  value for inward supplies']
        if t != T_ISD and ig is not None and (cg is not None or sg is not None): return ['Please enter either Integrated tax or (Central and State)tax  value for inward supplies']
        if cg is not None and cg < 0: return ['Central tax value cannot be negative for inward supplies']
        if sg is not None and sg < 0: return ['State tax value cannot be negative for inward supplies']
    for x, nm in ((ig, 'Integrated Tax'), (cg, 'Central Tax'), (sg, 'State/Union Territories Tax')):
        if not _amt_ok(x): return ['%s of inward supplies can take upto 15 digits numeric value followed by 2 decimal value' % nm]
    if L['cess'] is not None and (L['cess'] < 0 or not _amt_ok(L['cess'])): return ['Cess value can take only 15 +ve digits numeric value followed by 2 decimal value']
    tt = L.get('ttax')
    if tt is None: return ['Please enter the Total Tax Paid (Sum of Columns 13, 14, 15 and 16)']
    if r2(tt) != total_tax(L): return ['Total Tax Paid must be equal to the sum of IGST, CGST, SGST/UT and Cess amounts entered in Columns 13, 14, 15 and 16']
    if L['blk'] not in YNP: return ['Please select Whether ITC blocked under Section 17(5) or not']
    if L['elg'] not in YNP: return ['Please select Eligible ITC']
    if L['elg'] in ('Yes', 'Partially'):
        if L['amt'] is None: return ['Please enter the amount of eligible ITC. If no amount is eligible, enter 0']
        if L['amt'] < 0: return ['Invalid input. Only positive numeric values are allowed in the Amount of Eligible ITC field']
        if not _amt_ok(L['amt']): return ['Eligible ITC can be a maximum of the sum total of Total Tax and Cess Paid, restricted to two decimal places']
        if r2(L['amt']) > r2(tt): return ['Eligible ITC cannot exceed the Total Tax and Cess Paid']
    if t not in NO_2B_PERIOD and not L['p2b']: return ['Please Enter 2B return period']
    if L['p2b'] and L['p2b'].upper() != 'NA' and not P2B_RE.match(L['p2b']): return ["Invalid input. The GSTR-2B Return Period field shall accept either a valid period in MM-YYYY format or the value 'NA'"]
    if ig is not None and L['val'] < ig: return ['Sum of tax paid(IGST,CGST,SGST) on inward supplies should be less than or equal to taxable value of inward supplies']
    if cg is not None and sg is not None and L['val'] < r2(cg + sg): return ['Sum of tax paid(IGST,CGST,SGST) on inward supplies should be less than or equal to taxable value of inward supplies']
    return []
def check_out(L, to_fp):
    t = L['ostype']
    if t not in OUT_TYPES: return ['Please select Type of Outward Supply']
    if t == 'B2C-Small' and (L['inum'] != B2C_SMALL_NO or L['idt'] != B2C_SMALL_DT or L['dtype'] != DOC):
        return ['B2C-Small must have No. B2COTH, date 01-07-2017 and Invoice/Bill of Entry (the utility fixes these)']
    if L['dtype'] not in DOC_TYPES: return ['Please Select Type of Document']
    if not L['inum']: return ['Please enter Invoice No. for outward supplies issued']
    if not INV_RE.match(L['inum']): return ['Invoice No field can take max 16 digit value of alphanumeric and special character(/-) for outward supplies issued']
    if _zero_no(L['inum']): return ['Invoice No cannot be 0 and special characters alone for outward supplies issued']
    if L['idt'] is None and not str(L.get('idt_raw') or '').strip(): return ['Please enter Invoice Date for outward supplies issued']
    E = _dt_errs(L['idt'], to_fp, 'out')
    if E: return E[:1]
    if not str(L['hsn']).strip(): return ['Please Enter a HSN/SAC']
    if not str(L['hsn']).isdigit() or len(str(L['hsn'])) not in (4, 6, 8): return ['Invalid HSN/SAC length. Please enter a code with 4, 6, or 8 digits only']
    if L['val'] is None: return ['Please enter Invoice value for outward supplies issued']
    if L['val'] < 0: return ['Invoice Value for outward supplies received cannot be negative']
    if not _amt_ok(L['val']): return ['Invoice Value of outward supplies can take upto 15 digits numeric value followed by 2 decimal value']
    if L['rate'] is None or str(L['rate']).strip() == '': return ['Please Enter a tax rate']
    if not RATE_RE.match(num(L['rate'])): return ['Tax rate can take only 2 +ve digits numeric value followed by 2 decimal value']
    ig, cg, sg = L['iamt'], L['camt'], L['samt']
    if t == 'B2C-Large' and (cg is not None or sg is not None): return ['B2C-Large takes Integrated tax only (Central and State tax are locked in the utility)']
    if t != 'B2C-Small':
        if ig is not None and cg is not None and sg is not None: return ['Please enter either Integrated tax or (Central and State) tax value for outward supplies']
        if ig is None and (cg is None or sg is None): return ['Please enter either Integrated tax or (Central and State)tax  value for outward supplies']
        if ig is not None and (cg is not None or sg is not None): return ['Please enter either Integrated tax or (Central and State)tax  value for outward supplies']
    for x, nm in ((ig, 'Integrated'), (cg, 'Central'), (sg, 'State')):
        if x is not None and x < 0: return ['%s tax value cannot be negative for outward supplies' % nm]
    if L['cess'] is not None and (L['cess'] < 0 or not _amt_ok(L['cess'])): return ['Cess value can take only 15 +ve digits numeric value followed by 2 decimal value']
    if ig is not None and L['val'] < ig: return ['Sum of tax paid(IGST,CGST,SGST) on outward supplies should be less than or equal to taxable value of outward supplies']
    if cg is not None and sg is not None and L['val'] < r2(cg + sg): return ['Sum of tax paid(IGST,CGST,SGST) on outward supplies should be less than or equal to taxable value of outward supplies']
    return []
def _u(x): return str(x if x is not None else '').strip().upper()
def cross_checks(ins, outs, early_ok=lambda L: True, row_ok=lambda L: True):
    """rules that look across lines of the same document, as the utility's macro runs them (v3.0):
    1. 'same across all line items': each document's first line is the reference; when another line differs, EVERY line of that
       document is marked. Inward lines take part once they pass the checks up to the date (early_ok); outward lines once
       their row has no other error (row_ok). A marked line shows the message only if it has no other error.
    2. duplicates and credit/debit note clashes - checked only when no line anywhere has a 'same across' mark."""
    E = []; marks = {}
    def doc_in(L): return (_u(L['stin']), _u(L['dtype']), _u(L['inum']), fy(L['idt']) if L['idt'] else None)
    def doc_out(L): return (_u(L['dtype']), _u(L['inum']), fy(L['idt']) if L['idt'] else None)
    checks_in = (('idt', 'Inward Invoice date inconsistency identified for the same invoice number. Please ensure a uniform invoice date', None),
                 ('istype', 'Inward Type should be same across all line items of the document', None),
                 ('name', 'Name of Supplier should be same across all line items of the document', None),
                 ('port', 'Port Code should be same across all line items of the document', lambda L: L['istype'] in PORT_NEEDED),
                 ('p2b', 'GSTR2B Period should be same across all line items of the document', lambda L: str(L['p2b'] or '').strip() != ''))
    for side, lines, key, ok, checks in (('in', ins, doc_in, early_ok, checks_in),
                                         ('out', outs, doc_out, row_ok, (('idt', 'Outward Invoice date inconsistency identified for the same invoice number. Please ensure a uniform invoice date', None),
                                                                        ('ostype', 'Outward Type should be same across all line items of the document', None)))):
        groups = {}
        for L in lines: groups.setdefault(key(L), []).append(L)
        for fld, msg, when in checks:
            first = {}
            for L in lines:
                if not ok(L) or (when and not when(L)): continue
                k = key(L); v = _u(L[fld]) if fld != 'idt' else L['idt']
                if k not in first: first[k] = v
                elif first[k] != v:
                    for M in groups[k]: marks.setdefault(id(M), (M, []))[1].append(msg)
    for M, ms in marks.values():
        E.append((M, ms[0]))           # date first, then type, name, port, 2B period (the macro's order)
    if marks: return E
    for side, lines, key in (('in', ins, doc_in), ('out', outs, doc_out)):
        word = 'Inward' if side == 'in' else 'Outward'
        notes = {}; dup = {}
        for L in lines:
            if not _u(L['inum']): continue
            k = key(L)
            if _u(L['dtype']) in ('CREDIT NOTE', 'DEBIT NOTE'):
                nk = (k[0], k[2], k[3]) if side == 'in' else (k[1], k[2])
                if nk in notes and notes[nk][0] != _u(L['dtype']):
                    E.append((L, '%s Invoice with Duplicate Entry in row Number %s' % (word, notes[nk][1]['row']))); continue
                notes.setdefault(nk, (_u(L['dtype']), L))
            rate = num(L['rate']) if L['rate'] is not None and str(L['rate']).strip() != '' else ''
            dk = k + (str(L['hsn']).strip(), rate) + ((_u(L['cat']),) if side == 'in' else ())
            if dk in dup: E.append((L, '%s Invoice with Duplicate Entry in row Number %s' % (word, dup[dk]['row'])))
            else: dup[dk] = L
    return E
def finalize(head, ins, outs):
    """apply what the utility fills by itself, number the rows, run every check. -> list of problems"""
    for L in ins:
        if L['istype'] in SELF_GSTIN: L['stin'] = head['gstin']
        if '/' in (L['name'] or '') or '"' in (L['name'] or ''):   # the utility does not accept / or " in a supplier name
            L['name'] = L['name'].replace('/', '-').replace('"', ''); L['notes'].append('Supplier name: "/" changed to "-" (the utility does not accept / or ")')
        for f in ('stin', 'name', 'inum', 'port', 'p2b'): L[f] = str(L[f] or '').strip().upper()
        if L['istype'] in NO_2B_PERIOD: L['p2b'] = ''                 # the utility locks the 2B period blank for these types
        if L['istype'] not in PORT_NEEDED: L['port'] = ''             # port code is open only for import of goods (and from SEZ)
        if L['istype'] == T_ISD: L['hsn'], L['rate'] = '', None       # HSN and rate are locked blank for ISD
        L['ttax'] = total_tax(L)
        if L['elg'] == 'No': L['amt'] = 0.0
    for L in outs:
        L['inum'] = str(L['inum'] or '').strip().upper()
        if L['ostype'] == 'B2C-Small': L['inum'], L['idt'], L['dtype'] = B2C_SMALL_NO, B2C_SMALL_DT, DOC
    n = max(len(ins), len(outs))
    for k in range(n):          # inward and outward lines share the sheet rows, side by side
        if k < len(ins): ins[k]['row'] = k + 20; ins[k]['sno'] = k + 1
        if k < len(outs): outs[k]['row'] = k + 20; outs[k]['sno'] = k + 1
    P = [dict(row='-', side='Header', doc='', msg=m) for m in check_header(head)]
    if n > MAX_ROWS: P.append(dict(row='-', side='Header', doc='', msg='More than %d rows: split the claim into several utility files (only the last file carries the reversal)' % MAX_ROWS))
    for L in ins:
        for m in check_in(L, head['gstin'], head['t']): P.append(dict(row=L['row'], side='Inward', doc=L['inum'], gstin=L['stin'], msg=m))
    for L in outs:
        for m in check_out(L, head['t']): P.append(dict(row=L['row'], side='Outward', doc=L['inum'], gstin=L.get('ctin', ''), msg=m))
    early_ok = {id(L) for L in ins if not check_in_early(L, head['gstin'], head['t'])}
    bad_rows = {p['row'] for p in P if p['row'] != '-'}
    bad = {id(x) for x in ins + outs if any(p['row'] == x['row'] and p['side'] == ('Inward' if x['side'] == 'in' else 'Outward') for p in P)}
    for L, m in cross_checks(ins, outs, lambda L: id(L) in early_ok, lambda L: L['row'] not in bad_rows):
        if id(L) in bad: continue     # a line shows one message: its own error comes first
        P.append(dict(row=L['row'], side='Inward' if L['side'] == 'in' else 'Outward', doc=L['inum'], gstin=L.get('stin') or L.get('ctin', ''), msg=m))
    return P
