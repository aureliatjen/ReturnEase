"""ReturnEase API. All endpoints are intended for a local coursework demonstration."""
from pathlib import Path
import os, uuid
from datetime import datetime,timezone
from typing import Literal
from dotenv import load_dotenv
import httpx
from fastapi import FastAPI, HTTPException, Response, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel,ConfigDict,Field,field_validator
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from .scoring import assess,meta
from .retrieval import Search
from . import agent as tools
from .case_pdf import render
from .draft_controls import present_ticket, DRAFT_VERSION

load_dotenv()
app=FastAPI(title='ReturnEase',version='2.0',description='Classify a new claim, check policy evidence and open a review ticket. Use synthetic data only.')
search=Search()
client=MongoClient(os.getenv('MONGO_URI','mongodb://127.0.0.1:27017'),serverSelectionTimeoutMS=3500,connect=False)
cases=client.refunddesk.cases

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False,str_strip_whitespace=True)

class Claim(Strict):
    refund_amount_requested_usd:float=Field(gt=0,le=100000,examples=[348.27])
    days_to_return:int=Field(ge=0,le=3650,description='Days from order to claim. Not time since delivery.',examples=[4])
    previous_dispute_count:int=Field(ge=0,le=1000,examples=[3])
    photo_evidence_provided:Literal[0,1]=Field(examples=[1])
    discount_used:Literal[0,1]=Field(examples=[0])
    address_change_before_delivery:Literal[0,1]=Field(examples=[0])
    product_category:str=Field(examples=['Electronics'])
    return_reason:str=Field(examples=['Defective/Broken'])
    @field_validator('product_category','return_reason')
    @classmethod
    def known(cls,v,info):
        if v not in meta['categories'][info.field_name]:
            raise ValueError('See /meta for allowed category and reason values.')
        return v

class Question(Strict):
    question:str=Field(min_length=3,max_length=650,examples=['Who pays return postage on defective goods?'])
    mode:Literal['auto','hosted','local']='auto'

class Request(Question):
    claim:Claim|None=None
    save:bool=False

class Update(Strict):
    status:Literal['Pending human review','Awaiting evidence','Closed']

def live(mode):
    if mode=='hosted' and not tools.configured():
        raise HTTPException(503,'Set GOOGLE_API_KEY and GEMINI_MODEL to enable hosted mode.')
    return mode=='hosted' or (mode=='auto' and tools.configured())

@app.exception_handler(PyMongoError)
async def database_error(request,exc):
    return JSONResponse(status_code=503,content={'detail':'MongoDB unavailable. Check history before retrying a save.'})

@app.exception_handler(httpx.HTTPError)
async def vector_error(request,exc):
    return JSONResponse(status_code=503,content={'detail':'Chroma unavailable. Restart the vector service and retry.'})

@app.get('/')
def home():
    return {'service':'ReturnEase','version':'2.0','docs':'/docs'}

@app.get('/health')
def health():
    client.admin.command('ping')
    return {'mongo':'ok','chroma_passages':search.count(),'gemini_configured':tools.configured(),'draft_guard':DRAFT_VERSION}

@app.get('/meta')
def metadata():
    return {**meta,'hosted_configured':tools.configured()}

@app.post('/predict',tags=['Scoring'])
def predict(c:Claim):
    """Run the fitted pipeline and explain the strongest class in eight raw fields."""
    return assess(c.model_dump())

@app.post('/retrieve',tags=['Policies'])
def retrieve(q:Question):
    """Return three ranked passages from the persistent Chroma collection."""
    return search.query(q.question)

@app.post('/ask',tags=['Policies'])
def ask(q:Question):
    """Hosted grounded answer, or clearly labelled local extract when unconfigured."""
    return tools.resolve(q.question,search.query(q.question),live(q.mode))

