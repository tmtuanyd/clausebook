# Credits

## Data

- The twenty contracts in `data/contracts`, and the expert labels in
  `data/evals/cuad-labels.json`, come from the
  [Contract Understanding Atticus Dataset (CUAD) v1](https://www.atticusprojectai.org/cuad)
  by The Atticus Project, licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). A subset was selected, and the
  files and contracts were given shorter names. The contents are unchanged. The
  contracts were filed publicly with the US Securities and Exchange Commission.
- The answers in `data/recorded` were written by Claude (Anthropic) in real runs of this app.

## Models

Downloaded at set-up, and not part of this repository.

- [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) by BAAI, MIT: embeddings.
- [ms-marco-MiniLM-L-6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2),
  Apache-2.0: reranking.

## Fonts

- [Literata](https://github.com/googlefonts/literata), SIL Open Font License 1.1.
- [Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk), SIL Open Font License 1.1.
- The Foxit fonts that ship with pdf.js (BSD), for PDFs that do not embed their fonts. Their
  licence file is copied together with them at build time. The Liberation fonts in the same package
  are not used.

The icons were drawn for this project.

## Software

The main libraries are Next.js, React, TanStack Query and Tailwind CSS (MIT), pdf.js (Apache-2.0),
FastAPI, Pydantic and Alembic (MIT), asyncpg (Apache-2.0), fastembed (Apache-2.0), pypdfium2
(Apache-2.0 or BSD, with PDFium under BSD), pgvector (PostgreSQL licence), the Anthropic and MCP
SDKs (MIT). The full lists are in `api/uv.lock` and `web/package-lock.json`.

The CSS rules for the PDF text layer in `web/src/app/globals.css` are adapted from the pdf.js viewer
(Apache-2.0).

## Ideas

Quoting a source word for word, and marking it in the document, is an established idea in legal
review tools and in [Anthropic's citations feature](https://docs.claude.com/en/docs/build-with-claude/citations).
Reciprocal rank fusion is from Cormack, Clarke and Büttcher (2009). No code was copied from other
projects apart from the CSS above.
