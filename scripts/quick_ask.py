import argparse
import os
import sys


# Ensure repo root is on sys.path so `app` can be imported when running as a script
CURRENT_DIR = os.path.dirname(__file__)
REPO_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


def main() -> int:
    from app.core.orchestrator import Orchestrator

    parser = argparse.ArgumentParser(description="Ask a question through the retrieval+generation pipeline")
    parser.add_argument("question", nargs="?", default="How to cope with grief?", help="User question")
    parser.add_argument("--persist-dir", dest="persist_dir", default=os.path.join("chroma", "quotes"))
    parser.add_argument("--collection", dest="collection_name", default="quotes")
    from app.config import SETTINGS  # local import after sys.path tweak
    parser.add_argument("--top-k", dest="top_k", type=int, default=SETTINGS.retrieval.top_k)
    parser.add_argument("--stream", dest="stream", action="store_true", help="Stream the response as it is generated")
    args = parser.parse_args()

    orc = Orchestrator(
        persist_dir=args.persist_dir,
        collection_name=args.collection_name,
        top_k=args.top_k,
    )

    if args.stream:
        for chunk in orc.stream_answer(args.question):
            print(chunk, end="", flush=True)
        print()
        return 0

    answer = orc.run_pipeline(args.question)
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


