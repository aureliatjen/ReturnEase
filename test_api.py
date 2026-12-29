"""Synthetic integration checks against a running stack. --live consumes Gemini quota, --save creates one ticket."""
import argparse, json, os,re
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from pathlib import Path
from evaluate import call
from math import isclose

def check(path,payload,status):
    try:
        call(path,payload)
    except SystemExit as err:
        assert f'({status})' in str(err),str(err)
        return
    raise AssertionError(f'Expected {status} for {path}')

def main(live=False,save=False):
    health=call('/health')
    print('Services',health,flush=True)
    assert health['chroma_passages']==23 and health['mongo']=='ok'
    if live and not health['gemini_configured']:raise SystemExit('Set credentials first.')
    mode='hosted' if live else 'local'
    expected=json.loads(Path('results/example.json').read_text())
    x=expected['request']
    assert len(x)==8 and 'order_id' not in x
    p=call('/predict',x)
    assert p['predicted_class']==expected['response']['predicted_class']
    assert abs(sum(p['scores'].values())-1)<1e-5
    assert len(p['shap'])==8 and abs(p['base']+sum(p['shap'].values())-max(p['scores'].values()))<1e-6
    for bad in [dict(order_id='X'),dict(photo_evidence_provided=2),dict(days_to_return=-1),
                dict(product_category='other'),dict(refund_amount_requested_usd=0),dict(abuse_type='Legitimate')]:
        check('/predict',{**x,**bad},422)
    assert call('/predict',dict(x,previous_dispute_count=27))['outside_sample_range']
    print('PASS prediction, SHAP sum, validation and range flag',flush=True)
    q=dict(question='Who pays return shipping for a defective item?',mode=mode)
    assert 'G4' in [a['code'] for a in call('/retrieve',q)]
    check('/agent',dict(q,save=True),422)
    if not health['gemini_configured']:check('/ask',dict(q,mode='hosted'),503)
    policy=call('/agent',q)
    assert 'policy_search' in policy['tools'] and 'prediction' not in policy and 'ticket_id' not in policy
    assert 'G4' in [d['code'] for d in policy['citations']]
    score=call('/agent',dict(question='Predict only. Give me a risk score only.',mode=mode,claim=x))
    assert score['tools']==['predict_api'] and score['prediction']['scores']==p['scores']
    case=call('/agent',dict(question='Investigate this defective item and check the no returns policy. What should I do next?',claim=x,save=save,mode=mode))
    assert case['prediction']['scores']==p['scores']
    assert 'policy_search' in case['tools'] and case['human_review'] and case['citations']
    assert 'Preserve any covered return rights' in case['internal_action']
    assert ('ticket_id' in case)==save
    print('PASS policy, score-only, combined assessment and explicit save control',flush=True)
    if save:
        tid=case['ticket_id']
        assert re.fullmatch('RF-[0-9A-F]{12}',tid)
        rows=call('/advisories')
        assert any(row['_id']==tid and row['request']['claim']==x for row in rows)
        rows=call('/case-status?ticket_id='+tid,{'status':'Awaiting evidence'})
        assert any(row['_id']==tid and row['status']=='Awaiting evidence' for row in rows)
        api=os.getenv('API_URL','http://127.0.0.1:8000')
        report=urlopen(api+'/cases/'+tid+'/report',timeout=10).read()
        assert report.startswith(b'%PDF')
        print('PASS MongoDB insert, read, status and PDF',tid,len(report),'bytes')
        Path('evidence').mkdir(exist_ok=True)
        Path('evidence/'+mode+'_ticket.pdf').write_bytes(report)
    Path('evidence').mkdir(exist_ok=True)
    Path('evidence/'+mode+'_tools.json').write_text(json.dumps(dict(policy=policy,score=score,case=case),indent=2),encoding='utf8')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for f in ['live','save']:parser.add_argument('--'+f,action='store_true')
    args=parser.parse_args()
    main(args.live,args.save)
