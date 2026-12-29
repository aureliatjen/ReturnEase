"""Mock the provider boundary to test controls independently of LLM quality."""
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from backend import agent
from fastapi import HTTPException

class Guardrails(unittest.TestCase):
    def setUp(self):
        self.req=SimpleNamespace(question='Assess this claim',save=False,claim=SimpleNamespace(return_reason='Defective/Broken',model_dump=lambda:{}))
        self.docs=[dict(code='G2',summary='Covered defects are returnable.')]
    @patch('backend.agent.hosted',return_value=({'tools':['predict_api','create_case']},'mock'))
    def test_no_consent(self,m):
        self.assertEqual(agent.plan(self.req,True)[0],['predict_api'])
    @patch('backend.agent.hosted',return_value=({'tools':['shell']},'mock'))
    def test_unknown(self,m):
        with self.assertRaises(HTTPException):agent.plan(self.req,True)
    @patch('backend.agent.hosted',return_value=({'codes':['P404'],'answer':'Made up'},'mock'))
    def test_unknown_code(self,m):
        r=agent.resolve('Question',self.docs,True)
        self.assertEqual(r['citations'],[])
        self.assertNotIn('Made up',r['answer'])
    @patch('backend.agent.hosted',return_value=({'codes':['G2'],'answer':'Check the defect','draft':'You are a fraud'},'mock'))
    def test_private_label(self,m):
        r=agent.resolve('Question',self.docs,True,self.req.claim)
        self.assertFalse(r['draft'])
        self.assertEqual(r['citations'],self.docs)
    @patch('backend.agent.hosted',return_value=({'tools':['create_case']},'mock'))
    def test_write_requires_both_reads(self,m):
        self.req.save=True
        self.assertEqual(agent.plan(self.req,True)[0],['predict_api','policy_search','create_case'])
if __name__=='__main__':unittest.main()
