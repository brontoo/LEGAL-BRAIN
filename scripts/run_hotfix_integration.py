"""Local fixture runner: real database/HTTP/graph, no E5 loading or external models."""
import os
import sys
import types
import unittest
from pathlib import Path

socket = Path(os.environ["PHASE3B_TEST_SOCKET"]).resolve()
if socket.parent != Path("/tmp") or not socket.name.startswith("legal-phase3b-"):
    raise RuntimeError("Disposable fixture required")
if not (socket / ".s.PGSQL.55439").is_socket():
    raise RuntimeError("Private test socket required")

# Avoid installing/loading a multi-GB embedding stack for lexical integration.
# Any accidental E5 invocation is a hard failure, never a synthetic embedding.
class DisabledEmbedder:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("E5 is disabled in hotfix qualification")

module = types.ModuleType("sentence_transformers")
module.SentenceTransformer = DisabledEmbedder
sys.modules["sentence_transformers"] = module
suite = unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
