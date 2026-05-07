import pandas as pd
import numpy as np
from app.model.basic_func import *
from app.repository.fund_keystock import *
from app.repository.MF_KeyStockPortfolio import get_key_stocks_by_fund, get_key_stocks_by_date, get_last_date, \
    get_key_stocks_by_fof, get_key_stocks_by_fof_and_date
from app.utils import *
from app.common.log import logger
from app.repository.fund_type import get_all_funds_type



def sync_fund_keystock(request_id, type, init=False):
    #返回所有的基金代码innercode, secucode, maincode, start_date
    funds = get_all_hist_funds()
    # funds = funds[funds['secucode']=='013279']
    logger.info(len(funds))
    # 从fundchange中取innercode, last_innercode, start_date
    hist_converts = get_all_hist_convert()
    fund_types = get_all_funds_type()  # secucode,maincode,first_class_type,listed_state

    for i in np.arange(len(funds)):
        secucode = funds['secucode'].iloc[i]
        logger.info(secucode)
        innercode = funds['innercode'].iloc[i]
        # 先通过hist_converts找出该innercode的所有历史innercode，
        # 然后循环hist_converts从fund_information中获取maininnercode，返回maininnercodes列
        main_innercodes = get_main_innercodes(hist_converts, innercode)
        fund_type = fund_types[fund_types['secucode'] == secucode]
        if fund_type.empty:
            continue
        fund_first_type = fund_type['first_class_type'].iloc[0]
        # 获取最近更新时间
        max_updatetime = get_max_updatetime(secucode, table_name='fund_keystock')
        if init or max_updatetime.empty:
            if fund_first_type != 'FOF':
                # 从MF_KeyStockPortfolio取数据report_date,info_date,info_source,stock_innercode,shares,ratio_nv,market_value
                df = get_key_stocks_by_fund(main_innercodes)
            else:
                df = get_key_stocks_by_fof(main_innercodes)
            if not df.empty:
                # 对日期排序，并用groupby取每个日期ratio_nv前十的数据
                df = get_top10_keyassets(df)
                # 从secumain和hk_secumain获取stock数据
                # 然后获取申万股票分类
                df = combine_keystock_info(df, standard=38)  # 添加了stock_code,stock_abb,industry
                # 计算shares_changes
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='stock_code', port_type=0)
                df = fill_fund_stock_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                                   asset_name='stock_code', port_type=0)
                df['secucode'] = secucode
                DbHandleUtil.save('fund_keystock', df, 'zhijunfund')
        else:
            max_updatetime = max_updatetime['update_time'].iloc[0]
            # 获取MF_KeyStockPortfolio中maininnercode的XGRQ大于max_updatetime的最小report_date的前一个report_date
            last_date = get_last_date(main_innercodes, max_updatetime)
            if fund_first_type != 'FOF':
                # 获取MF_KeyStockPortfolio中maininnercode的XGRQ大于max_updatetime的keystock数据
                df = get_key_stocks_by_date(main_innercodes, max_updatetime)
            else:
                df = get_key_stocks_by_fof_and_date(main_innercodes, max_updatetime)
            if not df.empty:
                df = get_top10_keyassets(df)
                df = combine_keystock_info(df, standard=38)
                df = fill_shares_changes(df, share_name='shares', share_change='shares_change',
                                         asset_name='stock_code', port_type=0)
                df = fill_fund_stock_ratio_changes(df, share_name='ratio_nv', share_change='ratio_change',
                                                   asset_name='stock_code', port_type=0)
                # 判断是否该基金是否从起始日更新数据
                if not last_date.empty:
                    last_date = last_date['report_date'].iloc[0]
                    df = df[df['report_date'] != last_date]
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_keystock', df, 'zhijunfund',
                                  ext_sql="""delete from fund_keystock 
                                             where secucode = '%s' 
                                             and report_date > '%s'
                                             """ % (secucode, last_date), del_data=True)
                else:
                    df['secucode'] = secucode
                    DbHandleUtil.save('fund_keystock', df, 'zhijunfund',
                                      ext_sql="""delete from fund_keystock 
                                                 where secucode = '%s'
                                                 """ % (secucode), del_data=True)

    return {'if_success': 'sucess'}



if __name__ == '__main__':
    request_id = '111111'
    type = 'rrrrr'
    result = sync_fund_keystock(request_id, type)




