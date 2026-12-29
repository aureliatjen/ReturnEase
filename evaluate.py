"""Run from the project root. No dependencies beyond Python 3.10+. Live mode uses quota."""
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import argparse,csv,json,time,os
def call(path,data=None):
    url=os.getenv("API_URL","http://127.0.0.1:8000").rstrip('/')+path
    req=Request(url,None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=180) as r:
            return json.load(r)
    except HTTPError as ex:
        raise SystemExit(f"{path} failed ({ex.code}) {ex.read().decode()[:300]}") from ex

def run(live=False,limit=0,holdout=False):
    mode='hosted' if live else 'local'
    if live and not call('/health')['gemini_configured']:
        raise SystemExit('Configure Gemini in .env and recreate backend before running --live.')
    source=list(csv.DictReader(open('holdout.csv' if holdout else 'questions.csv',encoding='utf8')))[:limit or None]
    out=Path('results')/('qa_'+mode+('_holdout' if holdout else '')+'.csv')
    out.parent.mkdir(exist_ok=True)
    ranks=[]; matches=[]; refusals=[]
    with out.open('w',newline='',encoding='utf8') as f:
        for i,row in enumerate(source,1):
            expected=row['expected']
            body={'question':row['question'],'mode':mode}
            start=time.perf_counter()
            docs=call('/retrieve',body)
            answer=call('/ask',body)
            codes=[d['code'] for d in docs]
            cited=[d['code'] for d in answer['citations']]
            rank=codes.index(expected)+1 if expected in codes else 0
            ok=expected in cited if expected!='NONE' else not cited
            if expected!='NONE':
                ranks.append(rank)
                matches.append(ok)
            else:refusals.append(ok)
            row.update(top3=' '.join(codes),rank=rank if expected!='NONE' else '',
                       engine=answer['engine'],answer=answer['answer'],citations=' '.join(cited),
                       citation_or_refusal_match=int(ok),seconds=round(time.perf_counter()-start,3),
                       correct='',fully_supported='',review_notes='')
            if i==1:
                writer=csv.DictWriter(f,fieldnames=row);writer.writeheader()
            writer.writerow(row);f.flush()
            print(i,expected,row['top3'],row['citations'] or 'abstain',flush=True)
    if ranks:
        n=len(ranks)
        print(f'In scope {n} | Hit@1 {ranks.count(1)/n:.3f} | Hit@3 {sum(bool(r) for r in ranks)/n:.3f} | MRR@3 {sum(1/r if r else 0 for r in ranks)/n:.3f} | expected citation {sum(matches)}/{n}')
    print('Correct abstentions',sum(refusals),'/',len(refusals))
    print('Read each answer against the reference and sources. Fill the last 3 columns in a copy of',out)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--live',action='store_true')
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--holdout',action='store_true')
    args=p.parse_args()
    run(args.live,args.limit,args.holdout)
