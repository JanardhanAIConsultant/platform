from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant: Mapped[str] = mapped_column(index=True)
    input: Mapped[str]
    output: Mapped[str]


def connect(url: str) -> Engine:
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    return engine


def save_run(engine: Engine, tenant: str, text: str, output: str) -> int:
    with Session(engine) as session:
        run = Run(tenant=tenant, input=text, output=output)
        session.add(run)
        session.commit()
        return run.id


def list_runs(engine: Engine, tenant: str) -> list[Run]:
    query = select(Run).where(Run.tenant == tenant).order_by(Run.id.desc()).limit(50)
    with Session(engine) as session:
        return list(session.scalars(query))
