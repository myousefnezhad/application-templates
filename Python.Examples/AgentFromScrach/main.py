import os
import json
import requests
import platform
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

VLLM_KEY = os.environ["VLLM_KEY"]
VLLM_MODEL = os.environ["VLLM_MODEL"]
VLLM_URL = os.environ["VLLM_URL"].rstrip("/")

# ==================================================
# 1. Tool implementations
# ==================================================

def get_current_time():
    return {
        "time": datetime.now().astimezone().isoformat()
    }


def calculate(a, b, operation):

    operations = {
        "add": lambda: a + b,
        "subtract": lambda: a - b,
        "multiply": lambda: a * b,
        "divide": lambda: a / b,
    }

    if operation not in operations:
        raise ValueError("Unsupported operation")

    return {
        "result": operations[operation]()
    }


def get_system_info():
    return {
        "os": platform.system(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
    }


# ==================================================
# 2. Tool registry
# ==================================================

TOOL_REGISTRY = {
    "get_current_time": get_current_time,
    "calculate": calculate,
    "get_system_info": get_system_info,
}


# ==================================================
# 3. Tool definitions for the LLM
# ==================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Get the current local date and time.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "Perform a mathematical operation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "a": {
                        "type": "number",
                        "description": "First number",
                    },
                    "b": {
                        "type": "number",
                        "description": "Second number",
                    },
                    "operation": {
                        "type": "string",
                        "enum": [
                            "add",
                            "subtract",
                            "multiply",
                            "divide",
                        ],
                    },
                },
                "required": ["a", "b", "operation"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_info",
            "description": "Get information about the agent host.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]


# ==================================================
# 4. Agent implementation
# ==================================================

class Agent:

    def __init__(self, max_iterations=10):
        self.max_iterations = max_iterations
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {VLLM_KEY}",
            "Content-Type": "application/json",
        })
        self.reset()

    def reset(self):
        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are an intelligent AI agent. "
                    "Use available tools when appropriate. "
                    "Do not invent tool results. "
                    "Provide a final answer after completing "
                    "all necessary tool calls."
                ),
            }
        ]
    # ----------------------------------------------
    # Call the LLM
    # ----------------------------------------------

    def inference(self):
        response = self.session.post(
            f"{VLLM_URL}/chat/completions",
            json={
                "model": VLLM_MODEL,
                "messages": self.messages,
                "tools": TOOLS,
                "tool_choice": "auto",
                "temperature": 0.2,
                "max_tokens": 4096,
                "stream": False,
            },
            timeout=300,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]

    # ----------------------------------------------
    # Execute a tool
    # ----------------------------------------------

    def execute_tool(self, tool_call):
        name = tool_call["function"]["name"]
        try:
            if name not in TOOL_REGISTRY:
                raise ValueError(f"Unknown tool: {name}")
            arguments = json.loads(
                tool_call["function"]["arguments"]
            )
            if not isinstance(arguments, dict):
                raise ValueError("Arguments must be an object")
            print(f"\n[Tool Call] {name}({arguments})")
            result = TOOL_REGISTRY[name](**arguments)
        except Exception as e:
            result = {
                "error": str(e)
            }
        print(f"[Tool Result] {result}")
        return {
            "role": "tool",
            "tool_call_id": tool_call["id"],
            "content": json.dumps(result),
        }

    # ----------------------------------------------
    # Internal agent loop
    # ----------------------------------------------

    def chat(self, prompt):
        checkpoint = len(self.messages)
        self.messages.append({
            "role": "user",
            "content": prompt,
        })
        try:
            for iteration in range(self.max_iterations):
                print(f"\n[Iteration {iteration + 1}]")
                message = self.inference()
                assistant_message = {
                    "role": "assistant",
                    "content": message.get("content"),
                }
                tool_calls = message.get("tool_calls") or []
                if tool_calls:
                    assistant_message["tool_calls"] = tool_calls
                self.messages.append(assistant_message)
                # No tools: return final answer
                if not tool_calls:
                    return message.get("content") or ""
                # Execute every requested tool
                for tool_call in tool_calls:
                    result = self.execute_tool(tool_call)
                    self.messages.append(result)
                # Continue inference with tool results
            raise RuntimeError(
                "Maximum agent iterations reached."
            )
        except Exception:
            self.messages = self.messages[:checkpoint]
            raise

    # ----------------------------------------------
    # External conversation loop
    # ----------------------------------------------

    def run(self):
        print(f"Agent: {VLLM_MODEL}")
        print(f"Tools: {list(TOOL_REGISTRY.keys())}")
        print("Commands: exit, clear, history")
        while True:
            try:
                prompt = input("\nUser: ").strip()
                if not prompt:
                    continue
                if prompt.lower() == "exit":
                    break
                if prompt.lower() == "clear":
                    self.reset()
                    print("Memory cleared.")
                    continue
                if prompt.lower() == "history":
                    print(json.dumps(self.messages, indent=2))
                    continue
                answer = self.chat(prompt)
                print(f"\nAgent: {answer}")
            except (KeyboardInterrupt, EOFError):
                break
            except requests.exceptions.RequestException as e:
                print(f"HTTP Error: {e}")
                if e.response is not None:
                    print(e.response.text)
            except Exception as e:
                print(f"Agent Error: {e}")
        self.session.close()
        print("\nAgent terminated.")
if __name__ == "__main__":
    agent = Agent(max_iterations=10)
    agent.run()
