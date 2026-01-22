# backend/llm.py
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

API_TOKEN = os.getenv("OPENAI_API_KEY")

if not API_TOKEN:
    raise RuntimeError("OPENAI_API_KEY not found in .env")

# OpenAI client
client = OpenAI(api_key=API_TOKEN)

# Use OpenAI nano model
MODEL = "gpt-4o-mini"   # (fast, cheap, perfect for RAG)

def ask_llm(prompt: str, max_tokens: int = 200) -> str:
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You are a precise document analyst. Use ONLY the provided context. Do NOT hallucinate."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=0.3,
            top_p=0.9
        )
        return response.choices[0].message.content.strip()


    except Exception as e:
        return f"[LLM Failed: {str(e)}]"
