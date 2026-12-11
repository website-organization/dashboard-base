from flask import g, has_app_context
from flask_sqlalchemy import SQLAlchemy
from flask_sqlalchemy.session import Session
from sqlalchemy.orm import DeclarativeBase


class ModelBase(DeclarativeBase):
    pass


def background_database():
    return has_app_context() and bool(g.get("job_envelope") or g.get("background_job"))


class WorkloadSession(Session):
    def get_bind(self, mapper=None, clause=None, bind=None, **keywords):
        if bind is None and background_database():
            return self._db.engines["background_jobs"]
        return super().get_bind(mapper=mapper, clause=clause, bind=bind, **keywords)


class WorkloadDatabase(SQLAlchemy):
    @property
    def engine(self):
        return self.engines["background_jobs"] if background_database() else super().engine


database = WorkloadDatabase(model_class=ModelBase, session_options={"class_": WorkloadSession})