def save_ticket(req,result):
    ticket='RF-'+uuid.uuid4().hex[:12].upper()
    cases.insert_one({'_id':ticket,'created':datetime.now(timezone.utc).isoformat(),
                      'request':req.model_dump(),'response':result,'status':'Pending human review'})
    return ticket

@app.post('/agent',tags=['Investigations'])
def agent(req:Request):
    """Choose tools for a new request. A database write requires save=true and a validated claim."""
    if req.save and not req.claim:
        raise HTTPException(422,'Provide claim details before creating a case.')
    hosted=live(req.mode)
    plan,query,planner=tools.plan(req,hosted)
    result=dict(tools=[],planner=planner,answer='Please provide the missing claim details or clarify your question.',
                engine=planner,citations=[],draft='')
    if not plan:
        return result
    # Both the score and policy evidence are required before a ticket write.
    docs=[]
    for tool in plan:
        if tool=='predict_api':
            result['prediction']=tools.prediction_tool(req.claim)
            result['internal_action']=tools.route(result['prediction'],req.claim)
            result['human_review']=True
            result['answer']='See the score and its contributing factors. Verify the evidence before acting.'
        elif tool=='policy_search':
            docs=tools.retrieve(search,query,req.claim if 'predict_api' in plan else None)
        else:
            continue
        result['tools'].append(tool)
    if docs:
        result.update(tools.resolve(req.question,docs,hosted,req.claim if 'prediction' in result else None,result.get('prediction')))
        result['tools'].append('hosted_answer' if hosted else 'local_extract')
    if result.get('draft'):
        result['tools'].append('review_template')
    if 'create_case' in plan and req.save:
        result['tools'].append('create_case')
        result['ticket_id']=save_ticket(req,result)
    return result

@app.get('/advisories',tags=['Cases'])
def advisories():
    return [present_ticket(row) for row in cases.find().sort('created',-1).limit(25)]

@app.get('/case-search', tags=['Cases'])
def search_cases(
    ticket_id: str = Query('', max_length=15, pattern=r'^(?:[Rr][Ff]-)?[a-fA-F0-9]{0,12}$'),
    status: Literal['Pending human review','Awaiting evidence','Closed'] | None = None,
    page: int = Query(1, ge=1),
):
    """Search all tickets by full ID or hexadecimal fragment. Counts cover all matching IDs."""
    fragment = ticket_id.upper().removeprefix('RF-')
    # Only literal hex digits pass input validation. Search after the RF- prefix.
    match = {'_id': {'$regex': '^RF-[0-9A-F]*' + fragment}} if fragment else {}
    groups = cases.aggregate([{'$match': match},
                              {'$group': {'_id': '$status', 'n': {'$sum': 1}}}])
    counts = {row['_id']: row['n'] for row in groups}
    total = counts.get(status,0) if status else sum(counts.values())
    if status:
        match['status'] = status
    size = 10
    pages = max(1, (total+size-1)//size)
    page = min(page, pages)
    rows = cases.find(match).sort([('created',-1),('_id',-1)]).skip((page-1)*size).limit(size)
    return dict(rows=[present_ticket(row) for row in rows], counts=counts, total=total,
                page=page, pages=pages, size=size, query=ticket_id.upper(), status=status or '')

@app.post('/case-status',tags=['Cases'])
def status(change:Update,ticket_id:str):
    match=cases.update_one({'_id':ticket_id},{'$set':{'status':change.status,'updated':datetime.now(timezone.utc).isoformat()}})
    if not match.matched_count:
        raise HTTPException(404,'Ticket not found')
    return advisories()

@app.get('/cases/{ticket_id}/report',tags=['Cases'])
def report(ticket_id:str):
    row=cases.find_one({'_id':ticket_id})
    if not row:
        raise HTTPException(404,'Ticket not found')
    return Response(content=render(present_ticket(row)),media_type='application/pdf',
        headers={'Content-Disposition':f'attachment; filename="{row["_id"]}.pdf"'})
