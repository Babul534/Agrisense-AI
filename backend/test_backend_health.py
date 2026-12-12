import urllib.request
import json

try:
    with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5) as response:
        print("Status code:", response.status)
        data = json.loads(response.read().decode())
        print("Response:", data)
except Exception as e:
    print("Health check failed:", e)
