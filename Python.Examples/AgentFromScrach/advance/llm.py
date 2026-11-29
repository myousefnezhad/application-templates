"""Plain HTTP client for vLLM's OpenAI-compatible API."""
import os
import requests
from dotenv import load_dotenv


class VLLMClient:
    def __init__(self):
        load_dotenv()
        self.url = os.environ['VLLM_URL'].rstrip('/')
        self.model = os.environ['VLLM_MODEL']
        self.max_tokens = int(os.getenv('VLLM_MAX_TOKENS', '4096'))
        self.http = requests.Session()
        self.http.headers.update({'Authorization': 'Bearer ' + os.environ['VLLM_KEY']})

    def models(self):
        r = self.http.get(self.url + '/models', timeout=30)
        r.raise_for_status()
        return r.json()

    def infer(self, messages, tools):
        payload = {'model': self.model, 'messages': messages, 'stream': False,
                   'max_tokens': self.max_tokens}
        if tools:
            payload.update(tools=tools, tool_choice='auto')
        r = self.http.post(self.url + '/chat/completions', json=payload, timeout=(10, 300))
        r.raise_for_status()
        return r.json()['choices'][0]

    def close(self):
        self.http.close()
