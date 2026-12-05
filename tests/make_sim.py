"""Builds a simulated client (GSTIN 32AAXFM8853E1ZT, Nov 2024) with one case per rule the tool must handle.
Writes: 2b.json, gstr1.json, purchase_register.xlsx, sales_register.xlsx into the folder given."""
import json, sys, os, openpyxl
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/sim'
os.makedirs(D, exist_ok=True)
ME = '32AAXFM8853E1ZT'
S = {k: v for k, v in dict(A='32AAACA1111A1Z5', B='29AABCB2222B1Z1', C='32AAACC3333C1Z9', D='32AAACD4444D1Z3', E='32AAACE5555E1Z7', F='32AAACF6666F1Z1',
                           G='32AAACG7777G1Z5', H='32AAACH8888H1Z9', I='32AAACI9999I1Z3', J='32AAACJ1212J1Z1', K='32AAACK1313K1Z5', L='32AAACL1414L1Z9',
                           M='32AAACM1515M1Z3', P='32AAACP1616P1Z7', Q='32AAACQ1717Q1Z1', N='32AAACN1818N1Z5', ISD='32AAACZ1919Z1Z9').items()}
def inv(no, dt, tx, ig=0, cg=0, sg=0, rev='N', itc='Y', cess=0):
    return dict(inum=no, dt=dt, val=round(tx + ig + cg + sg, 2), txval=tx, igst=ig, cgst=cg, sgst=sg, cess=cess, rev=rev, itcavl=itc, typ='R', pos='32', rsn='')
b2b = [
    dict(ctin=S['A'], trdnm='ALPHA TRADERS', inv=[inv('A-101', '05-11-2024', 10000, cg=900, sg=900)]),                        # 1 exact match, one HSN
    dict(ctin=S['B'], trdnm='BETA MILLS', inv=[inv('B/55', '06-11-2024', 30000, ig=4200)]),                                     # 2 two HSN lines (12% + 18%)
    dict(ctin=S['C'], trdnm='GAMMA PACK', inv=[inv('C-9', '07-11-2024', 5000, cg=450, sg=450)]),                                # 3 two register lines, same HSN -> merged
    dict(ctin=S['D'], trdnm='DELTA', inv=[inv('37', '08-11-2024', 2000, cg=180, sg=180)]),                                       # 4 register writes 037
    dict(ctin=S['E'], trdnm='EPSILON', inv=[inv('E1', '09-11-2024', 11800, cg=295, sg=295)]),                                   # 5 register 12%, 2B 5%
    dict(ctin=S['F'], trdnm='FOXTROT', inv=[inv('F-2', '10-11-2024', 4000, cg=360, sg=360), inv('F-3', '11-11-2024', 1000, cg=90, sg=90)]),  # 6 F-3 not in register, history
    dict(ctin=S['G'], trdnm='GOLF', inv=[inv('G-1', '12-11-2024', 7000, cg=630, sg=630)]),                                       # 7 not in register, no history
    dict(ctin=S['H'], trdnm='HOTEL MACHINES', inv=[inv('H-1', '13-11-2024', 100000, cg=9000, sg=9000)]),                         # 8 fixed asset
    dict(ctin=S['I'], trdnm='INDIA TRANSPORT', inv=[inv('I-1', '14-11-2024', 20000, cg=500, sg=500, rev='Y')]),                   # 9 reverse charge
    dict(ctin=S['J'], trdnm='JULIET', inv=[inv('J-1', '15-11-2024', 3000, cg=270, sg=270)]),                                     # 10 9-digit HSN in register
    dict(ctin=S['K'], trdnm='KILO SUPPLIES', inv=[inv('K-1', '16-11-2024', 2000, cg=50, sg=50)]),                                # 11 canteen food -> 17(5) hint
    dict(ctin=S['L'], trdnm='LIMA/SONS "LTD"', inv=[inv('L-1', '17-11-2024', 1000, cg=90, sg=90)]),                              # 12 / and " in name
    dict(ctin=S['M'], trdnm='MIKE', inv=[inv('M-1', '18-11-2024', 1000, cg=90, sg=90, itc='N')]),                                 # 13 ITC not available -> held
    dict(ctin=S['P'], trdnm='PAPA', inv=[inv('P-12345678901234567', '19-11-2024', 1000, cg=90, sg=90)]),                          # 16 invoice no too long
    dict(ctin=S['Q'], trdnm='QUEBEC', inv=[inv('Q-1', '02-12-2024', 1000, cg=90, sg=90)]),                                        # 17 date after To period
    dict(ctin=S['N'], trdnm='NOVEMBER SERVICES', inv=[inv('N-1', '20-11-2024', 5000, cg=450, sg=450)]),                           # 18 input services
]
twob = dict(data=dict(gstin=ME, rtnprd='112024', version='1.0', docdata=dict(
    b2b=b2b,
    cdnr=[dict(ctin=S['A'], trdnm='ALPHA TRADERS', nt=[dict(ntnum='CN-1', dt='20-11-2024', typ='C', val=1180, txval=1000, cgst=90, sgst=90, igst=0, cess=0, rev='N', itcavl='Y')])],
    isd=[dict(ctin=S['ISD'], trdnm='HEAD OFFICE', doclist=[dict(doctyp='I', docnum='ISD-1', docdt='15-11-2024', igst=0, cgst=500, sgst=500, cess=0, itcelg='Y')])],
    impg=[dict(refdt='10-11-2024', portcode='INCOK1', boenum='1234567', boedt='10-11-2024', txval=50000, igst=9000, cess=0)]
)))
json.dump(twob, open(os.path.join(D, '2b.json'), 'w'))

