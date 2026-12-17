import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")          # backend/.env
load_dotenv(ROOT.parent / ".env")   # project-root .env (does not override values already set)

GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or os.getenv("Gemini") or os.getenv("GEMINI") or "").strip().strip('"\'')
# Newest Flash model available to the key as of Dec 2026 (verified with scripts.check_models);
# override with GEMINI_MODEL in .env.
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"
# Two model tiers, each with a fallback chain (Gemini models get overloaded: 503/504).
#   smart: one-off, accuracy matters (read the photo, explain the mistake)
#   fast:  every chat turn, latency matters (write a 3-sentence reply, grade an explanation)
def _chain(primary: str, env: str, default: str) -> list[str]:
    rest = [m.strip() for m in os.getenv(env, default).split(",") if m.strip()]
    return list(dict.fromkeys([primary] + rest))


MODEL_CHAINS = {
    "smart": _chain(GEMINI_MODEL, "GEMINI_FALLBACK_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.6-flash"),
    "fast": _chain(os.getenv("GEMINI_FAST_MODEL") or "gemini-3.5-flash-lite", "GEMINI_FAST_FALLBACK_MODELS",
                   "gemini-3.1-flash-lite,gemini-3.6-flash"),
}
GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-2")
EMBED_DIM = int(os.getenv("EMBED_DIM", "768"))

QDRANT_URL = os.getenv("QDRANT_URL", "").strip()  # empty => embedded local Qdrant (dev/tests)
QDRANT_API_KEY = (os.getenv("QDRANT_API_KEY") or os.getenv("qdrant") or "").strip() or None
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "tutor_kb")
QDRANT_LOCAL_PATH = os.getenv("QDRANT_LOCAL_PATH", str(ROOT / ".qdrant"))

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

# Offline mode: no key => deterministic templates + hashed embeddings. Lets the whole app
# (and the eval harness) run without network, and is the graceful-degradation path in prod.
OFFLINE = os.getenv("OFFLINE", "").lower() in {"1", "true", "yes"} or not GEMINI_API_KEY

DATA_DIR = ROOT / "data"
