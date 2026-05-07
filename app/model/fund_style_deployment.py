import pandas as pd
import numpy as np
from dateutil.relativedelta import relativedelta
import datetime

from app.repository.fund_type import get_fund_type
from app.repository.fund_keystock import get_fund_keystocks_by_date
from app.repository.fund_stockdetail import get_fund_stockdetails_by_date
from app.repository.SHZQ_StockTagChange import *
from app.repository.fund_style_squared_up_all_stock import get_latest_fund_stock_style_date
from app.utils import *
from app.common.log import logger
from app.model.basic_func import get_top10_keyassets
from app.model.sync_fund_industryallocation import get_key_stocks_by_fof_and_dates, get_stockdetail_by_fof_and_dates
from app.model.basic_func import *


def modify_stock_style(df):
    df1 = df[df['StockTagCode'].isin([10001, 10002, 10003])]
    df2 = df[df['StockTagCode'].isin([10101, 10102, 10103])]
    df1 = df1.rename(columns={'StockTagCode': 'size_label'})
    df2 = df2.rename(columns={'StockTagCode': 'style_label'})
    df = pd.merge(df1, df2, on='stock_innercode', how='outer')
    df['size_label'] = df['size_label'].fillna(10002)
    df['style_label'] = df['style_label'].fillna(10103)
    size_dict = {10001: '大盘', 10002: '中盘', 10003: '小盘'}
    df['size_label'] = df.size_label.map(size_dict)
    style_dict = {10101: '成长', 10102: '平衡', 10103: '价值'}
    df['style_label'] = df.style_label.map(style_dict)
    df['Style'] = df['size_label'] + '-' + df['style_label'] + '型'
    df = df[['stock_innercode', 'Style']]
    return df


def get_fund_stock_style_by_date(port_type, date):
    date = date + relativedelta(days=-1)
    funds = get_fund_type()
    # funds = funds[funds['SecuCode'].isin(['018303', '013825'])]
    funds = funds[~funds.first_class_type.isin(['货币市场基金'])]
    fund_codes = funds['SecuCode'].unique().tolist()

    if port_type == 0:
        fund_stock_port = get_fund_keystocks_by_date(fund_codes, date)

    else:
        fund_stock_port = get_fund_stockdetails_by_date(fund_codes, date)

    fund_stock_port = fund_stock_port.dropna(subset=['stock_innercode'])
    stock_codes = fund_stock_port['stock_innercode'].unique().tolist()
    if len(stock_codes) == 0:
        return pd.DataFrame()
    stock_styles = get_stock_styles_by_date(stock_codes, date)
    # stock_styles = modify_stock_style(stock_styles)
    fund_stock_port = fund_stock_port.merge(stock_styles, on='stock_innercode', how='left')
    fund_stock_port = fund_stock_port.dropna()
    fund_stock_ratio = fund_stock_port.groupby('secucode')['ratio_nv'].sum().reset_index()
    fund_stock_ratio = fund_stock_ratio.rename(columns={'ratio_nv': 'ratio_sum'})
    fund_stock_port = fund_stock_port.merge(fund_stock_ratio, on='secucode', how='left')
    fund_stock_port['Ratio'] = fund_stock_port['ratio_nv']/fund_stock_port['ratio_sum']
    fund_style_ratio = fund_stock_port.groupby(['secucode', 'Style'])['Ratio'].sum().reset_index()
    fund_style_ratio['EndDate'] = date
    fund_style_ratio = fund_style_ratio.rename(columns={'secucode': 'SecuCode'})

    # fund_style_ratio['Style'] = fund_style_ratio['Style'].apply(lambda x: x.replace('型', '') if '型' in x else x)
    # fund_style_ratio = pd.merge(fund_style_ratio, funds[['SecuCode', 'InnerCode', 'MainCode']], on='SecuCode', how='left')
    secucodes = fund_style_ratio['SecuCode'].unique().tolist()
    label_df = pd.DataFrame({'Style': len(secucodes) * ['大盘-成长', '中盘-成长', '小盘-成长', '大盘-价值', '中盘-价值', '小盘-价值',
                                      '大盘-平衡', '中盘-平衡', '小盘-平衡'],
                             'SecuCode': np.repeat(secucodes, 9)})
    label_df = label_df.merge(funds[['SecuCode', 'InnerCode', 'MainCode']], on='SecuCode', how='left')
    label_df['EndDate'] = date
    if not fund_style_ratio.empty:
        fund_style_ratio = fund_style_ratio[['SecuCode', 'Style', 'Ratio']].merge(label_df, on=['SecuCode', 'Style'],
                                                                                  how='right')
        fund_style_ratio['Ratio'] = fund_style_ratio['Ratio'].fillna(0)
        fund_style_ratio = fund_style_ratio.sort_values(by=['SecuCode', 'Ratio'], ascending=[True, False])
        fund_style_ratio = fund_style_ratio.reset_index(level=0, drop=True)
    # fund_style_ratio['port_type'] = port_type

    return fund_style_ratio


def define_fund_stock_style(request_id, type, init=False):

    # 当天的日期
    port_types = [0, 1]
    for port_type in port_types:
        this_year = int(str(datetime.datetime.today())[:4])
        this_month = int(str(datetime.datetime.today())[5:7])
        year = range(2010, this_year)
        history = list()
        if port_type == 0:
            for i in year:
                for j in ['-01-01', '-04-01', '-07-01', '-10-01']:
                    history.append(str(i) + j)
            history.pop(0)
            history.append(str(this_year) + '-01-01')
            if this_month >= 4:
                history.append(str(this_year) + '-04-01')
            if this_month >= 7:
                history.append(str(this_year) + '-07-01')
            if this_month >= 10:
                history.append(str(this_year) + '-10-01')
        else:
            for i in year:
                for j in ['-01-01', '-07-01']:
                    history.append(str(i) + j)
            history.pop(0)
            history.append(str(this_year) + '-01-01')
            if this_month >= 7:
                history.append(str(this_year) + '-07-01')
        history = pd.to_datetime(history)
        last_date = get_latest_fund_stock_style_date(port_type)
        if not init:
            if not last_date.empty:
                last_date = last_date['end_date'].iloc[0]
                history = history[history > last_date]
        for day in history:
            logger.info('define fund stock style of %s' % day)
            df = get_fund_stock_style_by_date(port_type, day)
            if not df.empty:
                if port_type == 0:
                    DbHandleUtil.save('fund_style_squared_up', df, 'zhijunfund')
                else:
                    DbHandleUtil.save('fund_style_squared_up_all_stock', df, 'zhijunfund')

    # out = pd.concat(stock_style_history_cell)

    return {'if_success': 'success'}


if __name__ == '__main__':
    df = define_fund_stock_style(request_id=111, type=111, init=False)
    print('V')