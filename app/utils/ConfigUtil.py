from flask import current_app

from app import extensions


class ConfigUtil:
    @classmethod
    def get_fund_computer_url(cls):
        if extensions.start_app:
            url = current_app.config.get('FUND_COMPUTER_URL')
        else:
            url = "http://10.4.2.87:8201"
        return url
