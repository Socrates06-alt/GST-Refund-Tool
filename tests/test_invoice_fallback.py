"""invoice number written differently in the register: matched only when supplier, date and amounts agree and the fit is unique."""
import sys, os, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import stmt1a_v3 as v
bad = 0
def check(ok, what):
    global bad; print(('ok   ' if ok else 'FAIL ') + what); bad += (not ok)
d = dt.date(2024, 11, 5); G = '32AAAAA0000A1Z5'
B = lambda n, val: dict(stin=G, inum=n, idt=d, val=val, iamt=0, camt=val * .06, samt=val * .06, cess=0, rcm=False, name='SUP', p2b='112024')
R = lambda n, val: dict(inum=n, vno='P', idt=d, party='SUP', gstin=G, item='A', group='G', hsn='640299', rate=12.0, val=val, igst=0, cgst=val * .06, sgst=val * .06, cess=0)
def run(b, r):
    rev = []; L = v.build_inward(b, r, {}, rev); return L, rev
L, rev = run([B('484/24-25', 1000.0)], [R('484', 1000.0)])
check(len(L) == 1 and L[0]['hsn'] == '640299', 'suffix difference matched by supplier+date+amount')
check(any(x['kind'] == 'Invoice no. differs between 2B and register' for x in rev), 'listed for confirmation')
check(not any(x['kind'] == 'In 2B, not found in the purchase register' for x in rev), 'no longer "not in register"')
L, rev = run([B('484/24-25', 1000.0), B('485/24-25', 1000.0)], [R('484', 1000.0)])
check(any(x['kind'] == 'In 2B, not found in the purchase register' for x in rev), 'two 2B bills fit one register bill -> no guess')
L, rev = run([B('484/24-25', 1000.0)], [R('484', 1000.0), R('485', 1000.0)])
check(any(x['kind'] == 'In 2B, not found in the purchase register' for x in rev), 'two register bills fit -> no guess')
L, rev = run([B('484/24-25', 1000.0)], [R('484', 1500.0)])
check(any(x['kind'] == 'In 2B, not found in the purchase register' for x in rev), 'different amount -> no match')
print('%d failed' % bad); sys.exit(bad > 0)
