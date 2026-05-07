# -*- coding: utf-8 -*-
"""
Created on Fri Aug 13 13:20:24 2021
@author: shau
A repository of useful decorators.
"""
import functools
import time
import pandas as pd
from app.utils import DbUtil


# matching InnerCode with secucode and name_abbr, and vice versa
def codeverter(mode='i2s', col_name='secucode', secu_type='stock'):
    # Note: col_name and secu_type are only relevant in s2i mode
    assert (mode in ['i2s', 's2i'] and secu_type in ['stock', 'fund']), "Invalid parameter for codeverter!"

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            data = func(*args, **kwargs)
            if mode == 'i2s':
                fund_list = data['InnerCode'].unique().tolist()
                query = f"""
                        select distinct InnerCode, SecuCode secucode, SecuAbbr name_abbr
                        from JYDB.SecuMain
                        where InnerCode in {str(tuple(fund_list)).replace(',)', ')')}
                        """
                tmp = pd.read_sql(query, DbUtil.get_conn())
                query = f"""
                        select distinct InnerCode, SecuCode secucode, SecuAbbr name_abbr
                        from JYDB.HK_SecuMain
                        where InnerCode in {str(tuple(fund_list)).replace(',)', ')')}
                        """
                tmp = tmp.append(pd.read_sql(query, DbUtil.get_conn()))
                data = data.merge(tmp, on='InnerCode', how='left')

            elif mode == 's2i':
                if secu_type == 'stock':
                    secu_cat = '(1, 2, 15, 16, 24, 55)'
                elif secu_type == 'fund':
                    secu_cat = '(8, 13)'
                fund_list = data[col_name].unique().tolist()
                query = f"""
                        select distinct InnerCode, SecuCode {col_name}, SecuAbbr name_abbr
                        from JYDB.SecuMain
                        where SecuCode in {str(tuple(fund_list)).replace(',)', ')')}
                        and SecuCategory in {secu_cat}
                        and ListedState in (1, 9)
                        """
                tmp = pd.read_sql(query, DbUtil.get_conn())
                query = f"""
                        select distinct InnerCode, SecuCode {col_name}, SecuAbbr name_abbr
                        from JYDB.HK_SecuMain
                        where SecuCode in {str(tuple(fund_list)).replace(',)', ')')}
                        and SecuCategory in (3, 51, 53)
                        and ListedState in (1, 9)
                        """
                tmp = tmp.append(pd.read_sql(query, DbUtil.get_conn()))
                data = data.merge(tmp, on=col_name, how='left')
            return data

        return wrapper

    return decorator


# measuring execution time for functions
# note if decorators are nested, zeitmesser should be the last one
def zeitmesser(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        data = func(*args, **kwargs)
        end_time = time.perf_counter()
        print(f"Finished {func.__name__!r} in {(end_time - start_time):.2f} seconds.")
        return data
    return wrapper
