# -*- coding: utf-8 -*-
"""
Created on Mon Jun  8 16:02:01 2020
基金评述-新版
@author: Administrator
"""

import datetime
import numpy as np
import pandas as pd
from app.repository.mf_return import *
from app.repository.mf_monthly_ret import get_funds_month_data
from app.model.fund_ret_calculator import get_funds_monthly_returns
from app.repository.shzq_fund_five_star_index import get_fund_all_third_type, get_max_indicator_time
from app.utils import *

from dateutil.relativedelta import relativedelta
from app.common.log import logger

# 获取时间季，半，1，2，3，5年
def get_timsdata(dates):
    date_format = pd.to_datetime(dates)
    periods = ['quarter','half_year', 12, 24, 36, 60]
    dast = {}
    for p in periods:
        if p == 'quarter':
            month = (date_format.month - 1) - (date_format.month - 1) % 3 + 1  # 10
            s_time = datetime.datetime(date_format.year, month, 1)
        elif p == 'half_year':
            month = (date_format.month - 6) + 1
            if month < 0:
                month = 12 + month
                newdate = datetime.datetime(date_format.year-1, month, 1)
            else:
                newdate = datetime.datetime(date_format.year, month, 1)
            s_time = newdate
        else:
            s_time = date_format - relativedelta(months=p-1) + relativedelta(day=1)
        dast[p] = s_time
    return dast

