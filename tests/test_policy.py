"""Offline checks of policy and investigation boundaries, without a Gemini request."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from backend import agent

class PolicyRouting(TestCase):
    def answer(self, text, codes=('A4',)):
        with patch.object(agent, 'hosted', return_value=({'answer': text, 'codes': list(codes)}, 'mock')) as f:
            response = agent.resolve('Can a buyer demand free extras?', [{'code':'A4', 'summary':'No extra demands.'}], True)
        f.assert_called_once()
        instruction, body = f.call_args.args
        self.assertEqual(instruction, agent.POLICY_INSTRUCTION)
        self.assertNotIn('ticket', instruction.lower())
        self.assertEqual(set(body), {'question','notes'})
        self.assertNotIn('ticket_id', response)
        self.assertEqual(response['draft'], '')
        return response

    def test_old_answer(self):
        first = 'No, buyers are prohibited from demanding goods or services that were not part of the original offer as a condition for completing a transaction.'
        result = self.answer(first+' If this occurs, you may open a review ticket.')
        self.assertEqual(result['answer'], first)
        self.assertEqual([d['code'] for d in result['citations']], ['A4'])
        self.assertEqual(result['policy_filter'], 'workflow_sentence_removed')

    def test_generalised_and_mixed_actions(self):
        clean = 'Buyers should not demand goods beyond the original offer.'
        self.assertEqual(self.answer(clean+' You can file a support ticket.')['answer'], clean)
        for text in ('Open a ticket.', 'Yes. Create a new case.', 'No, please file a ticket.',
                     'Open a ticket. '+clean, 'A ticket is already open.'):
            result = self.answer(text)
            self.assertEqual(result['citations'], [])
            self.assertEqual(result['citation_status'],'workflow_abstention')

    def test_clean_answer_and_citation_checks(self):
        text = 'Buyers should not demand goods outside the original offer.'
        self.assertEqual(self.answer(text)['answer'],text)
        for codes in ([], ['OTHER'], ['A4','OTHER']):
            response = self.answer(text, codes)
            self.assertFalse(response['citations'])
            self.assertNotEqual(response['answer'],text)

    def test_claim_has_separate_instructions(self):
        claim = SimpleNamespace(return_reason='Defective/Broken',model_dump=lambda:{'days_to_return':4})
        pred = dict(predicted_class='Legitimate',outside_sample_range=False)
        with patch.object(agent,'hosted',return_value=({'codes':['G2'],'answer':'Verify listing terms.'},'mock')) as f:
            result = agent.resolve('Investigate.',[{'code':'G2','summary':'Check terms.'}],True,claim,pred)
        instruction, data = f.call_args.args
        self.assertEqual(instruction,agent.CLAIM_INSTRUCTION)
        self.assertEqual(data['model_result'],pred)
        self.assertTrue(result['draft'])
        self.assertNotIn('policy_filter',result)
