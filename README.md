配置文件有app.config下的config.py、app.common下的log.py、gunicorn.py文件

启动服务：  
gunicorn -c gunicorn.py app.wsgi:app  


pip3 download -r requirements.txt -i https://pypi.douban.com/simple
flask-sqlacodegen --flask 'mysql://xxx:xx@xxx/zhijunfund?charset=utf8' --tables t_sys_exec_task --outfile 'app/models/TSysExecTask.py'  --flask


启动celery_app服务：
celery worker -A celery_app -l DEBUG
