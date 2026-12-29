"""The receipts of the orders, each a text file in receipts/."""

from abc import ABC, abstractmethod
from pathlib import Path

RECEIPTS = Path(__file__).resolve().parent.parent / "receipts"


class ReceiptStorage(ABC):
    """Where the receipts are kept."""

    @abstractmethod
    def load(self, order):
        """The receipt of ORDER, or None."""

    @abstractmethod
    def store(self, order, text):
        """Keep TEXT as the receipt of ORDER."""


class FileReceiptStorage(ReceiptStorage):
    """Receipts as text files in a folder."""

    def __init__(self, folder):
        self.folder = folder

    def load(self, order):
        try:
            return (self.folder / f"{order}.txt").read_text(encoding="utf-8")
        except OSError:
            return None

    def store(self, order, text):
        self.folder.mkdir(exist_ok=True)
        (self.folder / f"{order}.txt").write_text(text, encoding="utf-8")


STORAGES = {"file": FileReceiptStorage}


def create_storage(kind="file"):
    """The storage of KIND, so that another one can be added later."""
    return STORAGES[kind](RECEIPTS)


def save_receipt(order, text):
    """Store TEXT as the receipt of ORDER."""
    create_storage().store(order, text)


def read_receipt(order):
    """The receipt of ORDER, or None when the order has none."""
    return create_storage().load(order)


def add_note(order, note):
    """Add NOTE to the receipt of ORDER, on a line of its own at its end."""
    receipt = read_receipt(order) or ""
    save_receipt(order, f"{receipt.rstrip()}\n{note}\n")
