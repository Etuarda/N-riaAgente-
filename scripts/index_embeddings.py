"""Compatibility entry point: use prepared local E5 artifacts, never API embeddings."""

from app.semantic import build_pg_index

if __name__ == "__main__":
    print(build_pg_index())
