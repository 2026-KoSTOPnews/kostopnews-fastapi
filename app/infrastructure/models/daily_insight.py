from datetime import date, datetime

from sqlalchemy import BigInteger, Date, ForeignKey, Text, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base

class CompanyDailyInsight(Base):
    __tablename__ = "company_daily_insights"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )

    analysis_date: Mapped[date] = mapped_column(Date, nullable=False)

    integrated_analysis: Mapped[str | None] = mapped_column(Text)

    model_version: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )