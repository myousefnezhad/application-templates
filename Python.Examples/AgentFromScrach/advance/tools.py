"""Tool schemas describe functions to the model; registry executes them locally."""
import json
from datetime import datetime
from jsonschema import validate


def define(name, description, properties, required=()):
    return {'type': 'function', 'function': {'name': name, 'description': description,
        'parameters': {'type': 'object', 'properties': properties,
                       'required': list(required), 'additionalProperties': False}}}


STRING = {'type': 'string'}
TOOLS = [
    define('get_time', 'Get the current local time.', {}),
    define('calculate', 'Perform arithmetic.', {
        'a': {'type': 'number'}, 'b': {'type': 'number'},
        'operation': {'enum': ['add', 'subtract', 'multiply', 'divide']}},
        ['a', 'b', 'operation']),
    define('save_memory', 'Remember a durable fact with user approval. Never store secrets.',
        {'content': STRING, 'kind': {'enum': ['semantic', 'episodic', 'procedural']}}, ['content']),
    define('search_memory', 'Find memories by keyword; empty query lists recent memories.',
        {'query': STRING}),
    define('delete_memory', 'Forget a stored memory by ID with approval.',
        {'memory_id': STRING}, ['memory_id']),
    define('save_artifact', 'Create a text file or new version of an existing artifact. Use full content.',
        {'name': STRING, 'content': STRING, 'artifact_id': {'type': ['string', 'null']},
         'mime_type': STRING}, ['name', 'content']),
    define('load_artifact', 'Read a saved artifact. Omit version for latest.',
        {'artifact_id': STRING, 'version': {'type': ['integer', 'null'], 'minimum': 1}}, ['artifact_id']),
    define('list_artifacts', 'List artifact identifiers and versions.', {}),
]


def calculate(a, b, operation):
    if operation == 'add': result = a + b
    elif operation == 'subtract': result = a - b
    elif operation == 'multiply': result = a * b
    elif operation == 'divide': result = a / b
    else: raise ValueError('Unknown operation')
    return {'result': result}


class ToolRegistry:
    def __init__(self, memory, artifacts, approve):
        self.approve = approve
        self.functions = {
            'get_time': lambda: {'time': datetime.now().astimezone().isoformat()},
            'calculate': calculate,
            'save_memory': memory.save, 'search_memory': memory.search,
            'delete_memory': memory.delete, 'save_artifact': artifacts.save,
            'load_artifact': artifacts.load, 'list_artifacts': artifacts.list,
        }
        self.schemas = {t['function']['name']: t['function']['parameters'] for t in TOOLS}

    def execute(self, call):
        name = call['function']['name']
        try:
            if name not in self.functions:
                raise ValueError('Unknown tool')
            args = call['function']['arguments']
            if isinstance(args, str):
                args = json.loads(args)
            validate(args, self.schemas[name])
            if name in {'save_memory', 'delete_memory', 'save_artifact'}:
                if not self.approve(name, args):
                    raise PermissionError('User denied the operation')
            result = self.functions[name](**args)
        except Exception as e:
            result = {'error': str(e)}
        return {'role': 'tool', 'tool_call_id': call['id'],
                'content': json.dumps(result, ensure_ascii=False)}
