"""Follow-up policy checks. Run from the project root with --live for Gemini.
Each hosted answer is saved before moving on. No ticket or original holdout is modified.
"""
from pathlib import Path
import argparse, csv, json, os, time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# The first item reproduces a known failure. The next four are new diagnostic questions.
QUESTIONS = [
    ('regression','A4','Can a buyer demand free extras that were never in the offer?',
     'Buyers should not demand extra goods or services as a condition of completing the purchase.'),
    ('followup','A4','May a buyer insist on extra services beyond the original offer to complete the transaction?',
     'Buyers should not make services outside the offer a condition of completion.'),
    ('followup','A2','May a seller report suspected misuse of the returns process to eBay for review?',
     'The seller may report suspected misconduct to eBay for review.'),
    ('followup','S5','After eBay intervenes in a return, can I deduct money for a change in condition?',
     'There is no longer an option to deduct for changed condition after intervention.'),
    ('followup','NONE','Where do I change my eBay notification preferences?', 'Abstain.'),
]
ROOT = Path(__file__).resolve().parent
API = os.getenv('API_URL','http://127.0.0.1:8000').rstrip('/')
VERSION = 'policy-v2'

def call(path, data=None):
    request = Request(API+path, None if data is None else json.dumps(data).encode(),
                      headers={'Content-Type':'application/json'})
    try:
        with urlopen(request, timeout=150) as response:
            return json.load(response)
    except HTTPError as error:
        raise SystemExit(f'HTTP {error.code} on {path}. {error.read(300).decode(errors="replace")}') from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise SystemExit('No usable API response. Check the backend and run the same command to resume.') from None

def evaluate(live):
    mode = 'hosted' if live else 'local'
    dest = ROOT/'results'/f'qa_{mode}_policy_v2.csv'
    dest.parent.mkdir(exist_ok=True)
    rows = []
    if dest.exists():
        with dest.open(encoding='utf-8-sig',newline='') as f:
            rows = list(csv.DictReader(f))
        if len(rows)>len(QUESTIONS) or any(
                (r.get('kind'),r.get('expected'),r.get('question'),r.get('reference')) != QUESTIONS[i]
                or r.get('version')!=VERSION or r.get('mode')!=mode or not r.get('answer')
                or r.get('review_notes') is None
                for i,r in enumerate(rows)):
            raise SystemExit('Existing follow-up data do not match. Back them up separately before restarting.')
        print('Resuming with',len(rows),'saved rows.')
    if len(rows)<len(QUESTIONS):
        preflight = call('/ask',dict(question=QUESTIONS[0][2],mode='local'))
        if preflight.get('policy_version')!=VERSION:
            raise SystemExit('Backend needs an update. Run docker compose up -d --build backend')
        if live and not call('/health').get('gemini_configured'):
            raise SystemExit('Configure Gemini in the backend first.')
    for i in range(len(rows),len(QUESTIONS)):
        kind,expected,question,reference = QUESTIONS[i]
        body = dict(question=question,mode=mode)
        print(f'{mode} {i+1}/{len(QUESTIONS)} | {question}',flush=True)
        start = time.monotonic()
        result = call('/ask',body)
        if result.get('policy_version')!=VERSION or (live and result.get('engine')=='Local extract'):
            raise SystemExit('Unexpected response version or engine. No row saved.')
        codes = [d['code'] for d in result['citations']]
        status = result.get('citation_status','local')
        if expected=='NONE':
            match = not codes and (not live or status=='no_codes_returned')
        else:
            match = expected in codes
        row = dict(kind=kind,expected=expected,question=question,reference=reference,
                   mode=mode,version=VERSION,engine=result['engine'],answer=result['answer'],
                   retrieved=' '.join(result.get('retrieved_codes',[])),citations=' '.join(codes),
                   evidence=json.dumps({d['code']:d['summary'] for d in result['citations']},ensure_ascii=False),
                   citation_status=status,policy_filter=result.get('policy_filter','local'),
                   citation_or_refusal_match=int(match),seconds=round(time.monotonic()-start,3),
                   correct='',fully_supported='',review_notes='')
        tmp = dest.with_suffix('.tmp')
        with tmp.open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=row.keys())
            w.writeheader()
            w.writerows(rows+[row])
        tmp.replace(dest)
        rows.append(row)
        print('Saved', codes or status, row['policy_filter'],flush=True)
        if live and i+1<len(QUESTIONS):
            time.sleep(5)
    for group in ('regression','followup'):
        part=[r for r in rows if r['kind']==group]
        print(group,'citation/refusal matches',sum(int(r['citation_or_refusal_match']) for r in part),'/',len(part))
    print('Review answer content against the reference and evidence separately.',dest)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true',help='Use Gemini quota for up to five policy questions.')
    evaluate(parser.parse_args().live)
