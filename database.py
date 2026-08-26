from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./solutionpilot.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from models import (  # noqa: F401
        ApprovedSolution,
        ApprovedSolutionComponent,
        ApprovedSolutionComponentEvidence,
        ApprovedSolutionComponentRequirement,
        ApprovedSolutionRequirementSnapshot,
        ApprovedSolutionRequirementTrace,
        CompanyDocument,
        Customer,
        DocumentChunk,
        Requirement,
        RequirementCapabilityEvidence,
        RequirementCapabilityMatch,
        RequirementHistory,
    )

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_columns()


def _ensure_sqlite_columns() -> None:
    statements = [
        (
            "approved_solutions",
            "grounding_stale",
            "ALTER TABLE approved_solutions ADD COLUMN grounding_stale BOOLEAN DEFAULT 0",
        ),
        (
            "approved_solution_components",
            "grounding_type",
            "ALTER TABLE approved_solution_components ADD COLUMN grounding_type VARCHAR DEFAULT 'grounded'",
        ),
        (
            "approved_solution_components",
            "unresolved_note",
            "ALTER TABLE approved_solution_components ADD COLUMN unresolved_note TEXT",
        ),
    ]
    with engine.begin() as connection:
        for table, column, ddl in statements:
            existing = {
                row[1]
                for row in connection.exec_driver_sql(f"PRAGMA table_info({table})")
            }
            if existing and column not in existing:
                connection.exec_driver_sql(ddl)
