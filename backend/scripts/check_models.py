"""List the Gemini models this key can use and smoke-test generation + embeddings.
Run: python -m scripts.check_models"""
from google import genai
from google.genai import types

from app import config

client = genai.Client(api_key=config.GEMINI_API_KEY)
names = [m.name for m in client.models.list()]
print("flash models:", sorted(n for n in names if "flash" in n and "image" not in n and "tts" not in n and "audio" not in n)[-12:])
print("embedding models:", sorted(n for n in names if "embed" in n))
r = client.models.generate_content(model=config.GEMINI_MODEL, contents="Reply with the single word: ok")
print(f"generate with {config.GEMINI_MODEL!r}:", (r.text or "").strip()[:40])
e = client.models.embed_content(model=config.GEMINI_EMBED_MODEL, contents=["test"],
                                config=types.EmbedContentConfig(output_dimensionality=config.EMBED_DIM))
print(f"embed with {config.GEMINI_EMBED_MODEL!r}: dim", len(e.embeddings[0].values))
