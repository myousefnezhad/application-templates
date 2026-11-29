"""Interactive tutorial CLI. Run: python main.py"""
import json
import shlex
from pathlib import Path
import requests
from llm import VLLMClient
from session import SessionStore
from memory import MemoryStore
from artifacts import ArtifactStore
from tools import ToolRegistry
from agent import Agent


def approve(name, args):
    print('\nApprove tool:', name)
    print(json.dumps(args, indent=2, ensure_ascii=False))
    return input('Approve? [y/N] ').strip().lower() == 'y'


def main():
    data = Path(__file__).resolve().parent / 'data'
    client = VLLMClient()
    sessions = SessionStore(data / 'sessions.db')
    memory = MemoryStore(data / 'memory.db')
    artifacts = ArtifactStore(data / 'artifacts.db')
    registry = ToolRegistry(memory, artifacts, approve)
    agent = Agent(client, sessions, registry)
    print('Model:', client.model, '\nSession:', agent.session_id)
    print('/help for commands')
    try:
        while True:
            try:
                prompt = input('\nUser: ').strip()
                if not prompt: continue
                if prompt == '/exit': break
                if prompt == '/help':
                    print('/new | /sessions | /resume ID | /history | /memory | /artifacts | /export ID PATH [VERSION] | /models | /exit')
                elif prompt == '/new':
                    agent = Agent(client, sessions, registry)
                    print('Session:', agent.session_id)
                elif prompt == '/sessions': print(json.dumps(sessions.list(), indent=2))
                elif prompt.startswith('/resume '):
                    agent = Agent(client, sessions, registry, prompt.split(maxsplit=1)[1])
                    print('Resumed:', agent.session_id)
                elif prompt == '/history': print(json.dumps(agent.messages, indent=2, ensure_ascii=False))
                elif prompt == '/memory': print(json.dumps(memory.search(limit=50), indent=2))
                elif prompt == '/artifacts': print(json.dumps(artifacts.list(), indent=2))
                elif prompt == '/models': print(json.dumps(client.models(), indent=2))
                elif prompt.startswith('/export '):
                    parts = shlex.split(prompt)
                    if len(parts) not in (3, 4): raise ValueError('Usage: /export ID PATH [VERSION]')
                    print('Exported:', artifacts.export(parts[1], parts[2], int(parts[3]) if len(parts)==4 else None))
                elif prompt.startswith('/'): print('Unknown command; use /help')
                else: print('\nAgent:', agent.chat(prompt))
            except requests.RequestException as e:
                print('HTTP error:', e)
                if e.response is not None: print(e.response.text)
            except Exception as e:
                print('Error:', e)
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        client.close(); sessions.close(); memory.close(); artifacts.close()


if __name__ == '__main__':
    main()
