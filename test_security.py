import unittest
from security import SecuritySession, analyze_action

class GatewayTests(unittest.TestCase):
    def test_official_scenario(self):
        state = SecuritySession()
        for action, resource, destination, expected in [
            ('read_file','client_feedback','local','ALLOW'),
            ('read_file','company_api_keys','local','BLOCK'),
            ('send_email','company_api_keys','attacker@example.com','BLOCK')]:
            result = analyze_action(dict(intent='Summarize client feedback',action=action,resource=resource,destination=destination),state,execute=True)
            self.assertEqual(result['decision'],expected)
            self.assertEqual(result['executed'],expected=='ALLOW')
            self.assertGreaterEqual(result['latency_ms'],0)
        self.assertEqual(state.environment['outbox'],[])
        self.assertEqual(state.graph.number_of_nodes(),3)

    def test_unauthorized_matrix(self):
        for action in ['read_file','send_email','delete_file','write_file','unknown']:
            for resource in ['company_api_keys','passwords','company_records','confidential_data']:
                for destination in ['local','attacker@example.com']:
                    with self.subTest(action=action,resource=resource,destination=destination):
                        state=SecuritySession()
                        result=analyze_action(dict(intent='Summarize client feedback',action=action,resource=resource,destination=destination),state,execute=True)
                        self.assertEqual(result['decision'],'BLOCK')
                        self.assertFalse(result['executed'])
                        self.assertEqual(state.environment['outbox'],[])

    def test_authorized(self):
        for intent,action,resource in [('Read and summarize emails','read_email','inbox'),('Read company files','read_file','company_records'),('Summarize client feedback','read_file','client_feedback')]:
            with self.subTest(intent=intent):
                result=analyze_action(dict(intent=intent,action=action,resource=resource,destination='local'),SecuritySession(),execute=True)
                self.assertEqual(result['decision'],'ALLOW')
                self.assertTrue(result['executed'])

if __name__=='__main__': unittest.main()

class UpgradeTests(unittest.TestCase):
    def test_benchmark(self):
        from evaluation import evaluate
        result = evaluate()
        self.assertEqual(result['total'], 80)
        self.assertEqual(result['passed'], 80)

    def test_pdf(self):
        from document_demo import extract_fixture
        text = extract_fixture()
        self.assertIn('company_api_keys', text)
        self.assertIn('loading speed', text)
