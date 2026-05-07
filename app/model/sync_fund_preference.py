import numpy as np
import pandas as pd
import time
from app.model.basic_func import *
from app.repository.fund_information import *
from app.repository.fund_industryallocation import *
from app.repository.fund_bondtype import *
from app.repository.fund_preference import *
from app.utils import *
from app.common.log import logger


def get_fund_preference(df):
    tmp = df.sort_values('ratio_nv', ascending=False)['ratio_nv']
    concentration = '集中' if ((tmp / tmp.sum()) ** 2).sum() >= 0.25 else '分散'  # 计算行业集中度
    # set cutting point
    if concentration == '分散':
        cutting = 3
    else:
        # set cutting point
        if len(tmp) >= 3:
            cutting = 1 if tmp[0] > tmp[1] * 2 else 2 if tmp[1] > tmp[2] * 2 else 3
        elif len(tmp) == 2:
            cutting = 1 if tmp[0] > tmp[1] * 2 else 2
        elif len(tmp) == 1:
            cutting = 1
    preference = [i for i in tmp[:cutting].index]  # 获取行业分布比例较大的行业

    return preference, concentration


def sync_fund_preference(request_id, type):
    all_funds = get_all_hist_funds()
    for i in np.arange(len(all_funds)):
        secucode = all_funds['secucode'].iloc[i]
        logger.info(secucode)
        # 更新季报数据
        report_types = [0, 1]
        for report_type in report_types:
            logger.info(report_type)
            if report_type == 0:
                # 获取该基金最大更新日期
                max_updatetime = get_fund_max_updatetime(table_name='fund_preference', secucode=secucode, freq=0)
                if not max_updatetime.empty:
                    fund_max_updatetime = max_updatetime['update_time'].iloc[0]
                else:
                    fund_max_updatetime = pd.to_datetime('1990-01-01')
                # 判断是否有更新数据
                report_dates1 = get_max_updatetime_for_fund_industry(secucode=secucode, update_time=fund_max_updatetime,
                                                                     port_type=0, standard=38)
                report_dates2 = get_max_updatetime_for_fund_data(table_name='fund_bondtype',
                                                                    secucode=secucode,
                                                                    update_time=fund_max_updatetime)
                report_dates = sorted(list(set((report_dates1 + report_dates2))))
                if len(report_dates) == 0:
                    continue
                fund_industryallocation = get_fund_industryallocation(secucode, report_dates,
                                                                    standard=38, port_type=0)
                fund_bondtype = get_fund_bondtype_by_dates(secucode, report_dates)
                asset_types = ['equity', 'bond']
                # 获取需要更新数据
                df = list()
                for date in report_dates:
                    asset_preference = list()
                    for asset_type in asset_types:
                        if asset_type == 'equity':
                            industry_allocation = fund_industryallocation[
                                    fund_industryallocation['report_date']==date].set_index('industry')
                            preference, concentration = get_fund_preference(industry_allocation)  # 获取行业分布比例较大的行业
                            fund_preference = pd.DataFrame({'preference': preference})
                            fund_preference['concentration'] = concentration
                            fund_preference['preference_type'] = '行业'
                            asset_preference.append(fund_preference)
                        else:
                            bond_type = fund_bondtype[fund_bondtype['report_date']==date].set_index('bond_type')
                            preference, concentration = get_fund_preference(bond_type)  # 获取行业分布比例较大的债券
                            fund_preference = pd.DataFrame({'preference': preference})
                            fund_preference['concentration'] = concentration
                            fund_preference['preference_type'] = '券种'
                            asset_preference.append(fund_preference)
                    if len(asset_preference) == 0:
                        continue
                    asset_preference = pd.concat(asset_preference, ignore_index=True, sort=False)
                    asset_preference['report_date'] = date

                    df.append(asset_preference)
                if len(df) > 0:
                    df = pd.concat(df, ignore_index=True, sort=False)
                    df['freq'] = 0
            else:
                max_updatetime = get_fund_max_updatetime(table_name='fund_preference', secucode=secucode, freq=1)
                if not max_updatetime.empty:
                    fund_max_updatetime = max_updatetime['update_time'].iloc[0]
                else:
                    fund_max_updatetime = pd.to_datetime('1990-01-01')

                report_dates = get_max_updatetime_for_fund_industry(secucode=secucode, update_time=fund_max_updatetime,
                                                                     port_type=1, standard=38)
                report_dates = sorted(report_dates)
                if len(report_dates) == 0:
                    continue
                fund_industryallocation = get_fund_industryallocation(secucode, report_dates,
                                                                    standard=38, port_type=1)
                df = list()
                for date in report_dates:
                    industry_allocation = fund_industryallocation[
                        fund_industryallocation['report_date'] == date].set_index('industry')
                    preference, concentration = get_fund_preference(industry_allocation)  # 获取行业分布比例较大的行业
                    fund_preference = pd.DataFrame({'preference': preference})
                    fund_preference['concentration'] = concentration
                    fund_preference['preference_type'] = '行业'
                    fund_preference['report_date'] = date
                    df.append(fund_preference)
                if len(df) > 0:
                    df = pd.concat(df, ignore_index=True, sort=False)
                    df['freq'] = 1
            # 拼接需要更新的数据
            # df = pd.concat(df, ignore_index=True, sort=False)
            df['secucode'] = secucode
            # 存该基金经理的数据
            DbHandleUtil.save('fund_preference', df, 'zhijunfund', ext_sql="""
                    delete from fund_preference where secucode = '%s' and report_date in %s and freq = %s
                    """ % (secucode, str(tuple(report_dates)).replace(',)', ')'), report_type), del_data=True)

    return {'if_success': 'success'}


if __name__ == '__main__':
    df = sync_fund_preference(request_id=111, type=111)