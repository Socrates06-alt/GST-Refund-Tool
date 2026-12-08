"""Command line:  python3 -m gstrefund 2b.xlsx gstr1.json purchase.xlsx sales.xlsx -o out --rvsl 0,0,0,0 --rvsl-oth 0,0,0,0
               python3 -m gstrefund out.xlsx -o out        (after fixing the Excel)"""
import json, os
from .pipeline import run
from .export import to_excel

def main():
    import argparse
    ap = argparse.ArgumentParser(description='Statement 1A (utility v3.0): GSTR-2B + GSTR-1 + Tally registers -> JSON + Excel')
    ap.add_argument('files', nargs='+'); ap.add_argument('-o', '--out', default='stmt1a')
    ap.add_argument('--rvsl', default='0,0,0,0', help='GSTR-3B 4(B)(1): IGST,CGST,SGST,Cess'); ap.add_argument('--rvsl-oth', default='0,0,0,0', help='GSTR-3B 4(B)(2)')
    ap.add_argument('--include-notes', action='store_true'); ap.add_argument('--include-b2cs', action='store_true'); ap.add_argument('--settings')
    a = ap.parse_args()
    st = json.load(open(a.settings)) if a.settings and os.path.exists(a.settings) else {}
    res = run(a.files, a.rvsl.split(','), a.rvsl_oth.split(','), dict(notes=a.include_notes, b2cs=a.include_b2cs), st)
    for i in res['info']: print('  %-30s %s' % (i[0], i[1]))
    print('Inward lines %d | Outward lines %d | Problems %d | For review %d | Not entered (CA) %d | Waiting for supplier %d' % (len(res['ins']), len(res['outs']), len(res['problems']), len(res['review']), len(res['held']), len(res.get('waiting') or [])))
    for p in res['problems'][:15]: print('   row %s %s %s: %s' % (p['row'], p['side'], p['doc'], p['msg']))
    if res.get('head'): to_excel(res, a.out + '.xlsx'); print('Excel:', a.out + '.xlsx')
    if res['json']: open(a.out + '.json', 'w').write(res['json']); print('JSON:', a.out + '.json')
    else: print('JSON not written - fix the problems (edit the Excel and run it again: python3 -m gstrefund %s.xlsx)' % a.out)
    if a.settings and res.get('learned'): json.dump(res['learned'], open(a.settings, 'w'), indent=1)


if __name__ == '__main__':
    main()
