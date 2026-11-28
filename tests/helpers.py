from src.models import Document, Page


def make_doc(name: str, *lines: str) -> Document:
    return Document(name=name, pages=[Page(number=1, text="\n".join(lines))])
