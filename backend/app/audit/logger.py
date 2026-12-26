"""Metadata-only audit log (FR-30..32). There is deliberately no column for text or values."""
from datetime import datetime, timezone

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class SessionRecord(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(primary_key=True)
    backend: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))


class DetectionEvent(Base):
    __tablename__ = "detection_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(index=True)
    detectors: Mapped[str]
    span_type: Mapped[str]
    confidence: Mapped[float]
    action: Mapped[str]         # redacted | kept
    user_decision: Mapped[str]  # approved | rejected | added


class AuditLogger:
    def __init__(self, url: str) -> None:
        self.engine = create_engine(url)
        Base.metadata.create_all(self.engine)

    def session(self, session_id: str, backend: str) -> None:
        with Session(self.engine) as db, db.begin():
            db.add(SessionRecord(id=session_id, backend=backend))

    def events(self, rows: list[dict]) -> None:
        with Session(self.engine) as db, db.begin():
            db.add_all(DetectionEvent(**row) for row in rows)

    def stats(self, session_id: str) -> dict[str, int]:
        query = (select(DetectionEvent.span_type, func.count())
                 .where(DetectionEvent.session_id == session_id, DetectionEvent.action == "redacted")
                 .group_by(DetectionEvent.span_type))
        with Session(self.engine) as db:
            return {label: count for label, count in db.execute(query)}
