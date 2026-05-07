#!/usr/bin/env python
# -*- coding: utf-8 -*-

import unittest
import os

from app.app import create_app
from app.extensions import db


class TestCase(unittest.TestCase):
    def setUp(self):
        config_name = 'default'
        # 创建app
        app = create_app(config_name)
        app.config['TESTING'] = True
        self.app = app.test_client()

    def tearDown(self):
        """测试结束时执行， 用来做收尾工作， 一般用来关闭资源"""
        jydb_engine = db.get_engine(app=db.get_app(), bind='jydb')
        zj_engine = db.get_engine(app=db.get_app(), bind=None)
        jydb_engine.dispose()
        zj_engine.dispose()
        pass

    def test_avatar(self):
        print("~~~~~~~~")


if __name__ == '__main__':
    unittest.main()