# 获取同类数据
def get_secucode_sametype(end_date, third_class_type):
    query = """
            select ft.secucode, ft.third_class_type
            from fund_hist_type ft join fund_information fi on ft.innercode = fi.InnerCode
            where ft.start_date <= '{}' and ft.first_class_type != '已终止' and ft.third_class_type in {}
            and (fi.expire_date is null or fi.expire_date >= '{}')
            order by secucode, start_date
            """.format(end_date, str(tuple(third_class_type)).replace(',)', ')'),end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.drop_duplicates(subset=['secucode'], keep='last')
    data = data.reset_index(level=0, drop=True)
    return data

#获取2015-至今年的数据，按年来
def data_2015_now_year(data, times_date, t_data):
    now_year = int(str(times_date).split('-')[0])
    year_list = sorted([now_year - x for x in range(6)])
    yea_date = pd.DataFrame()
    for x in range(6):
        star_time = str(year_list[x]) + '-1-1'
        if x == 5:
            end_time = str(year_list[x]) + '-12-31'
        else:
            end_time = str(year_list[x]) + '-12-31'
        datas = data[(data['end_date'] >= star_time) & (data['end_date'] <= end_time)]
        grop_data = datas.groupby(['secucode','third_class_type'])['log_return'].sum().reset_index()
        grop_data['year_type'] = str(year_list[x])
        grop_data['interval_return'] = np.exp(grop_data['log_return'])-1
        yea_date = yea_date.append(grop_data)

    for x in ['quarter', 'half_year', 12, 24, 36, 60]:
        star_time = t_data[x]
        end_time = times_date
        datas = data[(data['end_date'] >= star_time) & (data['end_date'] <= end_time)]
        grop_data = datas.groupby(['secucode','third_class_type'])['log_return'].sum().reset_index()
        grop_data['year_type'] = str(x)
        grop_data['interval_return'] = np.exp(grop_data['log_return']) - 1
        yea_date = yea_date.append(grop_data)

        # 同类均值
    grop_data = yea_date.groupby(['third_class_type', 'year_type'])['interval_return'].mean().reset_index()
    grop_data['end_date'] = times_date
    DbHandleUtil.save('shzq_five_start_same_year', grop_data, 'zhijunfund',
                          ext_sql="""delete from shzq_five_start_same_year 
                                             where end_date = '%s'
                                             """ % (times_date), del_data=False)

def get_datum_month_data(secucodes):
    queryd = """
        SELECT  sc.SecuCode secucode,mf.EndDate end_date,log(mf.DailyBenchGR/100+1) complex_log_return
            from MF_BenchmarkGrowthRate mf join SecuMain sc on mf.InnerCode = sc.InnerCode
    and  sc.SecuCode in {}  
        """.format(str(tuple(secucodes)).replace(',)', ')'))
    df = pd.read_sql(queryd, DbUtil.get_conn('jydb'))
    month_data = get_funds_monthly_returns(df)

    return month_data


def sync_fund_five_star_year(init=False):

    fund_five_star_data = get_max_indicator_time(init)
    logger.info(fund_five_star_data)
    if not fund_five_star_data.empty:
        times_data = sorted(list(set(fund_five_star_data['end_date'].tolist())))
        logger.info(times_data)
        datum_month_data = get_datum_month_data(fund_five_star_data['secucode'].unique().tolist())
        datum_month_data['fund_type'] = 1
        fund_month_data = get_funds_month_data(fund_five_star_data['secucode'].unique().tolist())
        fund_month_data['fund_type'] = 0
        month_data = fund_month_data.append(datum_month_data)
        # #mf_return
        data_all = get_fund_returns_five_all_start_date()

        for t_tim in times_data:
            logger.info(t_tim)
            t_data = get_timsdata(t_tim)
            #获取当前目录上的 基金
            data = get_fund_all_third_type(t_tim)

            types = list(set(data['third_class_type'].tolist()))
            ml_secucodes = data['secucode'].tolist()
            #同类基金
            dd = get_secucode_sametype(t_tim, types)

            mf_data = data_all.merge(dd, on='secucode', how='inner')
            yes_datas = data_2015_now_year(mf_data, t_tim, t_data)

            data_list = []
            for x in data.values.tolist():
                datas = mf_data[(mf_data['end_date'] > x[2]) & (mf_data['end_date'] <= t_tim)
                                & (mf_data['third_class_type'] == x[1])]
                if not datas.empty:
                    grop_data = datas.groupby(['secucode'])['log_return'].sum().reset_index()
                    grop_data['log_return'] = np.exp(grop_data['log_return']) - 1
                    five_all_interval_return = grop_data['log_return'].mean()
                    data_list.append({'secucode': x[0], 'five_all_interval_return': five_all_interval_return})
            df_dat = pd.DataFrame(data_list)
            df_dat['fund_type'] = 0

            month_data_zz = month_data[(month_data['end_date'] >= t_data[60])
                                       & (month_data['end_date'] <= t_tim)
                                       & (month_data['secucode'].isin(ml_secucodes))
                                       ]

            month__return_data = month_data_zz.groupby(['secucode', 'fund_type']) \
                .apply(lambda x: ((np.exp(sum(np.log(x['monthly_return'] + 1)))) ** (1 / 5) - 1)).reset_index()
            month__return_data = month__return_data.rename(columns={0: 'five_annualized_return'})

            month__return_data['avge'] = month_data_zz.groupby(['secucode', 'fund_type']) \
                .apply(lambda x: x['monthly_return'].mean()).reset_index()[0]

            month_data_zz['monthly_return'] = month_data_zz['monthly_return'] * 100
            month__return_data['five_annualized_volatility'] = month_data_zz.groupby(['secucode', 'fund_type']) \
                .apply(lambda x: x['monthly_return'].std(ddof=1) / 100 * np.sqrt(12)).reset_index()[0]

            month__return_data['shape'] = (month__return_data['avge'] * 12 - 0.015) / month__return_data[
                'five_annualized_volatility']
            month__return_data['end_date'] = t_tim
            month__return_data = month__return_data.merge(df_dat, on=['fund_type', 'secucode'], how='left')
            month__return_data = month__return_data[['fund_type', 'secucode', 'five_annualized_volatility',
                                                    'five_annualized_return', 'shape', 'end_date',
                                                     'five_all_interval_return']]
            DbHandleUtil.save('shzq_five_start_indicator', month__return_data, 'zhijunfund')


def sync_hist_sync_fund_five_star_year():
    sync_fund_five_star_year(init=True)


if __name__ == '__main__':
    # 获取时间季，半，1，2，3，5年
    date_format = pd.to_datetime('2020-9-30 00:00:00')
    now_year = get_timsdata(date_format)
    print(now_year)
    # year_list = sorted([now_year - x for x in range(6)])
    # print(year_list[0])
    sync_fund_five_star_year(init=True)