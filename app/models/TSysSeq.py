# coding: utf-8
from sqlalchemy import Column, String, TIMESTAMP, text
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()
metadata = Base.metadata


class TSysSeq(Base):
    __tablename__ = 't_sys_seq'

    name = Column(String(50), primary_key=True, comment='seq 名称')
    value = Column(BIGINT(20), nullable=False, comment='当前值')
    begin = Column(BIGINT(20), nullable=False, comment='初始值')
    step = Column(INTEGER(20), nullable=False, comment='步长')
    version = Column(BIGINT(20), nullable=False, comment='版本号')
    update_time = Column(TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"), comment='数据库维护的更新时间')
    remark = Column(String(256), comment='备注')
