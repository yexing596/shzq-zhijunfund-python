#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/11/26 下午4:17  
# @author: ctp
from app.utils import DbUtil


def insert(cursor, user_id, username, company_name, dept_name):
    query = """select * from t_sys_company where company_name = '{company_name}' """.format(company_name=company_name)
    cursor.execute(query)
    result = cursor.fetchone()
    if result:
        if result:
            print(result)
        else:
            pass

        # INSERT INTO `zhijunfund`.`company_collect_fund`(`collect_id`, `innercode`, `create_time`, `create_user`, `update_user`, `update_time`, `version`, `company_id`) VALUES (1621, 2516, '2020-10-12 10:51:26', 'admin', 'admin', '2020-10-12 10:51:26', NULL, 1);
        sql = """INSERT INTO `zhijunfund`.`company_collect_fund`( `innercode`, `create_time`, `create_user`, `update_user`, `update_time`, `version`, `company_id`) 
        VALUES ({innercode}, now(), 'admin', 'admin', now(), 0, {company_id})""" \
            .format(innercode="", company_id=1)
        # cursor.execute(sql)


def save():
        conn = DbUtil.get_conn("zhijunfund")
        # 获取游标
        cursor = conn.cursor()
        query = """select id from t_sys_user """
        cursor.execute(query)
        result = cursor.fetchall()
        for row in result:
            user_id = row[0]
            print(user_id)
            query = """select * from t_sys_log where name='login' and user_id = {user_id} order by id desc""".format(
                user_id=user_id)
            cursor.execute(query)
            result = cursor.fetchone()
            if result:
                login_time = result[7]
                query = """select * from t_sys_user_ext where  user_id = {user_id} """.format(
                    user_id=user_id)
                cursor.execute(query)
                result = cursor.fetchone()
                if result:
                    pass
                else:
                    sql = """INSERT INTO `zhijunfund`.`t_sys_user_ext`( `user_id`, `login_count`, `login_time`, `create_user`, `update_user`,`create_time`, `update_time`) 
                    VALUES ({user_id},1, '{login_time}', {user_id}, {user_id}, '{login_time}', '{login_time}')""" \
                        .format(user_id=user_id, login_time=login_time)
                    cursor.execute(sql)

        conn.commit()
        cursor.close()  # 先关闭游标
        conn.close()  # 再关闭数据库连接
        print("end save")


if __name__ == '__main__':
    save()