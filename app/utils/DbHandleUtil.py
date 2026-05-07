#!/usr/bin/env python
# -*- coding: utf-8 -*-
from app.common.log import logger
from app.resources import TSysSeqResource
from app.utils import DbUtil
import pandas as pd


class DbHandleUtil:

    @classmethod
    def save(cls, table_name=None, df=None, bind='zhijunfund', has_jsid=True, ext_sql=None, del_data=False):
        df = df.replace({pd.NaT: None})
        df = df.where(pd.notnull(df), None)
        if has_jsid:
            jsid_list = []
            for i in range(0, len(df)):
                jsid_list.append(TSysSeqResource.gen_id(table_name, bind))
            df['jsid'] = jsid_list
        values = [tuple(xi) for xi in df.values]
        columns_arr = list(df)
        #表名与数据库关键字相同情况，增加符号``
        columns_arr = ['`'+item + '`' for item in columns_arr]
        table_columns = ','.join(columns_arr)
        columns_value = ','.join(['%s'] * len(columns_arr))
        sql = 'replace {table_name} ({table_columns}) value ({columns_value})' \
            .format(table_name=table_name, table_columns=table_columns, columns_value=columns_value)

        conn = DbUtil.get_conn(bind)
        conn.autocommit(False)
        cursor = conn.cursor()
        try:
            if ext_sql:
                # logger.info(ext_sql)
                cursor.execute(ext_sql)
            cursor.executemany(sql, values)
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            cursor.close()

    @classmethod
    def gen_id(cls, name=None, bind=None):
        seq = TSysSeqResource.gen_id(name, bind)
        return seq