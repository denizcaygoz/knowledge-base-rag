"""Shows the paragraphs that are held back and stores your decisions. Run `python -m app.review`."""

from collections.abc import Callable
from pathlib import Path

import httpx2 as httpx

from app.db import apply_schema
from app.index import read_checked_folder
from app.screening import REVIEWS_FILE, HeldBack, load_reviews, save_reviews
from app.settings import get_settings


def ask_about(
    waiting: list[HeldBack], path: Path = REVIEWS_FILE, ask: Callable[[str], str] = input
) -> int:
    """Asks about one paragraph after the other and saves after every decision."""
    reviews = load_reviews(path)
    decided = 0
    for number, paragraph in enumerate(waiting, 1):
        print(f"\n{number} of {len(waiting)}: {paragraph.document_id}, page {paragraph.page}")
        print(f"\n  {paragraph.text}\n")
        reply = ""
        while reply not in ("r", "h", "s", "q"):
            reply = ask("[r]elease, [h]old back, [s]kip or [q]uit: ").strip().lower()
        if reply == "q":
            break
        if reply != "s":
            decision = "release" if reply == "r" else "hold"
            reviews[paragraph.document_id, paragraph.text] = decision
            save_reviews(reviews, path)
            decided += 1
    return decided


def main() -> None:
    settings = get_settings()
    apply_schema(settings.database_conninfo)
    with httpx.Client() as client:
        _, held_back = read_checked_folder(client, settings)
    waiting = [paragraph for paragraph in held_back if not paragraph.is_reviewed]
    if not waiting:
        print("No paragraph waits for a review.")
        return
    print("These paragraphs may speak to an AI assistant. Release the harmless ones.")
    if ask_about(waiting):
        print("\nSaved. Run `make index` to use the decisions.")


if __name__ == "__main__":
    main()