# ---- purchase register (Tally HSN-wise layout) ----
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'GSTPurchaseRegister'
ws.append(['Purchase Register', '1-Nov-24 to 30-Nov-24'])
ws.append(['Voucher No', 'Voucher Date', 'Inv/Ref No', 'Inv/Ref Date', 'Party Name', 'GSTIN', 'State', 'State Code', 'Stock Item Name', 'Stock Group', 'HSN Code', 'Qty', 'Unit',
           'Amount', 'SGST %', 'SGST Amt', 'CGST %', 'CGST Amt', 'IGST %', 'IGST Amt', 'Total'])
def reg(no, d, party, g, item, grp, hsn, amt, rate, inter=False):
    tax = round(amt * rate / 100, 2)
    row = [len(ws['A']), d, no, d, party, g, '', '', item, grp, hsn, 1, 'NOS', amt]
    row += ['', '', '', '', rate, tax] if inter else [rate / 2, round(tax / 2, 2), rate / 2, round(tax / 2, 2), '', '']
    ws.append(row + [amt + tax])
reg('A-101', '5-Nov-24', 'ALPHA TRADERS', S['A'], 'Cloth', 'RAW METERILAS', '59031090', 10000, 18)
reg('B/55', '6-Nov-24', 'BETA MILLS', S['B'], 'Upper', 'RAW METERILAS', '640610', 20000, 12, True)
reg('B/55', '6-Nov-24', 'BETA MILLS', S['B'], 'Glue', 'RAW METERILAS', '35069190', 10000, 18, True)
reg('C-9', '7-Nov-24', 'GAMMA PACK', S['C'], 'Box small', 'PACKING METERIALS', '48191010', 2000, 18)
reg('C-9', '7-Nov-24', 'GAMMA PACK', S['C'], 'Box big', 'PACKING METERIALS', '48191010', 3000, 18)
reg('037', '8-Nov-24', 'DELTA', S['D'], 'Thread', 'RAW METERILAS', '54011000', 2000, 18)
reg('E1', '9-Nov-24', 'EPSILON', S['E'], 'Sheet', 'RAW METERILAS', '59031090', 11800, 12)
reg('F-2', '10-Nov-24', 'FOXTROT', S['F'], 'Buckle', 'RAW METERILAS', '83089019', 4000, 18)
reg('H-1', '13-Nov-24', 'HOTEL MACHINES', S['H'], 'Stitching machine', 'Fixed Asset', '84522900', 100000, 18)
reg('I-1', '14-Nov-24', 'INDIA TRANSPORT', S['I'], 'Freight', 'RAW METERILAS', '9965', 20000, 5)
reg('J-1', '15-Nov-24', 'JULIET', S['J'], 'Film', 'RAW METERILAS', '392019010', 3000, 18)
reg('K-1', '16-Nov-24', 'KILO SUPPLIES', S['K'], 'Food items for canteen', 'Staff welfare', '2106', 2000, 5)
reg('L-1', '17-Nov-24', 'LIMA SONS', S['L'], 'Pins', 'RAW METERILAS', '73199000', 1000, 18)
reg('P-12345678901234567', '19-Nov-24', 'PAPA', S['P'], 'Tape', 'RAW METERILAS', '39191000', 1000, 18)
reg('Q-1', '2-Dec-24', 'QUEBEC', S['Q'], 'Tape', 'RAW METERILAS', '39191000', 1000, 18)
reg('N-1', '20-Nov-24', 'NOVEMBER SERVICES', S['N'], 'Repair service', 'Services', '998719', 5000, 18)
reg('Z-9', '21-Nov-24', 'ZULU NOT FILED', '32AAACZ2020Z1Z3', 'Cloth', 'RAW METERILAS', '59031090', 1000, 18)       # 14 only in register
reg('U-1', '22-Nov-24', 'LOCAL TAILOR', '', 'Job work', 'RAW METERILAS', '998821', 1000, 5)                        # 15 no GSTIN
ws.append(['', '', '', '', 'Grand Total'])
wb.save(os.path.join(D, 'purchase_register.xlsx'))
# ---- GSTR-1 ----
def it(rt, tx, inter=False):
    t = round(tx * rt / 100, 2)
    return dict(num=1, itm_det=dict(rt=rt, txval=tx, iamt=t if inter else 0, camt=0 if inter else round(t / 2, 2), samt=0 if inter else round(t / 2, 2), csamt=0))
