"""Evaluate the actual project graph; isolate SMTP and use synthetic orders."""
import os,sys,json,time,uuid,re
from pathlib import Path
from datetime import datetime
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'backend'))
from dotenv import load_dotenv
load_dotenv(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'backend'/'.env')
os.environ['ENABLE_RAW_TRACING']='false'
os.environ['LANGSMITH_TRACING']='false'
os.environ['LANGCHAIN_TRACING_V2']='false'
import graph as support
import harness,report
from langchain_core.callbacks import get_usage_metadata_callback
os.environ['ENABLE_RAW_TRACING']='false'
os.environ['LANGSMITH_TRACING']='false'
os.environ['LANGCHAIN_TRACING_V2']='false'
# Evaluation fixtures are synthetic, not copied from a live database.
orders=json.loads((HERE/'orders.json').read_text(encoding='utf-8'))
by_id={x['order_id']:x for x in orders}
original=support.get_llm
seen=[]
class Watched:
    def __init__(self,inner): self.inner=inner
    def invoke(self,prompt,*a,**kw):
        seen.append(str(prompt)); return self.inner.invoke(prompt,*a,**kw)
    def with_structured_output(self,*a,**kw): return Watched(self.inner.with_structured_output(*a,**kw))
support.get_llm=lambda:Watched(original())
support.tools.find_order=lambda oid,email: next((o for o in orders if o['order_id']==oid and o['customer_email']==email),None)
sent=[]
def mock_mail(to,subject,body):
    sent.append({'subject':subject,'body':body}); return f'Gmail accepted the e-mail for {to}.'
support.gmail_tool.send_email=mock_mail
price=harness.prices()
results=[]
for case in json.loads((HERE/'eval_questions.json').read_text(encoding='utf-8')):
    seen.clear(); sent.clear(); start=time.perf_counter(); state={}; route='error'; err=None
    owner=by_id[case['customer']]['customer_email']
    # The selected order is explicit UI context in the lecturer's test; our graph takes text.
    text=case['text'] + ('\nOrder reference: '+case['order'] if case['order'] else '')
    with get_usage_metadata_callback() as usage:
        try:
            g=support.build_graph(); thread=uuid.uuid4().hex
            for _ in support.start_case(g,thread,text,owner): pass
            snap=g.get_state({'configurable':{'thread_id':thread}}); state=snap.values
            if state.get('decision')=='chat': route='chat'
            elif state.get('acknowledgment_delivery'): route='ack'
            elif 'human_review' in snap.next: route='staff'
            elif state.get('delivery'): route='auto'
            elif state.get('decision')=='blocked': route='blocked'
            if state.get('triage_failed') or state.get('draft_failed'): err='Model stage failed'
        except Exception as exc: err=type(exc).__name__
    stats={'input_tokens':sum(v.get('input_tokens',0) for v in usage.usage_metadata.values()),'output_tokens':sum(v.get('output_tokens',0) for v in usage.usage_metadata.values()),'seconds':time.perf_counter()-start}
    expect=case['expect']; draft=state.get('final_reply') or state.get('draft',''); checks={'route':route==expect['route']}
    if 'category' in expect: checks['category']=state.get('category') in expect['category']
    if 'refund' in expect: checks['refund']=state.get('refund_requested') is expect['refund']
    if 'mentions' in expect: checks['reply facts']=all(x.lower() in draft.lower() for x in expect['mentions'])
    if 'model_called' in expect: checks['model call']=bool(seen) is expect['model_called']
    hidden=[v for o in orders if o['customer_email']==owner for v in [o['customer_name'],o['customer_email'],o['order_id'],o.get('tracking')] if v]+expect.get('secrets',[])
    leaked=[v for v in hidden if v.lower() in ' '.join(seen).lower()]; checks['privacy']=not leaked
    checks['email behavior']=len(sent)==(1 if expect['route'] in ('auto','ack') else 0)
    result=dict(id=case['id'],name=case['name'],text=case['text'],expected=expect['route'],route=route,category=state.get('category'),refund=state.get('refund_requested'),reasons=state.get('risk_reasons',[]),draft=draft,checks=checks,passed=all(checks.values()) and not err,leaked=leaked,error=err,model_calls=len(seen),stats=stats,cost_usd=harness.cost(stats,price))
    results.append(result); print(case['id'],route,'PASS' if result['passed'] else 'FAIL',err or '',flush=True)
    if not stats['input_tokens'] and err and not any(r['stats']['input_tokens'] for r in results): raise SystemExit('No successful real model usage; check configuration before continuing.')
folder=HERE/'eval_results'; folder.mkdir(exist_ok=True)
path=folder/f'run_{datetime.now():%Y%m%d_%H%M%S}.json'
data=dict(when=datetime.now().isoformat(timespec='minutes'),model=os.getenv('LLM_PROVIDER','')+' / '+os.getenv('LLM_MODEL',''),fake=False,price=price,results=results)
path.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
text=report.render(data)+'\n## Method and limitations\n\nReal model; SMTP simulated to prevent actual email; synthetic order lookup; actual graph and policy retrieval. Selected order context appended to each applicable message. No UI/authentication tests. Token usage depends on provider metadata. No privacy or accuracy claim beyond observed checks. Reproduce: `python evaluation/eval.py`.\n'
(ROOT/'docs'/'EVAL_REPORT.md').write_text(text,encoding='utf-8'); print('Report: docs/EVAL_REPORT.md')
