from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase


class ModelBase(DeclarativeBase):
    pass


database = SQLAlchemy(model_class=ModelBase)
