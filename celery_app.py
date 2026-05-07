from app.app import make_celery

app = make_celery()
app.conf.imports = app.conf.imports + ("app.celery_task",)


