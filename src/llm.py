"""The only file that talks to the LLM (Groq API, free tier).

Needs the API key in the environment variable GROQ_API_KEY.
"""
from groq import Groq

MODEL = "openai/gpt-oss-120b"

_client = None


def call_llm(system, user, max_tokens=2000):
    """Send one question to the model and return its text reply."""
    global _client
    if _client is None:
        _client = Groq()                         # reads GROQ_API_KEY
    response = _client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0,        # same question -> same answer (fair, repeatable comparison)
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content.strip()