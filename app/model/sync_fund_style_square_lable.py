import pandas as pd
import numpy as np
import datetime
import math
from app.model.basic_func import *
from app.repository.fund_style_squared_up import *
from app.repository.fund_style_squared_up_all_stock import *
from app.repository.fund_style_squared_up_bond import *
from app.utils import *
from app.common.log import logger

def quantity_split(source_data,sql_name):
    # 获取总共多少条数据
    count = len(source_data)
    # 需要进行遍历的次数，向上取整
    row = math.ceil(count/20000)
    # 遍历生成数据文件
    logger.info(source_data.columns.tolist())
    logger.info('数据库：{},个数：{}'.format(sql_name, count))
    for i in range(row):
        logger.info((20000 * i, 20000 * (i+1)))
        df = source_data[20000 * i: 20000 * (i+1)]
        DbHandleUtil.save(sql_name, df, 'zhijunfund', ext_sql=None,
                          del_data=False)

def get_style_square_lable(df):
    df = df[df['ratios'] >= 0.5]
    if len(df) >= 2:
        square_lable = '均衡'
    elif len(df) == 0:
        square_lable = '均衡'
    else:
        try:
            square_lable = df['S1'].iloc[0].replace('型', '')
        except:
            square_lable = df['S2'].iloc[0].replace('型', '')
    return square_lable

def sync_fund_style_square_lable(init=False):
    if not init:
        stock_time = get_stock_max_update_time()
        stock_time_0 = get_stock_max_update_time_0()
        bood_time = get_bond_max_update_time()
    else:
        stock_time = pd.to_datetime('2000-01-01')
        stock_time_0 = pd.to_datetime('2000-01-01')
        bood_time = pd.to_datetime('2000-01-01')

    logger.info(stock_time)
    logger.info(stock_time_0)
    logger.info(bood_time)

    stock_data_all = get_stock_all_fund_style_label(stock_time)
    if not stock_data_all.empty:
        port_type = 1
        get_drop_duplicates_data(stock_data_all, port_type, 'fund_stock_style_label')

    stock_data = get_stock_fund_style_label(stock_time_0)
    if not stock_data.empty:
        port_type = 0
        get_drop_duplicates_data(stock_data, port_type, 'fund_stock_style_label')


    bood_data = get_bond_fund_style_label(bood_time)
    if not bood_data.empty:
        port_type = 0
        get_drop_duplicates_data(bood_data, port_type, 'fund_bond_style_label')


    return {'if_success': 'sucess'}

def get_drop_duplicates_data(data, port_type, sql_name):
    data['S1'] = data['style'].map(lambda x: x.split('-')[0])
    data['S2'] = data['style'].map(lambda x: x.split('-')[1])
    d1 = data.groupby(['maincode', 'report_date', 'S1'])['ratio'].sum().rename('ratios').reset_index()
    d2 = data.groupby(['maincode', 'report_date', 'S2'])['ratio'].sum().rename('ratios').reset_index()
    fund_size_label = d1.groupby(['maincode', 'report_date']).apply(get_style_square_lable).rename(
        'size_label').reset_index()
    fund_style_label = d2.groupby(['maincode', 'report_date']).apply(get_style_square_lable).rename(
        'style_label').reset_index()
    df_line = pd.merge(fund_size_label, fund_style_label, on=['maincode', 'report_date'], how='inner')
    df_line['style'] = df_line['size_label'] + '-' + df_line['style_label']
    df_line = df_line[['maincode', 'report_date', 'style']]

    if sql_name == 'fund_stock_style_label':
        df_line['port_type'] = port_type

    quantity_split(df_line, sql_name)


    logger.info('succeed {}'.format(sql_name))


if __name__ == '__main__':
    print('V')
    sync_fund_style_square_lable()

