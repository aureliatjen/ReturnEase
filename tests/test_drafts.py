"""Offline regression checks. Run with python -m unittest discover -s tests -v."""
from types import SimpleNamespace
from unittest.mock import patch
from unittest import TestCase
from backend import agent
from backend.draft_controls import buyer_draft, present_ticket

class DraftControls(TestCase):
    def setUp(self):
        self.docs=[dict(code='G2',summary='Check eligibility for covered defects.',cosine=.91)]
        self.claim=SimpleNamespace(return_reason='Defective/Broken',model_dump=lambda:{})
        self.pred=dict(predicted_class='Fraudulent Return',outside_sample_range=False)
        self.bad='I have approved your return request and a prepaid shipping label has been provided.'
        self.reply={'answer':'Verify the defect and check eligibility.','codes':['G2'],'draft':self.bad}

    def run_model(self, **changes):
        with patch.object(agent,'hosted',return_value=({**self.reply,**changes},'mock')):
            return agent.resolve('Investigate this return.',self.docs,True,self.claim,self.pred)

    def test_original_failure(self):
        r=self.run_model()
        self.assertEqual(r['draft'],buyer_draft('Defective/Broken','Pending human review'))
        self.assertIn('need to review',r['draft'])
        self.assertNotIn('approved',r['draft'])
        self.assertNotIn('label',r['draft'])
        self.assertEqual(r['answer'],self.reply['answer'])
        self.assertEqual(r['citations'],self.docs)

    def test_draft_does_not_copy_any_generated_text(self):
        for text in ['Your money is on its way.', 'Your account is suspicious.', 'Request rejected.', 'Your refund is 99% certain.', None]:
            self.assertEqual(self.run_model(draft=text)['draft'],self.run_model()['draft'])

    def test_unknown_source_abstains(self):
        r=self.run_model(codes=['G999'])
        self.assertEqual((r['citations'],r['draft']),([],''))

    def test_internal_unsupported_action(self):
        self.assertNotIn(self.bad,self.run_model(answer=self.bad)['answer'])

    def test_policy_question_no_draft(self):
        with patch.object(agent,'hosted',return_value=(self.reply,'mock')):
            self.assertEqual(agent.resolve('Policy?',self.docs,True)['draft'],'')

    def test_legacy_ticket_and_status(self):
        row={'status':'Pending human review','response':dict(draft=self.bad,citations=self.docs,answer=self.bad),
             'request':{'claim':{'return_reason':'Defective/Broken'}}}
        r=present_ticket(row)['response']
        self.assertNotIn(self.bad,str(r))
        self.assertEqual(row['response']['draft'],self.bad)
        waiting=present_ticket(dict(row,status='Awaiting evidence'))['response']
        self.assertIn('describe the fault',waiting['draft'])
        for status in ('Closed','Unknown',None):
            self.assertFalse(present_ticket(dict(row,status=status))['response']['draft'])

    def test_local_mode(self):
        r=agent.resolve('Investigate the return',self.docs,False,self.claim,self.pred)
        self.assertEqual(r['draft'],self.run_model()['draft'])
