#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/10/10 10:56 上午  
# @author: ctp
from app.utils import DbUtil

'''
file_path = ""  # 文件路径
for line in open(file_path):
    print(line)  # 对每一行进行操作即可
'''


def insert(cursor, SecuCode):
    query = """select innercode from fund_information where SecuCode = '{SecuCode}' """.format(SecuCode=SecuCode)
    cursor.execute(query)
    result = cursor.fetchone()
    if result:
        innercode = result[0]
        print(innercode)
        # 创建pythonBD数据库
        '''
        sql = """INSERT INTO `zhijunfund`.`collect_fund`( `innercode`, `create_time`, `create_user`, `update_user`, `update_time`, `version`, `user_id`) 
        VALUES ({innercode}, now(), 'admin', 'admin', now(), NULL, {user_id})""" \
            .format(innercode=innercode, user_id=7)
        cursor.execute(sql)
        '''
        # INSERT INTO `zhijunfund`.`company_collect_fund`(`collect_id`, `innercode`, `create_time`, `create_user`, `update_user`, `update_time`, `version`, `company_id`) VALUES (1621, 2516, '2020-10-12 10:51:26', 'admin', 'admin', '2020-10-12 10:51:26', NULL, 1);
        sql = """INSERT INTO `zhijunfund`.`company_collect_fund`( `innercode`, `create_time`, `create_user`, `update_user`, `update_time`, `version`, `company_id`) 
        VALUES ({innercode}, now(), 'admin', 'admin', now(), 0, {company_id})""" \
            .format(innercode=innercode, company_id=1)
        cursor.execute(sql)

with open("fund_code", "r") as f:  # 打开文件
    data = f.read()  # 读取文件
    conn = DbUtil.get_conn("zhijunfund")
    # 获取游标
    cursor = conn.cursor()
    list = data.rsplit()
    for SecuCode in list:
        insert(cursor, SecuCode)

    conn.commit()
    cursor.close()  # 先关闭游标
    conn.close()  # 再关闭数据库连接
    print("end save")
