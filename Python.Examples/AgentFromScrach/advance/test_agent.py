"""Local tests with a fake model, no network or API key required."""
import tempfile
import unittest
from pathlib import Path
from memory import MemoryStore
from artifacts import ArtifactStore
from session import SessionStore
from tools import ToolRegistry
from agent import Agent


class FakeModel:
    def infer(self, messages, tools):
        if messages[-1]['role'] == 'tool':
            assert '42' in messages[-1]['content']
            return {'finish_reason': 'stop', 'message': {'role': 'assistant', 'content': '42'}}
        return {'finish_reason': 'tool_calls', 'message': {'role': 'assistant', 'content': None,
            'tool_calls': [{'id': 'call_1', 'type': 'function', 'function': {
                'name': 'calculate', 'arguments': '{"a":6,"b":7,"operation":"multiply"}'}}]}}


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.memory = MemoryStore(root/'m.db')
        self.artifacts = ArtifactStore(root/'a.db')
        self.sessions = SessionStore(root/'s.db')

    def tearDown(self):
        self.memory.close(); self.artifacts.close(); self.sessions.close(); self.tmp.cleanup()

    def test_memory(self):
        mid = self.memory.save('Prefers Rust')['memory_id']
        self.assertEqual(self.memory.search('rust')[0]['id'], mid)
        self.assertTrue(self.memory.delete(mid)['deleted'])
        self.assertEqual(self.memory.search(), [])

    def test_artifact(self):
        aid = self.artifacts.save('hello.txt', 'one')['artifact_id']
        self.assertEqual(self.artifacts.save('hello.txt', 'two', aid)['version'], 2)
        self.assertEqual(self.artifacts.load(aid, 1)['content'], 'one')
        self.assertEqual(self.artifacts.load(aid)['content'], 'two')
        dest = Path(self.tmp.name)/'hello.txt'
        self.artifacts.export(aid, dest)
        self.assertEqual(dest.read_text(), 'two')
        with self.assertRaises(FileExistsError): self.artifacts.export(aid, dest)

    def test_loop_and_resume(self):
        registry = ToolRegistry(self.memory, self.artifacts, lambda n,a: True)
        agent = Agent(FakeModel(), self.sessions, registry)
        self.assertEqual(agent.chat('6 times 7'), '42')
        resumed = Agent(FakeModel(), self.sessions, registry, agent.session_id)
        self.assertEqual(len(resumed.messages), 4)
        self.assertEqual(resumed.messages[2]['tool_call_id'], 'call_1')

    def test_denied_write(self):
        registry = ToolRegistry(self.memory, self.artifacts, lambda n,a: False)
        result = registry.execute({'id':'x','function':{'name':'save_memory','arguments':'{"content":"test"}'}})
        self.assertIn('denied', result['content'])
        self.assertEqual(self.memory.search(), [])

    def test_invalid_arguments(self):
        registry = ToolRegistry(self.memory, self.artifacts, lambda n,a: True)
        result = registry.execute({'id':'x','function':{'name':'calculate','arguments':'{"a":"bad"}'}})
        self.assertIn('error', result['content'])


if __name__ == '__main__': unittest.main()
