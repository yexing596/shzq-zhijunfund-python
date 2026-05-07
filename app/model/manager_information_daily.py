import numpy as np
import pandas as pd
from app.repository import MF_PersonalInfo as MF_PI
from app.repository.manager_funds import get_funds_all
from app.repository.index_daily_quote import get_indexes_data
from datetime import datetime
from app.utils import *


def get_manager_information():

    base_info = MF_PI.get_manager_base_info()
    funds_all = get_funds_all()
    index_data = get_indexes_data(['000300'], funds_all['AccessionDate'].min(), datetime.now())
    current_date = pd.Timestamp(datetime.now().date())

    def my_use(data_per):
        result = dict({})
        temp = data_per[data_per['DimissionDate'].isnull()].sort_values('Performance', ascending=False)
        if len(temp) == 0:
            temp = data_per[data_per['DimissionDate'] == data_per['DimissionDate'].max()]\
                .sort_values('Performance', ascending=False)
            result['ListedState'] = 0
            result['funds_under_management'] = 0
            result['size'] = np.nan
            result['size_no_MF'] = np.nan
        else:
            result['ListedState'] = 1
            # 20240723 统计口径为已成立未终止的基金
            result['funds_under_management'] = len(temp[(temp['StartDate'] <= current_date) &
                                                        ((temp['expire_date'] > current_date) |
                                                         (temp['expire_date'].isnull()))]['maincode'].unique())
            result['size'] = temp[(temp['StartDate'] <= current_date) &
                                  ((temp['expire_date'] > current_date) |
                                  (temp['expire_date'].isnull()))]['size'].sum()
            result['size_no_MF'] = temp[(temp['first_class_type'] != '货币市场基金') &
                                        (temp['StartDate'] <= current_date) &
                                        ((temp['expire_date'] > current_date) |
                                        (temp['expire_date'].isnull()))]['size'].sum()
        result['company'] = temp['company'].iloc[0]
        result['company_simple'] = temp['company_simple'].iloc[0]
        result['company_code'] = temp['company_code'].iloc[0]
        #转型前后只算一个产品数量
        result['funds_in_total'] = len(data_per[~data_per['maincode'].str.contains('j', case=False, na=False)]['maincode'].unique())
        rep_use = temp[temp['ManagementTime'] >= 60]

        if len(rep_use) != 0:
            result['represent_fund'] = rep_use['ChiNameAbbr'].iloc[0]
            index_temp = index_data[index_data['TradingDay'] >= rep_use['AccessionDate'].iloc[0]]
            if len(index_temp) != 0:
                start_date = index_temp['TradingDay'].iloc[0]
                end_date = index_temp['TradingDay'].iloc[-1]
                day_num = (end_date - start_date).days + 1
                result['career_annual_return'] = (rep_use['Performance'].iloc[0] + 1) ** (1 / (day_num / 365)) - 1
                result['base_annual_return'] = (index_temp['ClosePrice'].iloc[-1] /
                                                index_temp['ClosePrice'].iloc[0]) ** (1 / (day_num / 365)) - 1
        else:
            result['represent_fund'] = temp['ChiNameAbbr'].iloc[0]
            index_temp = index_data[index_data['TradingDay'] >= temp['AccessionDate'].iloc[0]]
            if len(index_temp) != 0:
                start_date = index_temp['TradingDay'].iloc[0]
                end_date = index_temp['TradingDay'].iloc[-1]
                day_num = (end_date - start_date).days + 1
                result['career_annual_return'] = (temp['Performance'].iloc[0] + 1) ** (1 / (day_num / 365)) - 1
                result['base_annual_return'] = (index_temp['ClosePrice'].iloc[-1] /
                                                index_temp['ClosePrice'].iloc[0]) ** (1 / (day_num / 365)) - 1

        return pd.DataFrame([result])

    manager_information = funds_all.groupby('PersonalCode').apply(my_use)
    manager_information.reset_index(inplace=True)
    del manager_information['level_1']
    manager_information = pd.merge(manager_information, base_info, on='PersonalCode', how='inner')
    DbHandleUtil.save('fund_manager_information', manager_information, 'zhijunfund',
                      ext_sql="""delete from fund_manager_information""")
    return "success"


if __name__ == '__main__':
    print(123)
    pd.set_option('display.max_columns', None)
    df = get_manager_information()
    print('V')