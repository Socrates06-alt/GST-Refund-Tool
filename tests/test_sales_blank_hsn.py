"""sales register line with blank HSN must not be spread onto another HSN code; stray characters in HSN are cleaned."""
import sys, os, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gstrefund as v
bad = 0
def check(ok, what):
    global bad; print(('ok   ' if ok else 'FAIL ') + what); bad += (not ok)
d = dt.date(2024, 11, 5)
g1 = dict(fp='112024', hsn=dict(all=[dict(rt=12, hsn_sc='640299'), dict(rt=12, hsn_sc='640419')], b2b=[], b2c=[]), b2cs=[],
          inv=[dict(sec='b2b', ostype='B2B', dtype=v.DOC, inum='S1', idt=d, ctin='32AAAAA0000A1Z5',
                    items=[dict(rate=12, val=300.0, iamt=36.0, camt=0, samt=0, cess=0)])])
R = lambda h, val, item: dict(inum='', vno='S1', idt=d, party='X', gstin='', item=item, group='GENTS', hsn=h, rate=12.0, val=val, igst=val * .12, cgst=0, sgst=0, cess=0)
rev = []
L = v.build_outward([g1], [R('640299', 200.0, 'A'), R('', 100.0, 'B')], {}, rev)
check(len(L) == 2, 'two rows: one with HSN, one blank')
h = {x['hsn']: x for x in L}
check(h.get('640299', {}).get('val') == 200.0 and h.get('', {}).get('val') == 100.0, 'blank line keeps its own value (not spread onto 640299)')
check('same stock group uses 640299' in ' '.join(h[''].get('notes', [])), 'blank line suggests the stock group HSN')
check(any(r['kind'] == 'Sales register line without HSN' for r in rev), 'listed for review')
# stray character cleanup
import openpyxl, tempfile
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'GSTSalesRegister'
ws.append(['Sales Register']); ws.append(['Voucher No', 'Voucher Date', 'Party Name', 'GSTIN', 'Stock Item Name', 'Stock Group', 'HSN Code', 'Amount', 'IGST %', 'IGST Amt'])
ws.append(['S1', '5-Nov-24', 'X', '', 'A', 'G', '640299\\', 100, 12, 12])
p = os.path.join(tempfile.mkdtemp(), 'sales.xlsx'); wb.save(p)
check(v.read_register(p)[0]['hsn'] == '640299', 'HSN "640299\\\\" cleaned to 640299')
print('%d failed' % bad); sys.exit(bad > 0)
