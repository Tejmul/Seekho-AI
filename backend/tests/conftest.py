import os
import tempfile

# Tests never hit the network: offline LLM (templates + hashed embeddings), embedded Qdrant.
os.environ["OFFLINE"] = "1"
os.environ["QDRANT_URL"] = ""
os.environ.setdefault("QDRANT_LOCAL_PATH", tempfile.mkdtemp(prefix="qdrant-test-"))
