import pandas as pd
import numpy as np
import datetime
from app.model.basic_func import *
from app.repository.fund_change import *
from app.repository.MF_FundTradeInfo import *
from app.utils import *
from app.common.log import logger


def sync_mf_fundtradeinfo():
    funds = get_all_hist_funds()
    hist_converts = get_all_hist_convert()
    dc = hist_converts.set_index("last_innercode")["innercode"].to_dict()
    max_update_time = get_max_update_time()
    logger.info(max_update_time)
    yesterday = datetime.date.today().strftime('%Y-%m-%d')
    if max_update_time < yesterday:
        data = get_fund_trading_info(max_update_time, yesterday)
        data['innercode'] = data['innercode'].replace(dc)
        df = data.merge(funds, on='innercode', how='left')
        dfc = df[['maincode', 'report_date', 'buying_cost', 'selling_income', 'turnover_rate']]
        DbHandleUtil.save('mf_fundtradeinfo', dfc, 'zhijunfund', ext_sql=None,
                          del_data=False)

    return {'if_success': 'sucess'}



if __name__ == '__main__':
    print('V')
    sync_mf_fundtradeinfo()



