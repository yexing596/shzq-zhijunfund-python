import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.qdii_assetallocation import get_last_qdiiassetallocation
from app.repository.MF_QDIIAssetAllocation import get_qdii_assetallocation_by_date, get_qdii_assetallocation_by_fund, \
    get_updated_dates
from app.utils import *
from app.common.log import logger

def redefine_qdii_asset_type(df):

    asset_type_dict = {10: '股票及存托凭证', 30: '固定收益', 10015: '基金', 40: '金融衍生品',
                       50: '买入返售金融资产', 10089: '银行存款', 10075: '货币市场工具',
                       10090: '其他资产'}
    df['asset_type'] = df.asset_type_code.map(asset_type_dict)
    return df


def sync_qdii_assetallocation(request_id, type):
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        max_updatetime = get_max_updatetime(secucode, table_name='qdii_assetallocation')
        # last_assetallocation = get_last_qdiiassetallocation(secucode)
        if max_updatetime.empty:
            df = get_qdii_assetallocation_by_fund(main_innercodes)
            if not df.empty:
                df = redefine_qdii_asset_type(df)
                df['secucode'] = secucode
                DbHandleUtil.save('qdii_assetallocation', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            updated_dates = get_updated_dates(main_innercodes, max_updatetime)
            if not updated_dates.empty:
                dates = updated_dates['report_date'].tolist()
                df = get_qdii_assetallocation_by_date(main_innercodes, dates)
                if not df.empty:
                    df = redefine_qdii_asset_type(df)
                    df['secucode'] = secucode
                    DbHandleUtil.save('qdii_assetallocation', df, 'zhijunfund', ext_sql="""
                    delete from qdii_assetallocation 
                    where secucode = '%s' 
                    and report_date in %s""" % (secucode, str(tuple(dates)).replace(',)', ')')), del_data=True)

    return {'if_success': 'sucess'}