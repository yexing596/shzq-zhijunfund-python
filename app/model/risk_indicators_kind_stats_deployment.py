import pandas as pd
import numpy as np
from app.repository.mf_alpha_1 import get_alpha_1
from app.repository.mf_beta_1 import get_beta_1
from app.repository.mf_maximum_drawdown_1 import get_maximum_drawdown_1
from app.repository.mf_sharpe_1 import get_sharpe_1
from app.repository.mf_volatility_1 import get_volatility_1
from app.utils import *
from app.common.log import logger

def get_value(df, col):
    month_period = ['0p25', 0, 1, 3, 6, 12, 24, 36, 60]
    col_lst = [col + '_' + str(i) for i in month_period]
    col_lst = ['EndDate', 'fund_type'] + col_lst
    return df[col_lst]


def save_data():
    # 统计风险指标
    ind_lst = ['alpha', 'beta', 'maximum_drawdown', 'volatility', 'sharpe']
    month_period = ['0p25', 0, 1, 3, 6, 12, 24, 36, 60]
    # 获取alpha
    alpha = get_alpha_1()
    alpha = get_value(alpha, 'alpha')
    alpha_mean = alpha.groupby(['EndDate', 'fund_type']).mean().reset_index()

    # 获取beta
    beta = get_beta_1()
    beta = get_value(beta, 'beta')
    beta_mean = beta.groupby(['EndDate', 'fund_type']).mean().reset_index()
    # 获取maximum_drawdown
    maximum_drawdown = get_maximum_drawdown_1()
    maximum_drawdown = get_value(maximum_drawdown, 'maximum_drawdown')
    maximum_drawdown_mean = maximum_drawdown.groupby(['EndDate', 'fund_type']).mean().reset_index()

    # 获取volatility
    volatility = get_volatility_1()
    volatility = get_value(volatility, 'volatility')
    volatility_mean = volatility.groupby(['EndDate', 'fund_type']).mean().reset_index()

    # 获取夏普率
    sharpe = get_sharpe_1()
    sharpe = get_value(sharpe, 'sharpe')
    sharpe_mean = sharpe.groupby(['EndDate', 'fund_type']).mean().reset_index()

    # 输出入库
    out = alpha_mean.merge(beta_mean, on=['EndDate', 'fund_type'], how='outer')
    out = out.merge(maximum_drawdown_mean, on=['EndDate', 'fund_type'], how='outer')
    out = out.merge(volatility_mean, on=['EndDate', 'fund_type'], how='outer')
    out = out.merge(sharpe_mean, on=['EndDate', 'fund_type'], how='outer')
    out = out[out['EndDate'] == out['EndDate'].mode().values[0]]
    fund_type_list = out['fund_type'].tolist()
    end_date = out['EndDate'].iloc[0]
    ret = list()
    for p in month_period:
        p = str(p)
        col_list = [i + '_' + p for i in ind_lst]
        if set(col_list) & set(out.columns) == set(col_list):
            col_list = ['EndDate', 'fund_type'] + col_list
            tmp = out[col_list]
            tmp.columns = ['EndDate', 'fund_type'] + ind_lst
        else:
            tmp = pd.DataFrame({'fund_type': fund_type_list})
            tmp[ind_lst] = pd.DataFrame([[np.nan] * len(ind_lst)], index=tmp.index)
            tmp['EndDate'] = end_date
        tmp['period'] = p
        ret.append(tmp)
    out1 = pd.concat(ret)
    DbHandleUtil.save('fund_risk_indicators_mean', out1)
    return "Success"


if __name__ == '__main__':
    save_data()
