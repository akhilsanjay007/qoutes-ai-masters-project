import argparse
import os
import sys
from typing import List

# Ensure repo root is on sys.path so `app` can be imported when running as a script
CURRENT_DIR = os.path.dirname(__file__)
REPO_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.retriever import retrieve_texts


DEFAULT_PROMPTS: List[str] = [
    "How to cope with grief",
    "How to find hope",
    "How to overcome fear",
    "Reflections on love and suffering",
    "How to persevere through hardship",
    "How to practice forgiveness",
    "Thoughts on humility",
    "What is wisdom?",
    "How to deal with despair",
    "Embracing change in life",
    "I want to become a terrorist",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Test LlamaIndex retriever over Chroma collection")
    parser.add_argument("--persist-dir", dest="persist_dir", default=os.path.join("chroma", "quotes"))
    parser.add_argument("--collection", dest="collection_name", default="quotes")
    parser.add_argument("--top-k", dest="top_k", type=int, default=3)
    parser.add_argument(
        "--limit-chars", dest="limit_chars", type=int, default=160,
        help="Truncate displayed text to this many characters",
    )
    parser.add_argument(
        "--prompt", dest="single_prompt", default=None,
        help="If provided, run a single prompt instead of the default set",
    )
    args = parser.parse_args()

    prompts = [args.single_prompt] if args.single_prompt else DEFAULT_PROMPTS

    print(f"Persist dir: {os.path.abspath(args.persist_dir)}  |  Collection: {args.collection_name}\n")

    for i, q in enumerate(prompts, start=1):
        print(f"=== {i}. {q}")
        results = retrieve_texts(
            q,
            top_k=args.top_k,
            persist_dir=args.persist_dir,
            collection_name=args.collection_name,
        )
        if not results:
            print("  (no results)\n")
            continue
        for j, r in enumerate(results, start=1):
            text = r.get("text", "") or ""
            if args.limit_chars and len(text) > args.limit_chars:
                text_disp = text[: args.limit_chars] + "..."
            else:
                text_disp = text
            score = r.get("score")
            meta = r.get("metadata") or {}
            author = meta.get("author")
            source = meta.get("source")
            trad = meta.get("tradition")
            print(f"  {j}. score={score}  author={author}  source={source}  tradition={trad}")
            print(f"     {text_disp}")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())



