# coding: utf-8
from sqlalchemy import BigInteger, Column, DateTime, String, Text
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()



class TSysTaskLog(db.Model):
    __tablename__ = 't_sys_task_log'

    log_id = db.Column(db.BigInteger, primary_key=True, info='主键 日志ID')
    task_id = db.Column(db.String(32), info='任务ID')
    project = db.Column(db.String(20), info='工程')
    params = db.Column(db.Text, info='参数')
    client_ip = db.Column(db.String(32), info='客户端IP地址')
    function_name = db.Column(db.String(64), info='接口名称')
    start_time = db.Column(db.DateTime, info='执行开始时间')
    log_info = db.Column(db.Text, info='简明日志信息')
    log_detail_info = db.Column(db.String, info='日志明细信息')
    info_type = db.Column(db.String(1), info='日志类型 0:DEBUG;1:INFO;2:WARNING;3:ERROR')
    exception_type = db.Column(db.String(64), info='异常类名或错误码')
    create_user = db.Column(db.BigInteger, info='创建人')
    create_time = db.Column(db.DateTime, info='创建时间')
    update_user = db.Column(db.BigInteger, info='更新人')
    update_time = db.Column(db.DateTime, info='更新时间')
