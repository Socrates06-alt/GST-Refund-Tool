"""Web page for Statement 1A (utility v3.0).   Run: python3 app.py  then open http://localhost:5050
On a server: gunicorn app:app --workers 1 --timeout 120   (set APP_PASSWORD to ask for a login)"""
import os, io, json, tempfile, uuid, collections
from flask import Flask, request, send_file, render_template_string, abort
from gstrefund import detect, run, to_excel

app = Flask(__name__)
PASSWORD=os.environ.get('APP_PASSWORD')   # set this on the server; when empty (running on your own computer) no login is asked
@app.before_request
def need_login():
    if PASSWORD:
        au=request.authorization
        if not au or au.password!=PASSWORD:
            from flask import Response
            return Response('Login required',401,{'WWW-Authenticate':'Basic realm="GST tool"'})
STORE = {}
DATA = os.environ.get('CLIENT_DATA', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'client_data'))   # remembered HSN per supplier, per GSTIN
def settings_path(g): return os.path.join(DATA, '%s.json' % g)
def load_settings(g):
    try: return json.load(open(settings_path(g)))
    except Exception: return {}
def save_settings(g, s):
    os.makedirs(DATA, exist_ok=True); json.dump(s, open(settings_path(g), 'w'), indent=1)

PAGE = '''<!doctype html><meta charset=utf-8><title>Statement 1A (new format)</title>
<style>body{font:15px system-ui;max-width:1280px;margin:24px auto;padding:0 16px;color:#222}h1{font-size:23px}h2{margin-top:28px}
.box{border:2px dashed #888;border-radius:10px;padding:18px 22px;background:#fafafa}.grid{display:grid;grid-template-columns:repeat(4,110px);gap:6px;align-items:center}
input[type=number]{width:105px}button,a.b{background:#1a56db;color:#fff;border:0;border-radius:6px;padding:9px 16px;font-size:15px;text-decoration:none;display:inline-block;margin:4px 4px 4px 0}
table{border-collapse:collapse;width:100%;margin:8px 0}td,th{border:1px solid #ccc;padding:4px 7px;text-align:left;font-size:13px;vertical-align:top}th{background:#eef2f8}
.ok{background:#e7f6ec;border:1px solid #2e9e5b;padding:10px;border-radius:6px}.bad{background:#fdeaea;border:1px solid #c0392b;padding:10px;border-radius:6px}
.note{background:#fff7e0;border:1px solid #d9a400;padding:10px;border-radius:6px;margin:8px 0}details{margin:6px 0}summary{cursor:pointer;padding:6px;background:#f1f5fb;border-radius:4px}
.n{text-align:right;white-space:nowrap}.cards{display:flex;gap:10px;flex-wrap:wrap}.card{border:1px solid #ccd;border-radius:8px;padding:8px 14px;min-width:120px}.card b{font-size:20px;display:block}
.up{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.slot{border:1px solid #bbc;border-radius:8px;padding:10px;background:#fff}.slot b{display:block}.slot small{display:block;color:#666;margin:2px 0 8px;min-height:32px}.slot input{width:100%}</style>
<h1>Statement 1A - new format (utility v3.0)</h1>
<form method=post enctype=multipart/form-data><div class=box>
<p><b>Files</b> - put each file in its own box (you can add more than one month in a box)</p>
<div class=up>
<div class=slot><b>GSTR-2B</b><small>Excel or JSON &middot; required</small><input type=file name=f2b multiple accept=".xlsx,.json"></div>
<div class=slot><b>GSTR-1</b><small>JSON &middot; required</small><input type=file name=fg1 multiple accept=".json,.xlsx"></div>
<div class=slot><b>Purchase register</b><small>Tally HSN-wise, Excel &middot; gives inward HSN, rate, category</small><input type=file name=fpreg multiple accept=".xlsx"></div>
<div class=slot><b>Sales register</b><small>Tally HSN-wise, Excel &middot; gives outward HSN</small><input type=file name=fsreg multiple accept=".xlsx"></div>
</div>
<p><small>Fixed the Excel this tool gave you? Upload it here instead (leave the boxes above empty) to check it again and get the JSON:</small>
<input type=file name=ftool accept=".xlsx"></p>
<p><b>Reversals reported in GSTR-3B</b> - type them from your GSTR-3B, Table 4(B)(1) and 4(B)(2) (enter 0 if none)</p>
<div class=grid style="grid-template-columns:260px repeat(4,110px)"><span></span><span>IGST</span><span>CGST</span><span>SGST</span><span>Cess</span></div>
<div class=grid style="grid-template-columns:260px repeat(4,110px)"><span>4(B)(1): Rules 38, 42, 43 and 17(5)</span>{% for i in range(4) %}<input type=number step=0.01 name=r1_{{i}} value=0>{% endfor %}</div>
<div class=grid style="grid-template-columns:260px repeat(4,110px)"><span>4(B)(2): Others</span>{% for i in range(4) %}<input type=number step=0.01 name=r2_{{i}} value=0>{% endfor %}</div>
<p><label><input type=checkbox name=notes> Enter credit/debit notes</label> &nbsp; <label><input type=checkbox name=b2cs> Enter B2C-Small sales (one consolidated document)</label></p>
<p><button>Build and check</button> </p></div></form>
{% if r %}
<h2>Files</h2><table><tr><th>Read as</th><th>File</th><th>GSTIN</th><th>Month</th></tr>{% for i in r.info %}<tr><td>{{i[0]}}</td><td>{{i[1]}}</td><td>{{i[2]}}</td><td>{{i[3]}}</td></tr>{% endfor %}</table>
{% if r.head %}<div class=cards>
<div class=card>GSTIN<b style="font-size:15px">{{r.head.gstin}}</b></div><div class=card>Period<b style="font-size:15px">{{r.head.f}} - {{r.head.t}}</b></div>
<div class=card>Purchase lines<b>{{r.ins|length}}</b></div><div class=card>Sales lines<b>{{r.outs|length}}</b></div>
<div class=card>Problems<b style="color:{{'#c0392b' if r.problems else '#2e9e5b'}}">{{r.problems|length}}</b></div><div class=card>To review<b>{{r.review|length}}</b></div>
<div class=card>Not entered (CA)<b>{{r.held|length}}</b></div><div class=card>Eligible ITC<b style="font-size:15px">{{ '{:,.2f}'.format(r.elig) }}</b></div></div>
<p>{% if r.json %}<a class=b href="/v3/dl/{{k}}/json">Download JSON</a>{% endif %}<a class=b href="/v3/dl/{{k}}/xlsx">Download Excel</a></p>
{% endif %}
{% if r.problems %}<div class=bad><b>{{r.problems|length}} line(s) break a utility rule - the JSON is made only when there are none.</b>
Download the Excel, fix the red rows on the sheet "Statement 1A" (the problem is written on each row), then upload that Excel here again.</div>
<table><tr><th>Problem</th><th>Lines</th><th>Examples</th></tr>{% for m,L in r.pgroups %}<tr><td>{{m}}</td><td class=n>{{L|length}}</td><td>{% for p in L[:6] %}{{p.side}} {{p.doc}} (row {{p.row}}){{', ' if not loop.last}}{% endfor %}{% if L|length>6 %} ...{% endif %}</td></tr>{% endfor %}</table>
{% elif r.json %}<div class=ok><b>Every line passes the utility rules.</b> The JSON is ready.</div>{% endif %}
{% if r.review %}<h2>For review ({{r.review|length}})</h2><p>Nothing here stops the JSON; it is what a person should look at before filing.</p>
{% for kind,L in r.rgroups %}<details><summary><b>{{kind}}</b> - {{L|length}}</summary><table><tr><th>Side</th><th>GSTIN</th><th>Document</th><th>Date</th><th>Detail</th></tr>
{% for x in L[:200] %}<tr><td>{{x.side}}</td><td>{{x.gstin}}</td><td>{{x.doc}}</td><td>{{x.date.strftime('%d-%m-%Y') if x.date else ''}}</td><td>{{x.detail}}</td></tr>{% endfor %}</table>{% if L|length>200 %}<p>... more in the Excel.</p>{% endif %}</details>{% endfor %}{% endif %}
{% if r.held %}<h2>Not entered - for the CA ({{r.held|length}})</h2>
{% for src,L in r.hgroups %}<details><summary><b>{{src}}</b> - {{L|length}} - {{L[0].action}}</summary><table><tr><th>GSTIN</th><th>Name</th><th>Document</th><th>Date</th><th class=n>Taxable</th><th>Question for the CA</th></tr>
{% for d in L[:200] %}<tr><td>{{d.stin}}</td><td>{{d.name}}</td><td>{{d.inum}}</td><td>{{d.idt.strftime('%d-%m-%Y') if d.idt else ''}}</td><td class=n>{{ '{:,.2f}'.format(d.val) if d.val is not none else '' }}</td><td>{{d.ask}}</td></tr>{% endfor %}</table></details>{% endfor %}{% endif %}
{% if r.waiting %}<h2>Waiting for supplier ({{r.waiting|length}})</h2><p>In the purchase register but not in this GSTR-2B. Not part of this claim; they count in the month their supplier's filing reaches 2B. Full list in the Excel.</p>{% endif %}
{% if r.ins %}<h2>Purchase lines - how they were filled</h2><table><tr><th>How filled</th><th class=n>Lines</th></tr>{% for s,c in r.istat %}<tr><td>{{s}}</td><td class=n>{{c}}</td></tr>{% endfor %}</table>{% endif %}
{% if r.outs %}<h2>Sales lines - how they were filled</h2><table><tr><th>How filled</th><th class=n>Lines</th></tr>{% for s,c in r.ostat %}<tr><td>{{s}}</td><td class=n>{{c}}</td></tr>{% endfor %}</table>{% endif %}
{% endif %}'''

