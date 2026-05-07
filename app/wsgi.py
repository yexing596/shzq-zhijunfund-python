from app.app import create_app
import os

# 环境 此处直接默认为本地环境
config_name = os.environ.get('CONFIG_NAME') or 'default'
# 创建app
app = create_app(config_name)
