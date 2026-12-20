"""Run the EikoFilms MCP server over stdio: `uv run python -m app.mcp_server`.

The MCP client starts this process and talks JSON-RPC over stdin/stdout, so nothing else may
print to stdout: logs go to stderr.
"""

import logging
import sys

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.embeddings import FastEmbedEmbedder
from app.mcp_server.server import build_server


def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    settings = get_settings()
    if not settings.mcp_user_email:
        sys.exit("Set MCP_USER_EMAIL to the EikoFilms account the MCP server acts as.")
    embedder = FastEmbedEmbedder(settings.embedding_model, cache_dir=settings.embedding_cache_dir)
    build_server(SessionLocal, embedder, settings.mcp_user_email).run("stdio")


if __name__ == "__main__":
    main()
