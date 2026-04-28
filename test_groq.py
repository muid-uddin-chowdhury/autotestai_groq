"""
test_groq.py - Test your Groq connection before running AutoTestAI.
Run: python test_groq.py
"""

import os
from groq import Groq

api_key = os.environ.get("GROQ_API_KEY", "")
print(f"Key found : {'YES' if api_key else 'NO - set $env:GROQ_API_KEY first!'}")
if api_key:
    print(f"Key starts: {api_key[:10]}...")

if not api_key:
    print("\nGet a FREE key at: https://console.groq.com")
    print("Then run: $env:GROQ_API_KEY = 'your-key-here'")
    exit(1)

client = Groq(api_key=api_key)
response = client.chat.completions.create(
    model="llama-3.3-70b-versatile",
    messages=[{"role": "user", "content": "Say hello in exactly three words."}],
    max_tokens=20,
)
print(f"\nGroq response: {response.choices[0].message.content}")
print("\nConnection OK - you are ready to run AutoTestAI!")
