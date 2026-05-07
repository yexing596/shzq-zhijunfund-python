#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2021/1/27 下午4:00  
# @author: ctp
import MySQLdb

from app.utils import DbUtil


class DisconnectSafeCursor(object):
    db = None
    cursor = None

    def __init__(self, db, cursor):
        self.db = db
        self.cursor = cursor

    def close(self):
        self.cursor.close()

    def execute(self, *args, **kwargs):
        try:
            return self.cursor.execute(*args, **kwargs)
        except MySQLdb.OperationalError:
            self.db.reconnect()
            self.cursor = self.db.cursor()
            return self.cursor.execute(*args, **kwargs)

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


class DisconnectSafeConnection(object):
    connect_bind = None
    conn = None

    def __init__(self, connect_bind):
        self.connect_bind = connect_bind
        self.reconnect()

    def reconnect(self):
        self.conn = DbUtil.get_conn(self.connect_bind)

    def cursor(self, *args, **kwargs):
        cur = self.conn.cursor(*args, **kwargs)
        return DisconnectSafeCursor(self, cur)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()


disconnectSafeConnect = DisconnectSafeConnection

'''
import mydb

db = mydb.disconnectSafeConnect('zhijunfund')

cursor = db.cursor()

# no more "2006: MySQL server has gone away" exceptions now
cursor.execute("SELECT * FROM foo WHERE bar=%s", ("baz",))
'''