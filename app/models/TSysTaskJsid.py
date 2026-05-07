# coding: utf-8
from sqlalchemy import Column, String, TIMESTAMP, text
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
metadata = Base.metadata


class TSysTaskJsid(Base):
    __tablename__ = 't_sys_task_jsid'

    task_name = Column(String(50), primary_key=True, comment='名称')
    table_name = Column(String(50), nullable=False, comment='表名')
    jsid = Column(BIGINT(20), nullable=False, comment='jsid')
    update_time = Column(TIMESTAMP, nullable=False, comment='更新时间')
    locked = Column(String(1), nullable=False, comment='0是false1是true')
    version = Column(BIGINT(20), nullable=False, comment='版本号')
