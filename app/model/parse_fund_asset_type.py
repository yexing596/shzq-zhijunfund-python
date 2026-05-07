# 20210302-psy
# fund_asset_type表入库代码，智能组合模块中用于确认基金所属的资产类型：偏股型、偏债型、贵金属、货币市场基金、其它
# 描述见 基金资产配置分类库表逻辑.doc


import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger
from app.repository.fund_information import get_all_funds
# from app.repository.fund_manager_type_topsis import get_current_manager_type, get_current_manager_type_by_codes

def save_fund_asset_type(request_id, type):
    df = get_all_funds()
    df["asset_type"] = None

    df.loc[df['first_class_type'] == '股票基金', 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '混合基金') & (df['third_class_type'] == '偏股混合基金'), 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '混合基金') & (df['third_class_type'] == '灵活配置混合基金'), 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '混合基金') & (df['third_class_type'] == '港股通混合基金'), 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '混合基金') & (df['third_class_type'] == '标准指数混合基金'), 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '混合基金') & (df['third_class_type'] == '增强指数混合基金'), 'asset_type'] = '偏股型'

    df.loc[(df['first_class_type'] == '混合基金') & (df['third_class_type'] == '偏债混合基金'), 'asset_type'] = '偏债型'
    df.loc[df['first_class_type'] == '债券基金', 'asset_type'] = '偏债型'

    df.loc[df['first_class_type'] == '货币市场基金', 'asset_type'] = '货币市场基金'

    df.loc[df['first_class_type'] == 'FOF', 'asset_type'] = '其它'
    df.loc[df['first_class_type'] == 'QDII基金', 'asset_type'] = '其它'
    df.loc[df['first_class_type'] == '其他基金', 'asset_type'] = '其它'
    df.loc[df['first_class_type'] == '已终止', 'asset_type'] = '其它'

    df.loc[(df['first_class_type'] == '封闭式基金') & (df['third_class_type'] == '封闭式股票基金'), 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '封闭式基金') & (df['third_class_type'] == '封闭式混合基金'), 'asset_type'] = '偏股型'
    df.loc[(df['first_class_type'] == '封闭式基金') & (df['third_class_type'] == '封闭式债券基金'), 'asset_type'] = '偏债型'

    # # 有分类数据的
    df = df.loc[df['asset_type'].notna(), :]
    # 准备入库
    df.drop('InnerCode', axis=1, inplace=True)
    df.columns = ['secucode', 'maincode', 'name_abbr', 'start_date', 'listed_state',
                  'first_class_type', 'second_class_type','third_class_type', 'asset_type']

    df = df.drop_duplicates(subset=['secucode','asset_type'])

    DbHandleUtil.save('fund_asset_type', df, 'zhijunfund')
    logger.info("fund_asset_type_finished")
    return df

if __name__ == '__main__':
    n = save_fund_asset_type()
