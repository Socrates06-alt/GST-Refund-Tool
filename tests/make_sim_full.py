"""Simulated client for the full check (GSTIN 32AAXFM8853E1ZT, November 2026), one case per feature.
2B is written as the portal's Excel, using the portal's own sheet headings (tests/gstr2b_headers.json).
Writes into the folder given: 2b_full.xlsx, gstr1_full.json, purchase_full.xlsx, sales_full.xlsx"""
import json, os, sys
import openpyxl

D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/simfull'
os.makedirs(D, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
ME = '32AAXFM8853E1ZT'
G = dict(REG='32AAACR1001R1Z5', SPLIT='29AAACS1002S1Z1', SEZ='32AAACZ1003Z1Z9', TAXT='29AAACT1004T1Z3', DUPX='32AAACD1005D1Z7', DUPOK='32AAACE1006E1Z1',
         NOHSN='32AAACH1007H1Z5', NOITC='32AAACN1008N1Z9', RCM='32AAACM1009M1Z3', AMND='32AAACA1010A1Z7', NOTE='32AAACC1011C1Z1', DEBIT='32AAACB1012B1Z5',
         ECO='32AAACO1013O1Z9', ISD='32AAACI1014I1Z3', SEZG='32AAACG1015G1Z7', REJ='32AAACJ1016J1Z1', REV='32AAACV1017V1Z5', ONLY='32AAACY1018Y1Z9',
         GRP='32AAACK1019K1Z3')
H = json.load(open(os.path.join(HERE, 'gstr2b_headers.json')))

# ---------------- GSTR-2B (Excel, portal layout) ----------------
wb = openpyxl.Workbook(); rm = wb.active; rm.title = 'Read me'
for r in (['Goods and Services Tax  - GSTR-2B'], [], [], ['Financial Year', '2026-27'], ['Tax Period', 'November'], ['GSTIN', ME], ['Legal Name', 'SIM FOOTWEAR']):
    rm.append(r)
for s in ('ITC Available', 'ITC not available', 'ITC Reversal', 'ITC Rejected'): wb.create_sheet(s).append(['Goods and Services Tax  - GSTR-2B'])
rows = {k: [] for k in H}
def b2b(g, name, no, d, tx, ig=0, cg=0, sg=0, rcm='No', itc='Yes', typ='Regular', sheet='B2B'):
    rows[sheet].append([g, name, no, typ, d, round(tx + ig + cg + sg, 2), 'Kerala', rcm, tx, ig, cg, sg, 0, "Nov'26", '10/12/2026', itc, '', '100%', 'E-Invoice', '', ''])
b2b(G['REG'], 'REGULAR TRADERS', 'R-1', '05/11/2026', 10000, cg=900, sg=900)                       # matched, one HSN
b2b(G['SPLIT'], 'SPLIT MILLS', 'S/7', '06/11/2026', 14868, ig=1835.4)                              # matched, 5% + 18% -> two rows
b2b(G['SEZ'], 'SEZ SOFT SERVICES', 'Z-1', '07/11/2026', 20000, ig=3600, typ='SEZ supplies with payment')   # SEZ invoice -> card
b2b(G['TAXT'], 'TYPE MISMATCH CO', 'T-1', '08/11/2026', 10000, ig=1800)                            # 2B IGST, register CGST+SGST
b2b(G['DUPX'], 'DOUBLE ENTRY CO', 'D-1', '09/11/2026', 12420, cg=310.5, sg=310.5)                  # register line entered twice by mistake
b2b(G['DUPOK'], 'TWO LOTS CO', 'E-1', '10/11/2026', 2000, cg=180, sg=180)                          # two identical lines, both real
b2b(G['NOHSN'], 'NO HSN SUPPLIER', 'H-1', '11/11/2026', 5000, cg=450, sg=450)                      # register has no HSN -> HSN by supplier
b2b(G['NOITC'], 'NO CREDIT CO', 'N-1', '12/11/2026', 1000, cg=90, sg=90, itc='No')                 # ITC not available -> left out
b2b(G['RCM'], 'RCM GOODS TRANSPORT', 'M-1', '13/11/2026', 20000, cg=500, sg=500, rcm='Yes')        # reverse charge (registered)
b2b(G['AMND'], 'AMEND TRADERS', 'A-1', '14/11/2026', 8000, cg=720, sg=720)                         # original of the amendment below
b2b(G['GRP'], 'CONSUMABLE STORES', 'K-1', '15/11/2026', 3000, cg=270, sg=270)                      # stock group set on the page
# amendment (B2BA): original A-1 -> revised A-1R, taxable 9000
rows['B2BA'].append(['A-1', '14/11/2026', G['AMND'], 'AMEND TRADERS', 'A-1R', 'Regular', '16/11/2026', 10620, 'Kerala', 'No', 9000, 0, 810, 810, 0,
                     'NA', 'NA', 'NA', 'NA', 'NA', 'No remarks available', "Nov'26", '10/12/2026', 'Yes', '', '100%'])
# credit note (B2B-CDNR) and debit note (B2B-DNR)
rows['B2B-CDNR'].append([G['NOTE'], 'NOTE SUPPLIER', 'CN-5', 'Credit Note', 'Regular', '20/11/2026', 1180, 'Kerala', 'No', 1000, 0, 90, 90, 0, 'NA', 'NA', 'NA', 'NA', 'NA', 'No remarks available', "Nov'26", '10/12/2026', 'Yes', '', '100%'])
rows['B2B-DNR'].append([G['DEBIT'], 'DEBIT SUPPLIER', 'DN-2', 'Debit Note', 'Regular', '21/11/2026', 590, 'Kerala', 'No', 500, 0, 45, 45, 0, "Nov'26", '10/12/2026', 'Yes', '', '100%', '', '', ''])
# e-commerce (ECO)
rows['ECO'].append([G['ECO'], 'ECO PLATFORM', 'EC-9', 'Invoice', '22/11/2026', 1050, 'Kerala', 1000, 0, 25, 25, 0, "Nov'26", '10/12/2026', 'Yes', '', '', '', ''])
# ISD credit
rows['ISD'].append([G['ISD'], 'HEAD OFFICE', 'ISD Invoice', 'ISD-1', '23/11/2026', '', '', 0, 500, 500, 0, "Nov'26", '10/12/2026', 'Yes'])
# import of goods (bill of entry) and goods from an SEZ
rows['IMPG'].append(['24/11/2026', 'INCOK1', '1234567', '24/11/2026', 50000, 9000, 0])
rows['IMPGSEZ'].append([G['SEZG'], 'SEZ GOODS UNIT', '25/11/2026', 'INCOK4', '7654321', '25/11/2026', 30000, 3600, 0])
# rejected and reversed -> only listed
rows['B2B(Rejected)'].append([G['REJ'], 'REJECTED CO', 'J-1', 'Regular', '26/11/2026', 1180, 'Kerala', 1000, 0, 90, 90, 0, 'Rejected in IMS', "Nov'26", '10/12/2026', '100%', '', '', ''])
rows['B2B (ITC Reversal)'].append([G['REV'], 'REVERSAL CO', 'V-1', 'Regular', '27/11/2026', 1180, 'Kerala', 'No', 1000, 0, 90, 90, 0, "Nov'26", '10/12/2026', 'No', 'Reversal', '100%', '', '', ''])
for name in H:
    ws = wb.create_sheet(name)
    for r in H[name]: ws.append([c if c != '' else None for c in r])
    for r in rows[name]: ws.append(r)
wb.save(os.path.join(D, '2b_full.xlsx'))

# ---------------- purchase register (Tally HSN-wise) ----------------
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'GSTPurchaseRegister'
ws.append(['Purchase Register', '1-Nov-26 to 30-Nov-26'])
ws.append(['Voucher No', 'Voucher Date', 'Inv/Ref No', 'Inv/Ref Date', 'Party Name', 'GSTIN', 'State', 'State Code', 'Stock Item Name', 'Stock Group', 'HSN Code', 'Qty', 'Unit',
           'Amount', 'SGST %', 'SGST Amt', 'CGST %', 'CGST Amt', 'IGST %', 'IGST Amt', 'Total'])
vno = [100]
def reg(no, d, party, g, item, grp, hsn, amt, rate, inter=False, scode='32', tax=True, vn=None):
    t = round(amt * rate / 100, 2) if tax else 0
    if vn is None: vno[0] += 1; vn = vno[0]
    row = [vn, d, no, d, party, g, 'Kerala' if scode == '32' else 'Other', scode, item, grp, hsn, 1, 'NOS', amt]
    row += ['', '', '', '', rate, t] if inter else [rate / 2, round(t / 2, 2), rate / 2, round(t / 2, 2), '', '']
    ws.append(row + [amt + t])
reg('R-1', '5-Nov-26', 'REGULAR TRADERS', G['REG'], 'Cloth', 'RAW MATERIALS', '59031090', 10000, 18)
reg('S/7', '6-Nov-26', 'SPLIT MILLS', G['SPLIT'], 'Rubber', 'RAW MATERIALS', '40011010', 6468, 5, inter=True, scode='29', vn=102)
reg('S/7', '6-Nov-26', 'SPLIT MILLS', G['SPLIT'], 'Adhesive', 'RAW MATERIALS', '35069190', 8400, 18, inter=True, scode='29', vn=102)
reg('Z-1', '7-Nov-26', 'SEZ SOFT SERVICES', G['SEZ'], 'Software support', 'Services', '998314', 20000, 18, inter=True)
reg('T-1', '8-Nov-26', 'TYPE MISMATCH CO', G['TAXT'], 'Sole', 'RAW MATERIALS', '64062000', 10000, 18)            # booked as local
reg('D-1', '9-Nov-26', 'DOUBLE ENTRY CO', G['DUPX'], 'Hook and loop', 'RAW MATERIALS', '58063200', 12420, 5, vn=105)
reg('D-1', '9-Nov-26', 'DOUBLE ENTRY CO', G['DUPX'], 'Hook and loop', 'RAW MATERIALS', '58063200', 12420, 5, vn=105)   # same line twice
reg('E-1', '10-Nov-26', 'TWO LOTS CO', G['DUPOK'], 'Eyelet', 'RAW MATERIALS', '83089019', 1000, 18, vn=106)
reg('E-1', '10-Nov-26', 'TWO LOTS CO', G['DUPOK'], 'Eyelet', 'RAW MATERIALS', '83089019', 1000, 18, vn=106)       # real second lot
reg('H-1', '11-Nov-26', 'NO HSN SUPPLIER', G['NOHSN'], 'Lining', 'RAW MATERIALS', '', 5000, 18)
reg('M-1', '13-Nov-26', 'RCM GOODS TRANSPORT', G['RCM'], 'Freight', 'Freight inward', '996511', 20000, 5)
reg('A-1R', '16-Nov-26', 'AMEND TRADERS', G['AMND'], 'Insole', 'RAW MATERIALS', '64069090', 9000, 18)
reg('K-1', '15-Nov-26', 'CONSUMABLE STORES', G['GRP'], 'Cleaning liquid', 'Consumables', '34022090', 3000, 18)
reg('NT-1', '1-Nov-26', 'NOTE SUPPLIER', G['NOTE'], 'Thread', 'RAW MATERIALS', '54011000', 4000, 18)             # history for the credit note's HSN
reg('Y-1', '28-Nov-26', 'ONLY IN TALLY CO', G['ONLY'], 'Cloth', 'RAW MATERIALS', '59031090', 1000, 18)            # not in 2B
reg('LT-1', '18-Nov-26', 'LOCAL TRANSPORTER', '', 'Freight', 'Freight inward', '996511', 4000, 5, tax=False)      # RCM from unregistered: no tax on bill
reg('FC-1', '19-Nov-26', 'FOREIGN CLOUD INC', '', 'Cloud hosting', 'Services', '998315', 50000, 18, inter=True, scode='', tax=False)   # import of services
ws.append(['', '', '', '', 'Grand Total'])
wb.save(os.path.join(D, 'purchase_full.xlsx'))

# ---------------- GSTR-1 and sales register ----------------
def it(rt, tx):
    t = round(tx * rt / 100, 2); return dict(num=1, itm_det=dict(rt=rt, txval=tx, iamt=0, camt=round(t / 2, 2), samt=round(t / 2, 2), csamt=0))
g1 = dict(gstin=ME, fp='112026', b2b=[dict(ctin='32AAACB3030B1Z1', inv=[dict(inum='SL-1', idt='05-11-2026', val=0, pos='32', rchrg='N', inv_typ='R', itms=[it(5, 2000)]),
                                                                           dict(inum='SL-2', idt='06-11-2026', val=0, pos='32', rchrg='N', inv_typ='R', itms=[it(12, 3000)])])],
          hsn=dict(data=[dict(hsn_sc='64029990', rt=5, txval=2000), dict(hsn_sc='64039990', rt=12, txval=3000)]))
json.dump(g1, open(os.path.join(D, 'gstr1_full.json'), 'w'))
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'GSTSalesRegister'
ws.append(['Sales Register', '1-Nov-26 to 30-Nov-26'])
ws.append(['Voucher No', 'Voucher Date', 'Party Name', 'GSTIN', 'State', 'State Code', 'Stock Item Name', 'Stock Group', 'HSN Code', 'Qty', 'Unit', 'Amount',
           'SGST %', 'SGST Amt', 'CGST %', 'CGST Amt', 'IGST %', 'IGST Amt', 'Total'])
for v, item, hsn, amt, rt in [('SL-1', 'Sandal', '64029990', 1000, 5), ('SL-1', 'Sandal', '64029990', 1000, 5), ('SL-2', 'Shoe', '64039990', 3000, 12)]:
    t = round(amt * rt / 100, 2)
    ws.append([v, '5-Nov-26', 'BUYER', '32AAACB3030B1Z1', 'Kerala', '32', item, 'MENS', hsn, 1, 'PRS', amt, rt / 2, t / 2, rt / 2, t / 2, '', '', amt + t])
wb.save(os.path.join(D, 'sales_full.xlsx'))
print('written to', D)
