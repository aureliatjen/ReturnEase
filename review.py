"""Read each hosted response alongside its references and record reviewer judgements."""
import csv,re,sys
from pathlib import Path

def choice(label,opts):
    value=''
    while value not in opts:
        value=input(label+' ['+'/'.join(opts)+'] ').strip().upper()
    return value
def main():
    p=Path('results/qa_hosted_holdout.csv')
    if not p.is_file():
        raise SystemExit('Run CHECK-GEMINI.cmd first.')
    notes={}
    for f in Path('backend/knowledge').glob('*.md'):
        head,*chunks=f.read_text(encoding='utf8').split('\n## ')
        for c in chunks:
            notes[c.split(' | ')[0]]=c.strip()+'\n'+head.splitlines()[1]
    with p.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    if len(rows)!=8:raise SystemExit('Hosted run incomplete. Resolve the API error and finish all eight questions.')
    for i,r in enumerate(rows,1):
        print('\n',i,'/ 8   ',r['question'],'\nReference   ',r['expected'],r['reference'],'\nResponse    ',r['answer'],'\nCited       ',r['citations'] or 'None')
        for k in dict.fromkeys([r['expected']]+r['citations'].split()):
            if k in notes:print('\n'+notes[k])
        if r['review_notes'] and choice('Keep existing verdict?',['Y','N'])=='Y':continue
        r['correct']=choice('Does it answer the question correctly or abstain appropriately?',['1','0'])
        r['fully_supported']=choice('Do the cited passages support every policy claim? Use NA for abstention.',['1','0','NA'])
        note=''
        while not note:
            note=input('Short reason in English, up to 100 characters > ').strip()[:100]
        r['review_notes']=note
        with p.open('w',newline='',encoding='utf8') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('Saved review in',p)
if __name__=='__main__':main()
