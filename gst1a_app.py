"""Upload screen: drop GSTR-2B + GSTR-1 files -> checks -> download JSON + Excel.   Run: python3 gst1a_app.py  then open http://localhost:5050"""
import os, tempfile, uuid, io, collections
from flask import Flask, request, send_file, render_template_string, abort
import gst1a
app=Flask(__name__); STORE={}
PASSWORD=os.environ.get('APP_PASSWORD')   # set this on the server; when empty (running on your own computer) no login is asked
@app.before_request
def need_login():
    if PASSWORD:
        au=request.authorization
        if not au or au.password!=PASSWORD:
            from flask import Response
            return Response('Login required',401,{'WWW-Authenticate':'Basic realm="GST tool"'})
PAGE='''<!doctype html><meta charset=utf-8><title>Statement 1A tool</title>
<style>body{font:16px system-ui;max-width:1240px;margin:30px auto;padding:0 16px;color:#222}h1{font-size:24px}
.box{border:2px dashed #888;border-radius:10px;padding:24px;text-align:center;background:#fafafa}
button,a.b{background:#1a56db;color:#fff;border:0;border-radius:6px;padding:10px 18px;font-size:16px;text-decoration:none;display:inline-block;margin:4px}
details{margin:8px 0}summary{cursor:pointer;padding:6px;background:#f1f5fb;border-radius:4px}table{border-collapse:collapse;width:100%;margin:10px 0}td,th{border:1px solid #ccc;padding:5px 8px;text-align:left;font-size:14px}
.nw{white-space:nowrap}.ok{background:#e7f6ec;border:1px solid #2e9e5b;padding:10px;border-radius:6px}.bad{background:#fdeaea;border:1px solid #c0392b;padding:10px;border-radius:6px}.note{background:#fff7e0;border:1px solid #d9a400;padding:10px;border-radius:6px;margin-top:8px}</style>
<h1>Statement 1A tool - old format (utility v2.0)</h1><p><a href='/'>Go to the new format (v3.0)</a></p>
<form method=post action='/v2' enctype=multipart/form-data><div class=box>
<p><b>1. GSTR-2B</b> file(s) - Excel or JSON, one per month<br><input type=file name=files multiple accept=".xlsx,.json" required></p>
<p><b>2. GSTR-1</b> file(s) - JSON or Excel, one per month<br><input type=file name=files multiple accept=".xlsx,.json" required></p>
<p><button>Check and create files</button></p></div></form>
{% if r %}<h2>Result</h2>
<table><tr><th>File</th><th>Name</th><th>GSTIN</th><th>Month</th></tr>{% for i in r.info %}<tr><td>{{i[0]}}</td><td>{{i[1]}}</td><td>{{i[2]}}</td><td>{{i[3]}}</td></tr>{% endfor %}</table>
{% if r.gstin %}<p>GSTIN <b>{{r.gstin}}</b> &middot; period <b>{{r.f}}</b> to <b>{{r.t}}</b> &middot; purchase rows <b>{{r.inward|length}}</b> &middot; sales rows <b>{{r.out|length}}</b></p>{% endif %}
{% if r.errs %}<div class=bad><b>{{r.errs|length}} problem(s). The JSON is not created until these are fixed.</b></div>
<table><tr><th>Row</th><th>Side</th><th>Document</th><th>Problem</th></tr>{% for e in r.errs[:200] %}<tr><td>{{e[0]}}</td><td>{{e[1]}}</td><td>{{e[2]}}</td><td>{{e[3]}}</td></tr>{% endfor %}</table>
{% elif r.json %}<div class=ok><b>All checks passed.</b></div>{% endif %}
{% if r.gstin %}<p>{% if r.json %}<a class=b href="/dl/{{k}}/json">Download JSON</a>{% endif %}<a class=b href="/dl/{{k}}/xlsx">Download Excel</a></p>{% endif %}
{% if r.ignored %}<div class=note>{{r.ignored}} credit/debit note(s) ignored, as per the CA.</div>{% endif %}
{% if r.gstin %}<h2>GSTR-2B purchase sheets - for the CA</h2>
<p>Each sheet below is read in full. Nothing in these tables is in the JSON. The Excel file has the same rows on the sheet <b>"For CA review"</b>, with a column for the CA's decision.</p>
{% for s in r.sections %}<h3>{{s.title}} <small style="font-weight:normal">- {{s.rows|length}} row(s)</small></h3>
{% if s.rows %}<table><tr>{% for c in s.cols %}<th>{{c[0]}}</th>{% endfor %}</tr>
{% for d in s.rows[:100] %}<tr>{% for c in s.cols %}<td{% if c[1] in ('idt','val','iamt','camt','samt','cess','stin','inum') %} class=nw{% endif %}>{% if c[1]=='idt' %}{{d.idt.strftime('%d-%m-%Y') if d.idt else ''}}{% elif c[1] in ('val','iamt','camt','samt','cess') %}{{ '{:,.2f}'.format(d[c[1]]) if d[c[1]] is not none else '-' }}{% elif c[1]=='action' %}{{d.action}}{% if d.note %}. {{d.note}}{% endif %}{% else %}{{d[c[1]]}}{% endif %}</td>{% endfor %}</tr>{% endfor %}</table>
{% if s.rows|length>100 %}<p>... and {{s.rows|length-100}} more in the Excel file.</p>{% endif %}
{% else %}<table><tr>{% for c in s.cols %}<th>{{c[0]}}</th>{% endfor %}</tr><tr><td colspan="{{s.cols|length}}"><i>No rows in this file.</i></td></tr></table>{% endif %}
{% endfor %}{% endif %}
{% if r.groups %}<h2>Other items for the CA to review ({{r.other_n}} item{{'s' if r.other_n!=1 else ''}})</h2>
<table><tr><th>Source sheet</th><th>What it is</th><th>Rows</th><th>Taxable value</th><th>Question for the CA</th></tr>
{% for sh,L in r.groups.items() %}<tr><td><b>{{sh}}</b></td><td>{{L[0].kind}}</td><td>{{L|length}}</td><td>{{ '{:,.2f}'.format(L|sum(attribute='val_n')) }}</td><td>{{L[0].ask}}</td></tr>{% endfor %}</table>
{% for sh,L in r.groups.items() %}<details><summary><b>{{sh}}</b> - {{L|length}} row(s)</summary>
<p><i>Would go in Statement 1A as:</i> {{L[0].one_a or '-'}}</p>
<table><tr><th>GSTIN</th><th>Document</th><th>Date</th><th>Taxable</th><th>Tax</th><th>What happened</th></tr>
{% for d in L[:100] %}<tr><td>{{d.stin}}</td><td>{{d.inum}}{% if d.orig_inum %} <small>(was {{d.orig_inum}})</small>{% endif %}</td><td>{{d.idt.strftime('%d-%m-%Y') if d.idt else ''}}</td><td>{{ '{:,.2f}'.format(d.val) if d.val is not none else '-' }}</td><td>{{ '{:,.2f}'.format(d.tax_n) }}</td><td>{{d.action}}{% if d.note %}. {{d.note}}{% endif %}</td></tr>{% endfor %}</table>
{% if L|length>100 %}<p>... and {{L|length-100}} more in the Excel file.</p>{% endif %}</details>{% endfor %}{% endif %}
{% endif %}'''
@app.route('/v2',methods=['GET','POST'])
def home():
    if request.method=='GET': return render_template_string(PAGE,r=None)
    d=tempfile.mkdtemp(); paths=[]
    for f in request.files.getlist('files'):
        p=os.path.join(d,os.path.basename(f.filename)); f.save(p); paths.append(p)
    try: r=gst1a.run_files(paths)
    except Exception as e: r=dict(info=[],errs=[('-','files','','Could not read the files: %s'%e)],inward=[],out=[],exc=[],json=None,ignored=0)
    k=uuid.uuid4().hex[:8]; STORE[k]=r
    G=gst1a.review_groups(r) if r.get('exc') else {}
    secs,used=gst1a.inward_sections(r) if r.get('gstin') else ([],set())
    G=collections.OrderedDict((k,L) for k,L in G.items() if k not in used)
    for L in G.values():
        for d in L: d['val_n']=d['val'] or 0; d['tax_n']=gst1a._tax(d)
    r=dict(r,groups=G,sections=secs,other_n=sum(len(L) for L in G.values()))
    return render_template_string(PAGE,r=type('R',(),r)(),k=k)
@app.route('/dl/<k>/<kind>')
def dl(k,kind):
    r=STORE.get(k) or abort(404)
    name='stmt1A_%s_%s'%(r['f'],r['t'])
    if kind=='json' and r['json']: return send_file(io.BytesIO(r['json'].encode()),download_name=name+'.json',as_attachment=True,mimetype='application/json')
    if kind=='xlsx':
        b=io.BytesIO(); p=os.path.join(tempfile.mkdtemp(),'x.xlsx'); gst1a.to_excel(r,p); return send_file(p,download_name=name+'.xlsx',as_attachment=True)
    abort(404)
import stmt1a_v3_app  # noqa: E402,F401  (new-format pages: / and /v3/...)
if __name__=='__main__':
    import gst1a_app as _m   # run the imported module, so the new-format pages are on the same app
    _m.app.run(host='127.0.0.1',port=5050)
