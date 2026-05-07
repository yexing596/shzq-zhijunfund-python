from flask import current_app

from app.celery_task import send_mail_tasks, send_wechatqy_tasks


class SendMailUtil:

    @classmethod
    def send_mail(cls, task_id, task_name, info):
        if current_app.config.get('SEND_MAIL'):
            send_mail_tasks.send_mail_task.apply_async(kwargs={'task_id': task_id,
                                                               'task_name': task_name,
                                                               'info': info
                                                               })
        if current_app.config.get('SEND_WECHATQY'):
            send_wechatqy_tasks.send_wechatqy_task.apply_async(kwargs={'task_id': task_id,
                                                               'task_name': task_name,
                                                               'info': info
                                                               })

    @classmethod
    def send_reminder(cls, task_id, task_name, info):
        if current_app.config.get('SEND_WECHATQY'):
            send_wechatqy_tasks.send_wechat_reminder_task.apply_async(kwargs={'task_id': task_id,
                                                                       'task_name': task_name,
                                                                       'info': info
                                                                       })