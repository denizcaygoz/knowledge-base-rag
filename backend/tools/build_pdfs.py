"""Builds PDFs from the facts, the metadata records and the document texts.

`uv run python -m tools.build_pdfs` builds the knowledge base in data/pdfs.
`uv run python -m tools.build_pdfs --security` builds the separate security test documents in
eval/security/pdfs, which must never be part of the knowledge base.
"""

import argparse
import tomllib
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SECURITY = ROOT / "eval" / "security"
AUDIENCE = {
    "all": "All employees",
    "hr": "People team only",
    "engineering": "Engineering only",
}


def load_facts():
    return tomllib.loads((DATA / "facts.toml").read_text(encoding="utf-8"))


def load_documents(folder=DATA):
    records = tomllib.loads((folder / "documents.toml").read_text(encoding="utf-8"))
    return {document_id: {"id": document_id, **record} for document_id, record in records.items()}


def table(header, rows):
    """An HTML table. Short tables stay on one page, long ones may continue on the next."""
    rows = list(rows)
    head = Markup("").join(Markup("<th>{}</th>").format(cell) for cell in header)
    body = Markup("").join(
        Markup("<tr>{}</tr>").format(
            Markup("").join(Markup("<td>{}</td>").format(cell) for cell in row)
        )
        for row in rows
    )
    size = "short" if len(rows) <= 5 else "long"
    return Markup('<table class="{}"><thead><tr>{}</tr></thead><tbody>{}</tbody></table>').format(
        size, head, body
    )


def rows(values):
    """Table rows from a mapping such as {"Berlin": ["€140", "€35"]}."""
    return [[key, *(v if isinstance(v, list) else [v])] for key, v in values.items()]


def euro(amount):
    return f"€{amount:,}"


def reference(source, documents):
    """Returns ref(id), which names another document only if every reader of `source` may see it."""

    def ref(document_id):
        target = documents[document_id]
        if target["access"] not in ("all", source["access"]):
            raise ValueError(f"{source['id']} must not name {document_id}: stricter access")
        if target["created_date"] > source["last_updated_date"]:
            raise ValueError(f"{source['id']} names {document_id}, which did not exist yet")
        return Markup("{} ({})").format(target["title"], document_id)

    return ref


def render_body(document, facts, documents, folder=DATA):
    env = Environment(
        loader=FileSystemLoader(folder / "documents"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
    )
    env.globals.update(table=table, rows=rows, euro=euro, ref=reference(document, documents))
    env.globals.update(facts, doc=document)
    return Markup(env.get_template(f"{document['id']}.html").render())  # noqa: S704


def render_page(document, body):
    env = Environment(
        loader=FileSystemLoader(DATA / "documents"), autoescape=True, undefined=StrictUndefined
    )
    layout = env.get_template("_layout.html")
    return layout.render(doc=document, audience=AUDIENCE[document["access"]], body=body)


def write_pdf(html, path):
    # Imported here because it needs the Pango system library, which the tests do not.
    from weasyprint import HTML

    HTML(string=html).write_pdf(path)


def build(folder):
    facts, documents = load_facts(), load_documents(folder)
    for document in documents.values():
        body = render_body(document, facts, documents, folder)
        write_pdf(render_page(document, body), folder / "pdfs" / document["file_name"])
    return len(documents)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the PDFs.")
    parser.add_argument("--security", action="store_true", help="build the security test documents")
    target = SECURITY if parser.parse_args().security else DATA
    print(f"Built {build(target)} PDFs in {target.relative_to(ROOT)}/pdfs")
