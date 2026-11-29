from app.rag import index_docs, answer


def main():
    index_docs()
    print("Ready. Ask a question about your documents.\n")
    while True:
        try:
            q = input("Ask (or 'exit'): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if q.lower() in ("exit", "quit"):
            break
        if not q:
            continue
        ans, chunks = answer(q)
        print("\n" + ans)
        if chunks:
            print("\nSources:")
            seen = set()
            for c in chunks:
                key = (c["source"], c["page"])
                if key in seen:
                    continue
                seen.add(key)
                print(f"  - {c['source']} (page {c['page']})")


if __name__ == "__main__":
    main()