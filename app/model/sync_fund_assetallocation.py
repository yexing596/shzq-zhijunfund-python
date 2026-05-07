import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_assetallocation import *
from app.repository.MF_AssetAllocation import get_assetallocation_by_date, get_assetallocation_by_fund, \
    get_updated_dates
from app.utils import *
from app.common.log import logger

def redefine_asset_type(df):

    asset_type_dict = {10020: '股票', 10015: '基金', 10010: '债券', 10040: '资产支持证券',
                       10025: '贵金属', 1009017: '买入返售金融资产', 1000202: '银行存款',
                       10090: '其他资产', 40: '金融衍生品投资'}
    df['asset_type'] = df.asset_type_code.map(asset_type_dict)
    return df


def sync_fund_assetallocation(request_id, type):
    funds = get_all_hist_funds()  # innercode,secucode,maincode,start_date
    hist_converts = get_all_hist_convert()  # innercode,last_innercode,start_date

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='fund_assetallocation')
        # last_assetallocation = get_last_assetallocation(secucode)
        if max_updatetime.empty:
            # report_date,info_date,asset_type_code,market_value,ratio_nv,ratio_asset
            df = get_assetallocation_by_fund(main_innercodes)
            if not df.empty:
                df = redefine_asset_type(df)  # 添加asset_type列
                df['secucode'] = secucode
                DbHandleUtil.save('fund_assetallocation', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            updated_dates = get_updated_dates(main_innercodes, max_updatetime)#updated: report dates in MF_AssetAllocation
            if not updated_dates.empty:
                dates = updated_dates['report_date'].tolist()
                df = get_assetallocation_by_date(main_innercodes, dates)#from MF_AssetAllocation
                if not df.empty:
                    df = redefine_asset_type(df)  # 添加asset_type列
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_assetallocation', df, 'zhijunfund', ext_sql="""
                    delete from fund_assetallocation 
                    where secucode = '%s' and report_date in %s"""
                    % (secucode, str(tuple(dates)).replace(',)', ')')), del_data=True)

    return {'if_success': 'sucess'}
