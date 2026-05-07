import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_bondtype import *
from app.repository.MF_BondPortifolioStru import get_bondstype_by_fund,get_bondstype_by_date,get_updated_dates,\
    get_bondstype_by_fof,get_bondstype_by_fof_and_dates
from app.utils import *
from app.common.log import logger
from app.repository.fund_type import get_all_funds_type


def safe_ratio(group):
    total = group.sum()
    if total == 0:
        return 0
    else:
        return group / total


def sync_fund_bondtype(request_id, type):
    funds = get_all_hist_funds()
    # funds = funds[funds['secucode']=='011696']
    hist_converts = get_all_hist_convert()
    tablename = 'fund_bondtype'
    fund_types = get_all_funds_type()
    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        fund_type = fund_types[fund_types['secucode']==secucode]
        if fund_type.empty:
            continue
        fund_first_type = fund_type['first_class_type'].iloc[0]
        max_updatetime = get_max_updatetime(secucode, tablename)  # day1,上一次更新日期
        if max_updatetime.empty:
            if fund_first_type != 'FOF':
                # df中有info_date,report_date,bond_type,market_value,ratio_nv,ratio_bond
                df = get_bondstype_by_fund(main_innercodes)
            else:
                df = get_bondstype_by_fof(main_innercodes)
                df['ratio_bond'] = df.groupby(['secucode', 'report_date'])['market_value'].transform(safe_ratio)
            if not df.empty:
                df['secucode'] = secucode
                DbHandleUtil.save('fund_bondtype', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            updated_dates = get_updated_dates(main_innercodes, max_updatetime)  # 更新的report_date
            if not updated_dates.empty:
                dates = updated_dates['report_date'].tolist()  # 处理成list
                if fund_first_type != 'FOF':
                    df = get_bondstype_by_date(main_innercodes, dates)
                else:
                    df = get_bondstype_by_fof_and_dates(main_innercodes, dates)
                    df['ratio_bond'] = df.groupby(['secucode', 'report_date'])['market_value'].transform(
                        safe_ratio)
                if not df.empty:
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_bondtype', df, 'zhijunfund', ext_sql="""
                                    delete from fund_bondtype
                                    where secucode = '%s' 
                                    and report_date in %s""" %
                                    (secucode, str(tuple(dates)).replace(',)', ')')), del_data=True)

    return {'if_success': 'sucess'}

if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_fund_bondtype(request_id, type)




