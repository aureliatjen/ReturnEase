"""Persistent Chroma v2 service. One curated policy subsection per document vector."""
import hashlib, os, re, time
from pathlib import Path
import httpx
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
import onnxruntime as ort
from tokenizers import Tokenizer

HERE = Path(__file__).resolve().parent

def load_passages():
    docs = {}
    for path in sorted((HERE/'knowledge').glob('*.md')):
        header, *parts = path.read_text(encoding='utf8').strip().split('\n## ')
        title, url = header.strip().splitlines()
        for part in parts:
            heading, text = part.strip().split('\n', 1)
            code, section = heading.split(' | ',1)
            assert code not in docs and url.startswith('https://www.ebay.com/')
            docs[code] = dict(code=code, section=section, source=title[2:], url=url,
                              summary=' '.join(text.split()), file=path.name)
    return docs

class Search:
    def __init__(self):
        cfg = ort.SessionOptions()
        cfg.intra_op_num_threads = 2
        self.encoder = ort.InferenceSession(str(HERE/'encoder/model_quantized.onnx'),cfg,
                                             providers=['CPUExecutionProvider'])
        self.tok = Tokenizer.from_file(str(HERE/'encoder/tokenizer.json'))
        self.tok.enable_truncation(max_length=256)
        self.docs = load_passages()
        # Rank all 23 vectors and use word overlap to disambiguate similar events.
        self.words=TfidfVectorizer(ngram_range=(1,2),stop_words='english',sublinear_tf=True)
        self.index=self.words.fit_transform(d['section']+' '+d['summary'] for d in self.docs.values())
        self.name = 'rd-minilm-'+hashlib.sha256(str(self.docs).encode()).hexdigest()[:14]
        host = os.getenv('CHROMA_URL','http://127.0.0.1:8010').rstrip('/')
        self.url = host+'/api/v2/tenants/default_tenant/databases/default_database/collections'
        self.http = httpx.Client(trust_env=False, timeout=12)
        self.prepare()

    def prepare(self):
        for retry in range(45):
            try:
                r = self.http.post(self.url,json={'name':self.name,'get_or_create':True})
                r.raise_for_status()
                self.collection = self.url+'/'+r.json()['id']
                if self.count() != len(self.docs):
                    rows=list(self.docs.values())
                    payload=dict(ids=list(self.docs),documents=[i['summary'] for i in rows],
                          metadatas=[{k:v for k,v in i.items() if k!='summary'} for i in rows],
                          embeddings=[self.embed(i['section']+'. '+i['summary']) for i in rows])
                    self.http.post(self.collection+'/upsert',json=payload).raise_for_status()
                if self.count() != len(self.docs):
                    raise RuntimeError('Chroma collection size mismatch')
                return
            except httpx.HTTPError:
                if retry==44:
                    raise
                time.sleep(1)

    def count(self):
        return self.http.get(self.collection+'/count').raise_for_status().json()

    def embed(self,s):
        t=self.tok.encode(s)
        part=dict(input_ids=t.ids,attention_mask=t.attention_mask,token_type_ids=t.type_ids)
        feed={a.name:np.array([part[a.name]],dtype=np.int64) for a in self.encoder.get_inputs()}
        vec=self.encoder.run(None,feed)[0][0].mean(axis=0)
        return (vec/np.linalg.norm(vec)).astype('float32').tolist()

    def query(self,question,k=3,hybrid=True):
        body=dict(query_embeddings=[self.embed(question)],n_results=len(self.docs),include=['documents','distances','metadatas'])
        result=self.http.post(self.collection+'/query',json=body).raise_for_status().json()
        # Chroma default distance is squared L2. Unit vectors give cosine = 1 - d/2.
        rows=[dict(m,summary=txt,cosine=round(1-d/2,5)) for m,txt,d in
                zip(result['metadatas'][0],result['documents'][0],result['distances'][0])]

        if not hybrid:
            return rows[:k]
        sparse=dict(zip(self.docs,(self.index @ self.words.transform([question]).T).toarray().ravel()))
        for row in rows:
            row['relevance']=round(float(.70*row['cosine']+.30*sparse[row['code']]),5)
        return sorted(rows,key=lambda d:-d['relevance'])[:k]