def view(res):
    g = collections.OrderedDict()
    for p in res['problems']: g.setdefault(p['msg'], []).append(p)
    rg = collections.OrderedDict()
    for x in res['review']: rg.setdefault(x['kind'], []).append(x)
    hg = collections.OrderedDict()
    for d in res['held']: hg.setdefault(d['src'], []).append(d)
    st = lambda L: collections.Counter(x['status'].split(' (')[0] for x in L).most_common()
    return dict(res, pgroups=sorted(g.items(), key=lambda kv: -len(kv[1])), rgroups=list(rg.items()), hgroups=list(hg.items()),
                istat=st(res['ins']), ostat=st(res['outs']), elig=round(sum(L['amt'] or 0 for L in res['ins']), 2))

@app.route('/', methods=['GET', 'POST'])
def v3_home():
    if request.method == 'GET': return render_template_string(PAGE, r=None)
    d = tempfile.mkdtemp(); paths = []; wrong = []
    SLOT = dict(f2b=('2B', 'GSTR-2B'), fg1=('1', 'GSTR-1'), fpreg=('preg', 'Purchase register'), fsreg=('sreg', 'Sales register'), ftool=('tool', 'Edited Excel'))
    NAME = {'2B': 'GSTR-2B', '1': 'GSTR-1', 'preg': 'purchase register', 'sreg': 'sales register', 'tool': 'edited Excel from this tool'}
    for slot in SLOT:
        for f in request.files.getlist(slot):
            if not f.filename: continue
            sd = os.path.join(d, slot); os.makedirs(sd, exist_ok=True)
            p = os.path.join(sd, os.path.basename(f.filename)); f.save(p)
            try: k = detect(p)[0]
            except Exception: k = None
            if k != SLOT[slot][0]:
                wrong.append('%s was put in the %s box, but %s' % (os.path.basename(p), SLOT[slot][1], ('it looks like the ' + NAME[k]) if k in NAME else 'the tool could not read it as one'))
            else: paths.append(p)
    if any(p.split(os.sep)[-2] == 'ftool' for p in paths): paths = [p for p in paths if p.split(os.sep)[-2] == 'ftool']
    if wrong:
        res = dict(info=[], problems=[dict(row='-', side='Files', doc='', msg=m) for m in wrong], ins=[], outs=[], review=[], waiting=[], held=[], json=None)
        k = uuid.uuid4().hex[:8]; STORE[k] = res
        return render_template_string(PAGE, r=type('R', (), view(res))(), k=k)
    num = lambda k: request.form.get(k) or '0'
    rv1 = [num('r1_%d' % i) for i in range(4)]; rv2 = [num('r2_%d' % i) for i in range(4)]
    opts = dict(notes=bool(request.form.get('notes')), b2cs=bool(request.form.get('b2cs')))
    try:
        gst = None
        for p in paths:
            try:
                k, g, _ = detect(p)
                if g: gst = g; break
            except Exception: pass
        st = load_settings(gst) if gst else {}
        res = run(paths, rv1, rv2, opts, st)
        if res.get('learned') and res.get('head'): save_settings(res['head']['gstin'], res['learned'])
    except Exception as e:
        res = dict(info=[], problems=[dict(row='-', side='Files', doc='', msg='Could not read the files: %s' % e)], ins=[], outs=[], review=[], waiting=[], held=[], json=None)
    k = uuid.uuid4().hex[:8]; STORE[k] = res
    return render_template_string(PAGE, r=type('R', (), view(res))(), k=k)

@app.route('/v3/dl/<k>/<kind>')
def v3_dl(k, kind):
    r = STORE.get(k) or abort(404)
    name = 'stmt1A_v3_%s_%s_%s' % (r['head']['gstin'], r['head']['f'], r['head']['t'])
    if kind == 'json' and r['json']: return send_file(io.BytesIO(r['json'].encode()), download_name=name + '.json', as_attachment=True, mimetype='application/json')
    if kind == 'xlsx':
        p = os.path.join(tempfile.mkdtemp(), 'x.xlsx'); to_excel(r, p); return send_file(p, download_name=name + '.xlsx', as_attachment=True)
    abort(404)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', 5050)), debug=False)
