import os
import sys
from dotenv import load_dotenv

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

api_key = os.environ.get("GROQ_API_KEY")
print("GROQ_API_KEY present:", bool(api_key))

models_to_test = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "allam-2-7b",
]

for m in models_to_test:
    try:
        llm = ChatGroq(model=m, api_key=api_key, max_tokens=100)
        res = llm.invoke([
            SystemMessage(content="Translate into Hindi:"),
            HumanMessage(content="Irrigate the field today.")
        ])
        print(f"Model '{m}' -> SUCCESS: {res.content}")
        break
    except Exception as e:
        print(f"Model '{m}' -> FAILED: {e}")
