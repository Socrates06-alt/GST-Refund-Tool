"""page test: one upload box per file kind (2B, GSTR-1, purchase register, sales register, 3B)."""
import sys, os, io, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gst1a_app, stmt1a_v3_app as A
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/sim'
c = A.app.test_client(); bad = 0
def check(ok, what):
    global bad
    print(('ok   ' if ok else 'FAIL ') + what); bad += (not ok)
def f(n, as_=None): return (open(os.path.join(D, n), 'rb'), as_ or n)
base = {'r1_%d' % i: '0' for i in range(4)} | {'r2_%d' % i: '0' for i in range(4)}
html = c.get('/').get_data(as_text=True)
for nm in ('f2b', 'fg1', 'fpreg', 'fsreg', 'f3b', 'ftool'): check('name=%s' % nm in html, 'page has box ' + nm)
# 1. every file in its right box
r = c.post('/', data=base | dict(f2b=f('2b.json'), fg1=f('gstr1.json'), fpreg=f('purchase_register.xlsx'), fsreg=f('sales_register.xlsx'),
                                  f3b=(io.BytesIO(b'%PDF-1.4 dummy'), 'GSTR3B_Nov.pdf')), content_type='multipart/form-data').get_data(as_text=True)
check('Purchase lines' in r and 'GSTR-3B (not read yet)' in r, 'right boxes: built, 3B listed as not read')
check('GSTR-3B uploaded but not read' in r, '3B review note shown')
check('No sales register uploaded' not in r and 'No purchase register uploaded' not in r, 'no missing-register note when both given')
# 2. wrong box
r = c.post('/', data=base | dict(f2b=f('gstr1.json'), fg1=f('2b.json')), content_type='multipart/form-data').get_data(as_text=True)
check('was put in the GSTR-2B box, but it looks like the GSTR-1' in r, 'GSTR-1 in 2B box is caught')
check('was put in the GSTR-1 box, but it looks like the GSTR-2B' in r, '2B in GSTR-1 box is caught')
r = c.post('/', data=base | dict(f2b=f('2b.json'), fg1=f('gstr1.json'), fpreg=f('sales_register.xlsx')), content_type='multipart/form-data').get_data(as_text=True)
check('Purchase register box, but it looks like the sales register' in r, 'sales register in purchase box is caught')
# 3. registers missing -> notes
r = c.post('/', data=base | dict(f2b=f('2b.json'), fg1=f('gstr1.json')), content_type='multipart/form-data').get_data(as_text=True)
check('No purchase register uploaded' in r and 'No sales register uploaded' in r, 'missing registers flagged')
# 4. 2B or GSTR-1 missing
r = c.post('/', data=base | dict(fg1=f('gstr1.json')), content_type='multipart/form-data').get_data(as_text=True)
check('No GSTR-2B file uploaded' in r, 'missing 2B flagged')
# 5. edited Excel box
r = c.post('/', data=base | dict(ftool=f('out.xlsx')), content_type='multipart/form-data').get_data(as_text=True)
check('Edited Statement 1A' in r, 'edited Excel box re-checks')
print('%d failed' % bad); sys.exit(bad > 0)
