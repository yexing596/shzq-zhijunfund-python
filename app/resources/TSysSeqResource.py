#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/4/22 7:32 下午

from app.utils import DbUtil
from threading import Lock


class TSysSeqResource:
    seq_dict = dict()
    mutex = Lock()

    @classmethod
    def gen_id(cls, name=None, bind=None):
        session = None
        try:
            cls.mutex.acquire()
            if cls.seq_dict.get(name):
                if cls.seq_dict[name + '_max_value'] < cls.seq_dict[name + '_end']:
                    current = cls.seq_dict[name + '_max_value'] + 1
                    cls.seq_dict[name + '_max_value'] = current
                    return current
            session = DbUtil.get_scoped_session(bind)
            while True:
                res_row = session.execute('select * from t_sys_seq where name=:name', {"name": name}).first()
                if res_row:
                    sys_seq = dict(zip(res_row.keys(), res_row))
                    if sys_seq['value'] == 0:
                        end_value = sys_seq['begin'] + sys_seq['step']-1
                    else:
                        end_value = sys_seq['value'] + sys_seq['step']
                    begin_value = sys_seq['value'] + 1
                    version = sys_seq['version']
                    new_version = version+1
                    resultProxy = session.execute("update t_sys_seq set value=:end_value,version=:new_version"
                                                  " where name=:name and version=:version",
                                                  params={"end_value": end_value, "new_version": new_version,
                                                          "name": name, "version": version})
                    session.commit()
                    rowcount = resultProxy.rowcount
                    if rowcount != 0:
                        cls.seq_dict[name] = name
                        cls.seq_dict[name + '_max_value'] = begin_value
                        cls.seq_dict[name + '_begin'] = begin_value
                        cls.seq_dict[name + '_step'] = sys_seq['step']
                        cls.seq_dict[name + '_end'] = end_value
                        return begin_value
                else:
                    raise Exception("name seq:%s not exist，请向t_sys_seq表中插入相应记录。" % name)

        except Exception as e:
            session.rollback()
            raise e
        finally:
            cls.mutex.release()
            if session:
                session.close()
