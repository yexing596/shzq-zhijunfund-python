import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_keystock import *
from app.repository.MF_BondCreditGrading import get_bondrating_by_date, get_bondrating_by_fund, get_updated_dates,\
    get_bondrating_by_fof, get_bondrating_by_fof_and_dates
from app.utils import *
from app.common.log import logger
from app.repository.fund_type import get_all_funds_type


def sync_fund_bondrating(request_id, type):
    funds = get_all_hist_funds()
    # funds = funds[funds['secucode']=='014617']
    hist_converts = get_all_hist_convert()
    tablename = 'fund_bondrating'
    fund_types = get_all_funds_type()
    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        fund_type = fund_types[fund_types['secucode'] == secucode]
        if fund_type.empty:
            continue
        fund_first_type = fund_type['first_class_type'].iloc[0]
        max_updatetime = get_max_updatetime(secucode, tablename)  # day1,上一次更新日期
        # if not max_updatetime.empty:
        #     print (secucode,innercode)
        if max_updatetime.empty:
            if fund_first_type != 'FOF':
                # info_date,report_date,rating_type,bond_rating,market_value,ratio_nv
                df = get_bondrating_by_fund(main_innercodes)
            else:
                df = get_bondrating_by_fof(main_innercodes)
            if not df.empty:
                df['secucode'] = secucode
                DbHandleUtil.save('fund_bondrating', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            updated_dates = get_updated_dates(main_innercodes, max_updatetime)  # 找这次需要更新的update_date
            if not updated_dates.empty:
                dates = updated_dates['report_date'].tolist()  # 处理成list
                if fund_first_type != 'FOF':
                    df = get_bondrating_by_date(main_innercodes, dates)  # 用innercode and 需要更新的report date 提取信息
                else:
                    df = get_bondrating_by_fof_and_dates(main_innercodes, dates)
                if not df.empty:
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_bondrating', df, 'zhijunfund', ext_sql="""
                    delete from fund_bondrating
                    where secucode = '%s' 
                    and report_date in %s""" %
                    (secucode, str(tuple(dates)).replace(',)', ')')), del_data=True)

    return {'if_success': 'sucess'}

if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_fund_bondrating(request_id, type)




