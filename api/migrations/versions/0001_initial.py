"""Initial schema."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS vector",
    # Public contracts have no owner and never expire. Uploads always have both.
    """
    CREATE TABLE documents (
        id               text PRIMARY KEY,
        owner            text,
        title            text NOT NULL,
        kind             text NOT NULL,
        parties          text[] NOT NULL DEFAULT '{}',
        page_count       integer NOT NULL CHECK (page_count > 0),
        content_sha256   text NOT NULL,
        pipeline_version integer NOT NULL,
        file             bytea,
        created_at       timestamptz NOT NULL DEFAULT now(),
        expires_at       timestamptz,
        CONSTRAINT uploads_have_owner_file_and_expiry CHECK (
            (owner IS NULL) = (expires_at IS NULL) AND (owner IS NULL) = (file IS NULL)
        ),
        CONSTRAINT one_copy_per_owner UNIQUE NULLS NOT DISTINCT (owner, content_sha256)
    )
    """,
    "CREATE INDEX documents_expiry ON documents (expires_at) WHERE expires_at IS NOT NULL",
    """
    CREATE TABLE pages (
        document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
        number      integer NOT NULL,
        width       real NOT NULL,
        height      real NOT NULL,
        text_start  integer NOT NULL,
        text        text NOT NULL,
        words       jsonb NOT NULL,
        PRIMARY KEY (document_id, number)
    )
    """,
    # strategy 'fixed' exists only as the baseline that the evals compare against.
    """
    CREATE TABLE chunks (
        id          text PRIMARY KEY,
        document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
        strategy    text NOT NULL CHECK (strategy IN ('clause', 'fixed')),
        ordinal     integer NOT NULL,
        heading     text NOT NULL,
        text        text NOT NULL,
        text_start  integer NOT NULL,
        text_end    integer NOT NULL CHECK (text_end > text_start),
        page        integer NOT NULL,
        context     text NOT NULL,
        embedding   vector(384) NOT NULL,
        search      tsvector GENERATED ALWAYS AS (
            setweight(to_tsvector('english', context), 'A') ||
            setweight(to_tsvector('english', text), 'B')
        ) STORED,
        UNIQUE (document_id, strategy, ordinal)
    )
    """,
    "CREATE INDEX chunks_search ON chunks USING gin (search)",
    """
    CREATE TABLE answers (
        id         uuid PRIMARY KEY,
        cache_key  text NOT NULL,
        owner      text,
        expires_at timestamptz,
        payload    jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        CONSTRAINT private_answers_expire CHECK ((owner IS NULL) = (expires_at IS NULL)),
        CONSTRAINT one_answer_per_question UNIQUE NULLS NOT DISTINCT (owner, cache_key)
    )
    """,
    """
    CREATE TABLE daily_usage (
        day         date NOT NULL,
        subject     text NOT NULL,
        uses        integer NOT NULL DEFAULT 0 CHECK (uses >= 0),
        cost_micros bigint NOT NULL DEFAULT 0,
        PRIMARY KEY (day, subject)
    )
    """,
    # What the model read from each contract. Decisions by people are kept apart.
    """
    CREATE TABLE review_cells (
        document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
        column_key  text NOT NULL,
        payload     jsonb NOT NULL,
        PRIMARY KEY (document_id, column_key)
    )
    """,
    """
    CREATE TABLE review_decisions (
        owner       text NOT NULL,
        document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
        column_key  text NOT NULL,
        status      text NOT NULL CHECK (status IN ('accepted', 'corrected')),
        value       text,
        version     integer NOT NULL DEFAULT 1,
        updated_at  timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (owner, document_id, column_key),
        CONSTRAINT corrections_have_a_value CHECK ((status = 'corrected') = (value IS NOT NULL))
    )
    """,
]


def upgrade() -> None:
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for table in (
        "review_decisions",
        "review_cells",
        "daily_usage",
        "answers",
        "chunks",
        "pages",
        "documents",
    ):
        op.execute(f"DROP TABLE {table}")
