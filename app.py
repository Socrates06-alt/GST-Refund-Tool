"""Web page for Statement 1A (utility v3.0).   Run: python3 app.py  then open http://localhost:5050
On a server: gunicorn app:app --workers 1 --timeout 120   (set APP_PASSWORD to ask for a login)"""
import os, io, json, tempfile, uuid, collections, datetime as dt
from flask import Flask, request, send_file, render_template_string, abort, redirect
from gstrefund import detect, run, to_excel, CATS, DOC_TYPES, IN_TYPES
from gstrefund.decisions import clean_edits
from gstrefund.rules import RULES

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
.up{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.slot{border:1px solid #bbc;border-radius:8px;padding:10px;background:#fff}.slot b{display:block}.slot small{display:block;color:#666;margin:2px 0 8px;min-height:32px}.slot input{width:100%}.ed{display:grid;grid-template-columns:repeat(2,1fr);gap:4px;padding:6px;background:#f7f9fc}.ed label{font-size:12px;display:flex;flex-direction:column}.ed input,.ed select{font-size:12px}</style>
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
<div class=card>1. CA decisions open<b style="color:{{'#b26b00' if r.open_cards else '#2e9e5b'}}">{{r.open_cards}}</b></div>
<div class=card>2. Cross-check<b>{{r.review|length}}</b></div>
<div class=card>3. Utility errors<b style="color:{{'#c0392b' if r.problems else '#2e9e5b'}}">{{r.problems|length}}</b></div>
<div class=card>Eligible ITC<b style="font-size:15px">{{ '{:,.2f}'.format(r.elig) }}</b></div></div>
<p>{% if r.json %}<a class=b href="/v3/dl/{{k}}/json">Download JSON</a>{% endif %}<a class=b href="/v3/dl/{{k}}/xlsx">Download Excel</a></p>
<p class=note style="margin:6px 0">Work in this order: <b>1. decisions</b> (they decide which rows exist), <b>2. cross-check</b> (fix Tally or confirm), <b>3. utility errors</b> (checked on the final rows; they stop the JSON).</p>
{% endif %}

{% if r.cards or r.rules %}<h2>1. Decisions for the CA</h2>
{% if r.rules %}<details {{'open' if r.open_rules}}><summary><b>Tool rules</b> - {{r.open_rules}} not yet confirmed for this client (confirm once)</summary>
<form method=post action="/v3/{{k}}/rules"><table><tr><th>Rule the tool applies</th><th>Confirmed</th></tr>
{% for x in r.rules %}<tr><td>{{x.text}}</td><td><label><input type=checkbox name="{{x.key}}" {{'checked' if x.confirmed}}> {{x.confirmed or 'not yet'}}</label></td></tr>{% endfor %}</table>
<button>Save confirmations</button></form></details>{% endif %}
{% for src,L in r.cgroups %}<details {{'open' if L|selectattr('decision','equalto','')|list}}><summary><b>{{src}}</b> - {{L|length}} card(s), {{L|selectattr('decision','equalto','')|list|length}} open - {{L[0].kind}}</summary>
<p><small>{{L[0].help}}</small></p>
{% if L|length > 1 %}<form method=post action="/v3/{{k}}/decide_all" style="margin:4px 0"><input type=hidden name=src value="{{src}}">
{% if L[0].can_enter %}<button name=action value=enter>Enter all open</button>{% endif %}<button name=action value=leave style="background:#666">Leave out all open</button></form>{% endif %}
<table><tr><th>GSTIN / name</th><th>Document</th><th>Date</th><th class=n>Taxable</th><th class=n>Tax</th><th>ITC (2B)</th><th>Question</th><th>Decision</th></tr>
{% for c in L %}<tr id="c{{c.id}}"><td>{{c.stin}}<br><small>{{c.name}}</small></td><td>{{c.inum}}{% if c.orig_inum %}<br><small>amends {{c.orig_inum}}</small>{% endif %}</td>
<td>{{c.idt.strftime('%d-%m-%Y') if c.idt else ''}}</td><td class=n>{{ '{:,.2f}'.format(c.val) if c.val is not none else '-' }}</td>
<td class=n>{{ '{:,.2f}'.format((c.iamt or 0)+(c.camt or 0)+(c.samt or 0)+(c.cess or 0)) }}</td><td>{{c.itc}}</td><td><small>{{c.ask}}{% if c.note %}<br><i>{{c.note}}</i>{% endif %}</small></td>
<td style="min-width:230px"><b style="color:{{'#2e9e5b' if c.decision=='enter' else '#666' if c.decision=='leave' else '#b26b00'}}">{{ {'enter':'Enter','leave':'Leave out'}.get(c.decision,'Not decided') }}</b>
{% if c.by %}<small> ({{c.by}})</small>{% endif %}{% if c.edits %}<br><small>edited: {{ c.edits.keys()|join(', ') }}</small>{% endif %}
<form method=post action="/v3/{{k}}/decide" style="margin:4px 0"><input type=hidden name=id value="{{c.id}}">
{% if c.can_enter %}<button name=action value=enter>Enter</button>{% endif %}<button name=action value=leave style="background:#666">Leave out</button>
{% if c.decision %}<button name=action value=clear style="background:#aaa">Undo</button>{% endif %}
<details><summary>Edit</summary><div class=ed>
<label>Type<select name=istype><option value="">{{c.enter_as or '(choose)'}}</option>{% for t in IN_TYPES %}<option {{'selected' if c.edits.istype==t}}>{{t}}</option>{% endfor %}</select></label>
<label>Document<select name=dtype><option value="">{{c.dtype}}</option>{% for t in DOC_TYPES %}<option {{'selected' if c.edits.dtype==t}}>{{t}}</option>{% endfor %}</select></label>
<label>Name<input name=name value="{{c.edits.name or ''}}" placeholder="{{c.name}}"></label><label>No.<input name=inum value="{{c.edits.inum or ''}}" placeholder="{{c.inum}}"></label>
<label>Date<input name=idt value="{{c.edits.idt or ''}}" placeholder="dd-mm-yyyy"></label><label>Port code<input name=port value="{{c.edits.port or ''}}" placeholder="{{c.port}}"></label>
<label>HSN/SAC<input name=hsn value="{{c.edits.hsn or ''}}"></label><label>Rate %<input name=rate value="{{c.edits.rate if c.edits.rate is not none else ''}}"></label>
<label>Category<select name=cat><option value=""></option>{% for t in CATS %}<option {{'selected' if c.edits.cat==t}}>{{t}}</option>{% endfor %}</select></label>
{% for f,lab in (('val','Taxable'),('iamt','IGST'),('camt','CGST'),('samt','SGST'),('cess','Cess')) %}<label>{{lab}}<input name={{f}} value="{{c.edits[f] if c.edits[f] is defined else ''}}" placeholder="{{c[f] if c[f] is not none else ''}}"></label>{% endfor %}
<button name=action value=edit>Save and enter</button><br><small>Blank fields keep the value from the file.</small></div></details></form></td></tr>{% endfor %}</table></details>{% endfor %}{% endif %}

{% if r.review %}<h2>2. Cross-check - 2B and GSTR-1 against the registers ({{r.review|length}})</h2><p>Nothing here stops the JSON; it is what a person should look at before filing.</p>
{% for kind,L in r.rgroups %}<details><summary><b>{{kind}}</b> - {{L|length}}</summary><table><tr><th>Side</th><th>GSTIN</th><th>Document</th><th>Date</th><th>Detail</th></tr>
{% for x in L[:200] %}<tr><td>{{x.side}}</td><td>{{x.gstin}}</td><td>{{x.doc}}</td><td>{{x.date.strftime('%d-%m-%Y') if x.date else ''}}</td><td>{{x.detail}}</td></tr>{% endfor %}</table>{% if L|length>200 %}<p>... more in the Excel.</p>{% endif %}</details>{% endfor %}{% endif %}

<h2>3. Utility errors</h2>
{% if r.problems %}<div class=bad><b>{{r.problems|length}} line(s) break a utility rule - the JSON is made only when there are none.</b>
Fix them on this page where you can (HSN by supplier, stock groups, decisions), or download the Excel, fix the red rows on the sheet "Statement 1A" and upload that Excel again.</div>
<table><tr><th>Problem</th><th>Lines</th><th>Examples</th></tr>{% for m,L in r.pgroups %}<tr><td>{{m}}</td><td class=n>{{L|length}}</td><td>{% for p in L[:6] %}{{p.side}} {{p.doc}} (row {{p.row}}){{', ' if not loop.last}}{% endfor %}{% if L|length>6 %} ...{% endif %}</td></tr>{% endfor %}</table>
{% elif r.json %}<div class=ok><b>Every line passes the utility rules.</b> The JSON is ready.</div>{% endif %}

{% if r.held %}<h2>Not entered - listed only ({{r.held|length}})</h2><p><small>2B says the credit is not available, rejected or reversed; sales-side items from GSTR-1; and cards not yet entered.</small></p>
{% for src,L in r.hgroups %}<details><summary><b>{{src}}</b> - {{L|length}} - {{L[0].action}}</summary><table><tr><th>GSTIN</th><th>Name</th><th>Document</th><th>Date</th><th class=n>Taxable</th><th>What happened</th></tr>
{% for d in L[:200] %}<tr><td>{{d.stin}}</td><td>{{d.name}}</td><td>{{d.inum}}</td><td>{{d.idt.strftime('%d-%m-%Y') if d.idt else ''}}</td><td class=n>{{ '{:,.2f}'.format(d.val) if d.val is not none else '' }}</td><td>{{d.action}}</td></tr>{% endfor %}</table></details>{% endfor %}{% endif %}

{% if r.hsnfix or r.groups %}<h2>Settings for this client (kept for next month)</h2>{% endif %}
{% if r.hsnfix %}<details open><summary><b>HSN by supplier</b> - {{r.hsnfix|length}} supplier(s) with purchase lines that have no valid HSN</summary>
<form method=post action="/v3/{{k}}/hsn"><table><tr><th>Supplier GSTIN</th><th>Name</th><th class=n>Lines</th><th>Rates</th><th>HSN to use (4, 6 or 8 digits)</th></tr>
{% for x in r.hsnfix %}<tr><td>{{x.gstin}}</td><td>{{x.name}}</td><td class=n>{{x.lines}}</td><td>{{x.rates}}</td><td><input name="h|{{x.key}}" value="{{x.fix}}" pattern="[0-9]{4}([0-9]{2}){0,2}" style="width:110px"></td></tr>{% endfor %}</table>
<button>Save HSN and rebuild</button> <small>Used only where the register (or 2B) gives no valid HSN for that supplier.</small></form></details>{% endif %}
{% if r.groups %}<details><summary><b>Stock group &rarr; category</b> - {{r.groups|length}} group(s) in the purchase register</summary>
<form method=post action="/v3/{{k}}/groups"><table><tr><th>Stock group</th><th class=n>Lines</th><th>Category</th><th>Why</th></tr>
{% for x in r.groups %}<tr><td>{{x.group or '(blank)'}}</td><td class=n>{{x.lines}}</td><td><select name="g|{{x.group}}">{% for t in CATS %}<option {{'selected' if x.cat==t}}>{{t}}</option>{% endfor %}</select></td><td><small>{{'saved' if x.saved else x.why}}</small></td></tr>{% endfor %}</table>
<button>Save categories and rebuild</button></form></details>{% endif %}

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
    cg = collections.OrderedDict()
    for c in res.get('cards') or []: cg.setdefault(c['src'], []).append(c)
    st = lambda L: collections.Counter(x['status'].split(' (')[0] for x in L).most_common()
    return dict(res, pgroups=sorted(g.items(), key=lambda kv: -len(kv[1])), rgroups=list(rg.items()), hgroups=list(hg.items()), cgroups=list(cg.items()),
                open_cards=sum(1 for c in res.get('cards') or [] if not c['decision']), open_rules=sum(1 for x in res.get('rules') or [] if not x['confirmed']),
                istat=st(res['ins']), ostat=st(res['outs']), elig=round(sum(L['amt'] or 0 for L in res['ins']), 2))
def show(res, k):
    return render_template_string(PAGE, r=type('R', (), view(res))(), k=k, IN_TYPES=IN_TYPES, DOC_TYPES=DOC_TYPES, CATS=CATS)
def build(job):
    """run (or run again) a stored upload with this client's saved settings; keep what the tool learned"""
    st = load_settings(job['gstin']) if job.get('gstin') else {}
    res = run(job['paths'], job['rv1'], job['rv2'], job['opts'], st)
    if res.get('learned') and res.get('head'): save_settings(res['head']['gstin'], res['learned'])
    job['res'] = res
    return res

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
    k = uuid.uuid4().hex[:8]
    if wrong:
        res = dict(info=[], problems=[dict(row='-', side='Files', doc='', msg=m) for m in wrong], ins=[], outs=[], review=[], held=[], json=None)
        STORE[k] = dict(res=res); return show(res, k)
    num = lambda f: request.form.get(f) or '0'
    job = dict(paths=paths, rv1=[num('r1_%d' % i) for i in range(4)], rv2=[num('r2_%d' % i) for i in range(4)],
               opts=dict(notes=bool(request.form.get('notes')), b2cs=bool(request.form.get('b2cs'))), gstin=None)
    for p in paths:
        try:
            g = detect(p)[1]
            if g: job['gstin'] = g; break
        except Exception: pass
    try: res = build(job)
    except Exception as e:
        res = dict(info=[], problems=[dict(row='-', side='Files', doc='', msg='Could not read the files: %s' % e)], ins=[], outs=[], review=[], held=[], json=None)
        job['res'] = res
    STORE[k] = job
    return show(res, k)

def _job(k):
    job = STORE.get(k)
    if not job or not job.get('paths') or not job.get('gstin'): abort(404, 'This result is no longer on the server - upload the files again.')
    return job
def _save_and_rebuild(k, change):
    job = _job(k); st = load_settings(job['gstin']); change(st); save_settings(job['gstin'], st); build(job)
    return redirect('/v3/%s' % k)

@app.route('/v3/<k>')
def v3_view(k):
    job = STORE.get(k) or abort(404, 'This result is no longer on the server - upload the files again.')
    return show(job['res'], k)

@app.route('/v3/<k>/decide', methods=['POST'])
def v3_decide(k):
    cid = request.form.get('id', ''); act = request.form.get('action', '')
    def change(st):
        D = st.setdefault('decisions', {})
        if act == 'clear': D.pop(cid, None); return
        old = D.get(cid) or {}
        edits = clean_edits(request.form) if act == 'edit' else old.get('edits', {})
        D[cid] = dict(action='leave' if act == 'leave' else 'enter', edits=edits, on=dt.date.today().strftime('%d-%m-%Y'))
    return _save_and_rebuild(k, change)

@app.route('/v3/<k>/decide_all', methods=['POST'])
def v3_decide_all(k):
    src = request.form.get('src', ''); act = 'leave' if request.form.get('action') == 'leave' else 'enter'
    cards = [c for c in _job(k)['res'].get('cards') or [] if c['src'] == src and not c['decision'] and (c['can_enter'] or act == 'leave')]
    def change(st):
        D = st.setdefault('decisions', {})
        for c in cards: D[c['id']] = dict(action=act, edits={}, on=dt.date.today().strftime('%d-%m-%Y'))
    return _save_and_rebuild(k, change)

@app.route('/v3/<k>/rules', methods=['POST'])
def v3_rules(k):
    def change(st):
        ok = st.setdefault('rules_confirmed', {})
        for key, _ in RULES:
            if request.form.get(key): ok.setdefault(key, dt.date.today().strftime('%d-%m-%Y'))
            else: ok.pop(key, None)
    return _save_and_rebuild(k, change)

@app.route('/v3/<k>/hsn', methods=['POST'])
def v3_hsn(k):
    def change(st):
        fx = st.setdefault('supplier_hsn_fix', {})
        for f, v in request.form.items():
            if not f.startswith('h|'): continue
            key = f[2:]; v = v.strip()
            if v.isdigit() and len(v) in (4, 6, 8): fx[key] = dict(hsn=v)
            elif not v: fx.pop(key, None)
    return _save_and_rebuild(k, change)

@app.route('/v3/<k>/groups', methods=['POST'])
def v3_groups(k):
    def change(st):
        gm = st.setdefault('group_category', {})
        for f, v in request.form.items():
            if f.startswith('g|') and v in CATS: gm[f[2:]] = v
    return _save_and_rebuild(k, change)

@app.route('/v3/dl/<k>/<kind>')
def v3_dl(k, kind):
    r = (STORE.get(k) or abort(404))['res']
    name = 'stmt1A_v3_%s_%s_%s' % (r['head']['gstin'], r['head']['f'], r['head']['t'])
    if kind == 'json' and r['json']: return send_file(io.BytesIO(r['json'].encode()), download_name=name + '.json', as_attachment=True, mimetype='application/json')
    if kind == 'xlsx':
        p = os.path.join(tempfile.mkdtemp(), 'x.xlsx'); to_excel(r, p); return send_file(p, download_name=name + '.xlsx', as_attachment=True)
    abort(404)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', 5050)), debug=False)
