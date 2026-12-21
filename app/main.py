from app.agent import run_agent
from app.input_processor import process_input
from app.rag import index_docs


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
        processed = process_input(q)
        ans = run_agent(q, processed_input=processed)
        print("\n" + ans)


if __name__ == "__main__":
    main()