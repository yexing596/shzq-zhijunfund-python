#!/usr/bin/env python
# -*- coding: utf-8 -*-
import pandas as pd

from app.utils import DbUtil, mydb

engine = DbUtil.get_engine("zhijunfund")
conn1 = engine.raw_connection()
data = pd.read_sql('SELECT * FROM t_sys_user limit 2', conn1)
conn1.close()
conn2 = engine.raw_connection()
data = pd.read_sql('SELECT * FROM t_sys_user limit 2', conn2)
conn2.close()
print(data)



db = mydb.disconnectSafeConnect('zhijunfund')

cursor = db.cursor()

# no more "2006: MySQL server has gone away" exceptions now
cursor.execute("SELECT * FROM t_sys_user limit 1")
print(cursor.fetchone())