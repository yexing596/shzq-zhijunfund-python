# coding: utf-8
from sqlalchemy import Column, DateTime, Numeric, String
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()



class TSysExecTask(db.Model):
    __tablename__ = 't_sys_exec_task'

    task_id = db.Column(db.String(32), primary_key=True, info='任务ID')
    task_name = db.Column(db.String(200), info='任务名称')
    project = db.Column(db.String(20), info='工程')
    task_type = db.Column(db.String(1), info='任务类型1:实时异步执行2:定时自动执行3:手动启动的定时任务')
    params = db.Column(db.String(32), info='参数')
    start_time = db.Column(db.DateTime, info='执行启动时间')
    end_time = db.Column(db.DateTime, info='执行完成时间')
    progress = db.Column(db.Numeric(5, 4), info='进度')
    status = db.Column(db.String(50), info='任务状态0：任务初始化1：任务执行中2：执行完成-1：任务失败')
    rows = db.Column(db.Numeric(10, 0), info='生成数据条数')
    create_user = db.Column(db.String(20), info='创建人')
    create_time = db.Column(db.DateTime, info='创建时间')
    update_user = db.Column(db.String(20), info='更新人')
    update_time = db.Column(db.DateTime, info='更新时间')
