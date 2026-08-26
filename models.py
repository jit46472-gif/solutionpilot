from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    industry: Mapped[str | None] = mapped_column(String, nullable=True)
    background: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    current_value: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class RequirementHistory(Base):
    __tablename__ = "requirement_history"
    __table_args__ = (
        UniqueConstraint(
            "requirement_id", "version_number", name="uq_requirement_version"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    current_value: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ApprovedSolution(Base):
    __tablename__ = "approved_solutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    solution_objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    grounding_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class ApprovedSolutionComponent(Base):
    __tablename__ = "approved_solution_components"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    approved_solution_id: Mapped[int] = mapped_column(
        ForeignKey("approved_solutions.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    why_recommended: Mapped[str] = mapped_column(Text, nullable=False, default="")
    review_state: Mapped[str] = mapped_column(String, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    grounding_type: Mapped[str] = mapped_column(
        String, nullable=False, default="grounded"
    )
    unresolved_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class ApprovedSolutionComponentRequirement(Base):
    __tablename__ = "approved_solution_component_requirements"
    __table_args__ = (
        UniqueConstraint(
            "component_id",
            "requirement_id",
            name="uq_approved_component_requirement",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    component_id: Mapped[int] = mapped_column(
        ForeignKey("approved_solution_components.id"), nullable=False
    )
    requirement_id: Mapped[int] = mapped_column(Integer, nullable=False)


class ApprovedSolutionComponentEvidence(Base):
    __tablename__ = "approved_solution_component_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    component_id: Mapped[int] = mapped_column(
        ForeignKey("approved_solution_components.id"), nullable=False
    )
    document_id: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_id: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ApprovedSolutionRequirementSnapshot(Base):
    __tablename__ = "approved_solution_requirement_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    approved_solution_id: Mapped[int] = mapped_column(
        ForeignKey("approved_solutions.id"), nullable=False
    )
    requirement_id: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    current_value: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class ApprovedSolutionRequirementTrace(Base):
    __tablename__ = "approved_solution_requirement_traces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    approved_solution_id: Mapped[int] = mapped_column(
        ForeignKey("approved_solutions.id"), nullable=False
    )
    requirement_id: Mapped[int] = mapped_column(Integer, nullable=False)
    via: Mapped[str] = mapped_column(String, nullable=False)
    component_index: Mapped[int | None] = mapped_column(Integer, nullable=True)


class CompanyDocument(Base):
    __tablename__ = "company_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    original_filename: Mapped[str] = mapped_column(String, nullable=False)
    stored_filename: Mapped[str] = mapped_column(String, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extraction_status: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("company_documents.id"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)


class RequirementCapabilityMatch(Base):
    __tablename__ = "requirement_capability_matches"
    __table_args__ = (
        UniqueConstraint("requirement_id", name="uq_capability_match_requirement"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    matched_category: Mapped[str] = mapped_column(String, nullable=False)
    matched_current_value: Mapped[str | None] = mapped_column(String, nullable=True)
    matched_status: Mapped[str] = mapped_column(String, nullable=False)
    matched_source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class RequirementCapabilityEvidence(Base):
    __tablename__ = "requirement_capability_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("requirement_capability_matches.id"), nullable=False
    )
    document_id: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_id: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