g1 = dict(gstin=ME, fp='112024',
          b2b=[dict(ctin='32AAACB3030B1Z1', inv=[dict(inum='S-1', idt='05-11-2024', val=1050, pos='32', rchrg='N', inv_typ='R', itms=[it(5, 1000)]),              # a register HSN
                                                 dict(inum='S-2', idt='06-11-2024', val=0, pos='32', rchrg='N', inv_typ='R', itms=[it(12, 2000), it(18, 1000)]),  # b multi-rate
                                                 dict(inum='S-3', idt='07-11-2024', val=0, pos='32', rchrg='N', inv_typ='R', itms=[it(18, 3000)]),               # c two HSN same rate
                                                 dict(inum='S-4', idt='08-11-2024', val=0, pos='32', rchrg='N', inv_typ='R', itms=[it(5, 500)]),                 # d summary unique 5%
                                                 dict(inum='S-5', idt='09-11-2024', val=0, pos='32', rchrg='N', inv_typ='R', itms=[it(28, 800)])]),              # e several 28% codes
               dict(ctin='29AAACB4040B1Z5', inv=[dict(inum='S-6', idt='10-11-2024', val=0, pos='29', rchrg='N', inv_typ='R', itms=[it(12, 4000, True)]),          # inter-state
                                                 dict(inum='S-1', idt='05-11-2024', val=0, pos='29', rchrg='N', inv_typ='R', itms=[it(5, 1000, True)])])],       # j duplicate no.
          b2cl=[dict(pos='27', inv=[dict(inum='L-1', idt='11-11-2024', val=0, itms=[it(12, 300000, True)])])],                                                   # f B2C-Large
          b2cs=[dict(sply_ty='INTRA', rt=5, typ='OE', pos='32', txval=10000, camt=250, samt=250, csamt=0),
                dict(sply_ty='INTRA', rt=12, typ='OE', pos='32', txval=5000, camt=300, samt=300, csamt=0),
                dict(sply_ty='INTER', rt=12, typ='OE', pos='29', txval=1000, iamt=120, csamt=0)],                                                               # g
          exp=[dict(exp_typ='WOPAY', inv=[dict(inum='X-1', idt='12-11-2024', val=100, itms=[])])],                                                                # h
          cdnr=[dict(ctin='32AAACB3030B1Z1', nt=[dict(ntty='C', nt_num='CN-9', nt_dt='15-11-2024', val=525, itms=[it(5, 500)])])],                               # i
          hsn=dict(data=[dict(hsn_sc='64029990', rt=5, txval=1, camt=0, samt=0), dict(hsn_sc='64041000', rt=28, txval=1), dict(hsn_sc='64052000', rt=28, txval=1),
                         dict(hsn_sc='64039990', rt=12, txval=1), dict(hsn_sc='64059000', rt=12, txval=1)]))
json.dump(g1, open(os.path.join(D, 'gstr1.json'), 'w'))
# ---- sales register ----
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'GSTSalesRegister'
ws.append(['Sales Register', '1-Nov-24 to 30-Nov-24'])
ws.append(['Voucher No', 'Voucher Date', 'Party Name', 'GSTIN', 'Stock Item Name', 'HSN Code', 'Amount', 'SGST %', 'SGST Amt', 'CGST %', 'CGST Amt', 'IGST %', 'IGST Amt'])
for v, item, hsn, amt, rt in [('S-1', 'Sandal', '64029910', 1000, 5), ('S-2', 'Shoe', '64039990', 2000, 12), ('S-2', 'Bag', '42022290', 1000, 18),
                              ('S-3', 'Belt', '42033000', 1000, 18), ('S-3', 'Wallet', '42023120', 2000, 18)]:
    t = round(amt * rt / 100, 2); ws.append([v, '5-Nov-24', 'BUYER', '32AAACB3030B1Z1', item, hsn, amt, rt / 2, t / 2, rt / 2, t / 2, '', ''])
wb.save(os.path.join(D, 'sales_register.xlsx'))
print('written to', D)
