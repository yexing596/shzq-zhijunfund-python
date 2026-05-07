import pandas as pd
import numpy as np
import statsmodels.api as sm
import datetime as dt
from app.utils import *
from app.common.log import logger
from sklearn.linear_model import LinearRegression
from scipy.stats import linregress


# 累计收益率
def calculate_interval_return(asset_return):
    '''
    :param r: 收益率序列
    :return: 累计收益
    '''
    interval_return = (np.exp(asset_return.cumsum()) - 1).iloc[-1]
    return interval_return


def calculate_annual_return(asset_return, day_num):
    if day_num != 0:
        annual_return = (1 + calculate_interval_return(asset_return)) ** (1 / (day_num / 365)) - 1
    else:
        annual_return = np.nan
    return annual_return

def calculate_annual_return_priv(asset_return_single, day_num):
    if day_num != 0:
        annual_return = (1 + asset_return_single) ** (1 / (day_num / 365)) - 1
    else:
        annual_return = np.nan
    return annual_return

def calculate_ex_return(asset_return, index_return):
    interval_return1 = calculate_interval_return(asset_return)
    interval_return2 = calculate_interval_return(index_return)

    return interval_return1 - interval_return2

def calculate_ex_return_priv(asset_return_single, index_return):
    #interval_return1 = calculate_interval_return(asset_return)
    interval_return2 = calculate_interval_return(index_return)

    return asset_return_single - interval_return2


def calculate_ex_annual_return(asset_return, index_return, day_num):
    if day_num != 0:
        ex_annual_return_1 = calculate_annual_return(asset_return, day_num)
        ex_annual_return_2 = calculate_annual_return(index_return, day_num)
        ex_annual_return = ex_annual_return_1 - ex_annual_return_2
    else:
        ex_annual_return = np.nan
    return ex_annual_return

def calculate_ex_annual_return_priv(asset_return_single, index_return, day_num):
    if day_num != 0:
        ex_annual_return_1 = calculate_annual_return_priv(asset_return_single, day_num)
        ex_annual_return_2 = calculate_annual_return(index_return, day_num)
        ex_annual_return = ex_annual_return_1 - ex_annual_return_2
    else:
        ex_annual_return = np.nan
    return ex_annual_return

def calculate_kurtosis(asset_return):
    kurtosis = (np.exp(asset_return) - 1).kurt()

    return kurtosis


def calculate_ex_kurtosis(asset_return, index_return):
    ex_kurtosis = (np.exp(asset_return) - np.exp(index_return)).kurt()

    return ex_kurtosis


def calculate_skewness(asset_return):
    skewness = (np.exp(asset_return) - 1).skew()
    return skewness


def calculate_ex_skewness(asset_return, index_return):
    ex_skewness = (np.exp(asset_return) - np.exp(index_return)).skew()
    return ex_skewness


def calculate_positive_ratio(asset_return):
    p = [i for i in asset_return if i > 0]
    positive_ratio = len(p) / len(asset_return)
    return positive_ratio


def calculate_ex_positive_ratio(asset_return, index_return):
    ex_return = asset_return - index_return
    p = [i for i in ex_return if i > 0]
    ex_positive_ratio = len(p) / len(ex_return)
    return ex_positive_ratio


def calculate_alpha_and_beta(asset_return, index_return, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:
            multiplier = 250
        rf = interestc / multiplier
        y = np.exp(asset_return) - 1 - rf
        x = np.exp(index_return) - 1 - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        alpha = model.params[0]
        alpha = multiplier * alpha
        if len(model.params) > 1 and len(y) > 1:
            beta = model.params[1]
        else:
            beta = np.nan
    else:
        alpha = np.nan
        beta = np.nan
    return alpha, beta

def calculate_alpha_and_beta_single(asset_return, index_return, interest_return,freq):

    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:
            multiplier = 250

        y = np.exp(asset_return) - 1 - interest_return
        x = np.exp(index_return) - 1 - interest_return

        #x_data = np.array(x)
        #y_data = np.array(y)

        #beta, alpha, r_value, p_value, std_err = linregress(x_data, y_data)

        x = sm.add_constant(x)
        x.columns = ['const', 'index_return']
        model = sm.OLS(y, x).fit()
        alpha = model.params[0]
        alpha = multiplier * alpha
        if len(model.params) > 1 and len(y) > 1:
          beta = model.params[1]
        else:
          beta = np.nan
    else:
        alpha = np.nan
        beta = np.nan
    return alpha, beta

def calculate_sharpe_ratio(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:
            multiplier = 250
        annualized_return = multiplier * asset_return.mean()
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
        sharpe_ratio = (annualized_return - 0.03) / annualized_vol
    else:
        sharpe_ratio = np.nan
    return sharpe_ratio


def calculate_information_ratio(asset_return, index_return, freq):
    if len(asset_return) > 0 and len(index_return) > 0:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:
            multiplier = 250
        active_return = np.exp(asset_return) - np.exp(index_return)
        tracking_error = (active_return.std(ddof=1)) * np.sqrt(multiplier)
        asset_annualized_return = multiplier * asset_return.mean()
        index_annualized_return = multiplier * index_return.mean()
        information_ratio = (asset_annualized_return
                             - index_annualized_return) / tracking_error
    else:
        information_ratio = np.nan
    return information_ratio


def calculate_sortino_ratio(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:
            multiplier = 250
        target_return = 0.03 / multiplier
        downside_return = np.exp(asset_return) - 1 - target_return
        downside_return[downside_return > 0] = 0
        downside_volatility = downside_return.std(ddof=1) * np.sqrt(multiplier)
        annualized_return = multiplier * asset_return.mean()
        sortino_ratio = (annualized_return - 0.03) / downside_volatility
    else:
        sortino_ratio = np.nan
    return sortino_ratio


def calculate_treynor_ratio(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        rf = 0.03 / multiplier
        if len(asset_return[asset_return.values != 0]) == 0:
            return np.nan
        y = np.exp(asset_return) - 1 - rf
        x = np.exp(index_return) - 1 - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1 and len(y) > 1:
            beta = model.params[1]
        else:
            return np.nan
        annualized_return = multiplier * asset_return.mean()
        treynor_ratio = (annualized_return - 0.03) / beta
    else:
        treynor_ratio = np.nan
    return treynor_ratio


def calculate_jensens_alpha(asset_return, index_return, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == '周':
            interest = (1 + interestc) ** (1 / 52) - 1
            multiplier = 52
        elif freq == '月':
            interest = (1 + interestc) ** (1 / 12) - 1
            multiplier = 12
        else:
            interest = (1 + interestc) ** (1 / 250) - 1
            multiplier = 250
        rf = interestc / multiplier
        y = np.exp(asset_return) - 1 - rf
        x = np.exp(index_return) - 1 - rf
        x = sm.add_constant(x)
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1 and len(y) > 1:
            beta = model.params[1]
        else:
            return np.nan
        # beta = model.params['index_return']
        #asset_annualized_return = asset_return.mean()
        #index_annualized_return = index_return.mean()
        asset_annualized_return = (np.exp(asset_return) - 1).mean()
        index_annualized_return = (np.exp(index_return) - 1).mean()

        jensens_alpha = ((asset_annualized_return - interest) - (beta * (index_annualized_return - interest))) * \
                        multiplier
        # jensens_alpha = asset_annualized_return \
        #                 - (0.03 + beta * (index_annualized_return - 0.03))
    else:
        jensens_alpha = np.nan
    return jensens_alpha

def calculate_jensens_alpha_single_simple(asset_return, index_return,interest_return, freq):

    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == '周':
            multiplier = 52
        elif freq == '月':
            multiplier = 12
        else:
            multiplier = 250

        y = asset_return- interest_return
        x = index_return - interest_return
        x = sm.add_constant(x)
        x.columns = ['const', 'index_return']
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1 and len(y) > 1:
            beta = model.params[1]
        else:
            return np.nan
        # beta = model.params['index_return']
        asset_annualized_return = asset_return.mean()
        index_annualized_return = index_return.mean()
        interest = interest_return.mean()

        jensens_alpha_non = ((asset_annualized_return - interest) - (beta * (index_annualized_return - interest)))
        jensens_alpha = pow(1+jensens_alpha_non, multiplier)-1
        # jensens_alpha = asset_annualized_return \
        #                 - (0.03 + beta * (index_annualized_return - 0.03))
    else:
        jensens_alpha = np.nan
    return jensens_alpha
def calculate_jensens_alpha_single(asset_return, index_return,interest_return, freq):

    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == '周':
            multiplier = 52
        elif freq == '月':
            multiplier = 12
        else:
            multiplier = 250
        asset_return1 = np.exp(asset_return) - 1
        index_return1 = np.exp(index_return) - 1
        y = np.exp(asset_return) - 1 - interest_return
        x = np.exp(index_return) - 1 - interest_return
        x = sm.add_constant(x)
        x.columns = ['const', 'index_return']
        model = sm.OLS(y, x).fit()
        if len(model.params) > 1 and len(y) > 1:
            beta = model.params[1]
        else:
            return np.nan
        # beta = model.params['index_return']
        #asset_annualized_return = asset_return.mean()
        #index_annualized_return = index_return.mean()
        asset_annualized_return = (np.exp(asset_return) - 1).mean()
        index_annualized_return = (np.exp(index_return) - 1).mean()
        interest = interest_return.mean()

        jensens_alpha_non = ((asset_annualized_return - interest) - (beta * (index_annualized_return - interest)))
        jensens_alpha = jensens_alpha_non * multiplier  # 20251017 SP16
        # jensens_alpha = pow(1+jensens_alpha_non, multiplier)-1
        # jensens_alpha = asset_annualized_return \
        #                 - (0.03 + beta * (index_annualized_return - 0.03))
    else:
        jensens_alpha = np.nan
    return jensens_alpha


def calculate_m2(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:
            multiplier = 250
        asset_annualized_return = multiplier * asset_return.mean()
        asset_annualized_vol = (np.exp(asset_return) - 1).std(ddof=1) * np.sqrt(multiplier)
        index_annualized_vol = (np.exp(index_return) - 1).std(ddof=1) * np.sqrt(multiplier)
        m2 = 0.03 + (asset_annualized_return - 0.03) * index_annualized_vol \
             / asset_annualized_vol
    else:
        m2 = np.nan
    return m2


def calculate_winning_rate(asset_return, index_return):
    if not asset_return.empty:
        return_diff = asset_return - index_return
        winning_rate = len(return_diff[return_diff > 0]) / len(return_diff)
    else:
        winning_rate = np.nan
    return winning_rate


def calculate_maximum_drawdown(asset_return):
    if not asset_return.empty:
        # asset_return = asset_return.set_index('EndDate')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        mdd = -underwater.min()
    else:
        mdd = np.nan
    return mdd


def calculate_maximum_return(asset_return):
    if not asset_return.empty:
        running_max = np.maximum.accumulate(asset_return.cumsum())
        maximum_return = (np.exp(running_max) - 1).max()
    else:
        maximum_return = np.nan
    return maximum_return


def calculate_return_to_drawdown(asset_return, day_num):
    annual_return = calculate_annual_return(asset_return, day_num)
    maximum_drawdown = calculate_maximum_drawdown(asset_return)
    if pd.isna(maximum_drawdown):
        return_to_drawdown = np.nan
    else:
        return_to_drawdown = (annual_return - 0.03) / maximum_drawdown
    return return_to_drawdown


def calculate_maximum_drawdown_month_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        month_diff = valley.month - peak.month
        year_diff = valley.year - peak.year
        period_diff = max(12 * year_diff + month_diff, 0)
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_date(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater[underwater.columns[-1]].idxmin()
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = np.nan
    else:
        recovery_date = np.nan
    return recovery_date


def calculate_maximum_drawdown_recovery_months_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = None
        if recovery_date is not None:
            month_diff = recovery_date.month - valley.month
            year_diff = recovery_date.year - valley.year
            period_diff = max(12 * year_diff + month_diff, 0)
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_downside_volatility(asset_return, freq):
    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    else:  # freq == 'daily'
        multiplier = 250
    if not asset_return.empty:
        downside_return = np.exp(asset_return) - 1
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        downside_volatility = downside_volatility * np.sqrt(multiplier)
    else:
        downside_volatility = np.nan
    return downside_volatility

def calculate_downside_volatility_single(asset_return,interest_return, freq):

    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    else:  # freq == 'daily'
        multiplier = 250
    if not asset_return.empty:
        downside_return = np.exp(asset_return) - 1 - interest_return
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return))) ** 0.5  # 计算下行标准差
        downside_volatility = downside_volatility * np.sqrt(multiplier)

    else:
        downside_volatility = np.nan
    return downside_volatility

def calculate_downside_beta(fund_benchmark):
    asset_return = fund_benchmark['fund_return']
    index_return = fund_benchmark['index_return']
    interest_return = fund_benchmark['weeklyrate_s']

    if not asset_return.empty:
        fund_benchmark['ex_asset_return'] = fund_benchmark['fund_return'] - fund_benchmark['weeklyrate_s']
        fund_benchmark['ex_index_return'] = fund_benchmark['index_return'] - fund_benchmark['weeklyrate_s']
        res = fund_benchmark[fund_benchmark['ex_index_return'] < 0]
        covariance_v =res.cov().at['ex_asset_return','ex_index_return']
        var_v = res['ex_index_return'].var()

        beta = covariance_v/var_v

    else:
        beta = np.nan
    return beta

def calculate_shape(asset_return, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03

    if freq == '周':
        interest = (1 + interestc) ** (1 / 52) - 1
        nmbs = np.sqrt(52)
    elif freq == '月':
        interest = (1 + interestc) ** (1 / 12) - 1
        nmbs = np.sqrt(12)
    else:
        interest = (1 + interestc) ** (1 / 250) - 1
        nmbs = np.sqrt(250)
    if not asset_return.empty:
        annualized_vol = (np.exp(asset_return) - 1).std(ddof=1)
        annualized_mean = (np.exp(asset_return) - 1).mean()
        sharpe = ((annualized_mean-interest) / annualized_vol) * nmbs
    else:
        sharpe = np.nan
    return sharpe

def calculate_shape_mf(asset_return, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03

    if freq == '周':
        interest = (1 + interestc) ** (1 / 52) - 1
        nmbs = np.sqrt(52)
    elif freq == '月':
        interest = (1 + interestc) ** (1 / 12) - 1
        nmbs = np.sqrt(12)
    else:
        interest = (1 + interestc) ** (1 / 250) - 1
        nmbs = np.sqrt(250)
    if not asset_return.empty:
        annualized_vol = asset_return.std(ddof=1)
        annualized_mean = asset_return.mean()
        sharpe = (annualized_mean-interestc) / annualized_vol
    else:
        sharpe = np.nan
    return sharpe

def calculate_treynor(asset_return, beta, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03

    if freq == '周':
        interest = (1 + interestc) ** (1 / 52) - 1
        multiplier = 52
    elif freq == '月':
        interest = (1 + interestc) ** (1 / 12) - 1
        multiplier = 12
    else:
        interest = (1 + interestc) ** (1 / 250) - 1
        multiplier = 250
    if len(asset_return) > 0:
        asset_mean = (np.exp(asset_return) - 1).mean()
        treynor = ((asset_mean - interest) / beta) * multiplier
    else:
        treynor = np.nan
    return treynor

def calculate_treynor_single(asset_return, beta,interest_return, freq):

    if freq == '周':
        multiplier = 52
    elif freq == '月':
        multiplier = 12
    else:
        multiplier = 250
    if len(asset_return) > 0:
        asset_mean = (np.exp(asset_return) - 1).mean()
        interest_mean = interest_return.mean()
        treynor = ((asset_mean - interest_mean) / beta) * multiplier
    else:
        treynor = np.nan
    return treynor

def calculate_sortino(asset_return, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03
    if freq == '周':
        interest = (1 + interestc) ** (1 / 52) - 1
        nmbs = np.sqrt(52)
    elif freq == '月':
        interest = (1 + interestc) ** (1 / 12) - 1
        nmbs = np.sqrt(12)
    else:
        interest = (1 + interestc) ** (1 / 250) - 1
        nmbs = np.sqrt(250)
    if not asset_return.empty and len(asset_return) > 1:
        downside_return = np.exp(asset_return) - 1
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        annualized_mean = (np.exp(asset_return) - 1).mean()
        sortino = ((annualized_mean-interest) / downside_volatility) * nmbs
    else:
        sortino = np.nan
    return sortino

def calculate_ex_downside_volatility(asset_return, index_return, freq, interests=False):
    if interests:
        interestc = interests
    else:
        interestc = 0.03
    if freq == 'weekly':
        multiplier = 52
    elif freq == 'monthly':
        multiplier = 12
    else:  # freq == 'daily'
        multiplier = 250
    target_return = interestc / multiplier
    if not asset_return.empty:
        ex_return = np.exp(asset_return) - np.exp(index_return)
        downside_return = ex_return - target_return
        squared_returns = (downside_return[downside_return < 0]) ** 2  # 将负值的收益率取平方
        sum_squared_returns = squared_returns.sum()  # 平方收益率的和
        downside_volatility = (sum_squared_returns / (len(asset_return) - 1)) ** 0.5  # 计算下行标准差
        downside_volatility = downside_volatility * np.sqrt(multiplier)
    else:
        downside_volatility = np.nan
    return downside_volatility


def calculate_historical_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        hist_var = np.quantile(np.exp(asset_return) - 1, cutoff, interpolation='lower')
    else:
        hist_var = np.nan
    return -hist_var


def calculate_conditional_var(asset_return, cutoff=0.05):
    if len(asset_return) > 24:
        var = np.quantile(np.epx(asset_return) - 1, cutoff, interpolation='lower')
        conditional_var = asset_return[asset_return <= var].mean()
    else:
        conditional_var = np.nan
    return -conditional_var


def calculate_annualized_volatility(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        annualized_vol = (np.exp(asset_return) - 1).std(ddof=1) * np.sqrt(multiplier)
    else:
        annualized_vol = np.nan
    return annualized_vol

def calculate_volatility(asset_return):
    if not asset_return.empty:
        volatility = (np.exp(asset_return) - 1).std(ddof=1)
    else:
        volatility = np.nan
    return volatility

def calculate_annualized_volatility_mf(asset_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        annualized_vol = asset_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        annualized_vol = np.nan
    return annualized_vol
def calculate_volatility_mf(asset_return):
    if not asset_return.empty:
        volatility = asset_return.std(ddof=1)
    else:
        volatility = np.nan
    return volatility

def calculate_ex_annualized_volatility(asset_return, index_return, freq):
    if not asset_return.empty:
        if freq == 'weekly':
            multiplier = 52
        elif freq == 'monthly':
            multiplier = 12
        else:  # freq == 'daily'
            multiplier = 250
        ex_return = np.exp(asset_return) - np.exp(index_return)
        ex_annualized_vol = ex_return.std(ddof=1) * np.sqrt(multiplier)
    else:
        ex_annualized_vol = np.nan
    return ex_annualized_vol


def calculate_tracking_error(asset_return, index_return, freq):
    if len(asset_return) > 1 and len(index_return) > 1:
        if freq == '周':
            multiplier = 52
        elif freq == '月':
            multiplier = 12
        else:
            multiplier = 250

        asset_return_1 = (np.exp(asset_return) - 1) - (np.exp(index_return) - 1)
        asset_return = asset_return_1.sum() / len(asset_return_1)
        dats = (1 / (len(asset_return_1) - 1) * (asset_return_1 - asset_return) ** 2).sum()
        tracking_error = np.sqrt(dats) * np.sqrt(multiplier)
    else:
        tracking_error = np.nan
    return tracking_error


def calculate_new_high_num(asset_return):
    if len(asset_return) > 0:
        asset_return = asset_return.cumsum()

        running_max = asset_return.rolling(window=len(asset_return), min_periods=1).max()

        asset_return = asset_return - running_max
        new_record_num = len(asset_return[asset_return == 0])
        return float(new_record_num / len(asset_return))
    else:
        return 0


def calculate_maximum_drawdown_recovery_days_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = None
        if recovery_date is not None:
            d1 = dt.datetime(valley.year, valley.month, valley.day)
            d2 = dt.datetime(recovery_date.year, recovery_date.month, recovery_date.day)
            # 两日期差距
            interval = d2 - d1
            period_diff = interval.days
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_recovery_weeks_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        try:
            recovery_date = underwater[valley:][underwater[valley:] == 0].dropna().index[0]
        except IndexError:
            recovery_date = None
        if recovery_date is not None:
            year_week_num = 52
            week_end_year = recovery_date.year
            week_start_year = valley.year
            week_end_num = int(dt.datetime.strftime(recovery_date, "%W"))
            week_start_num = int(dt.datetime.strftime(valley, "%W"))
            period_diff = (week_end_year - week_start_year) * year_week_num + week_end_num - week_start_num
        else:
            period_diff = np.nan
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_days_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        d1 = dt.datetime(peak.year, peak.month, peak.day)
        d2 = dt.datetime(valley.year, valley.month, valley.day)
        interval = d2 - d1  # 两日期差距
        period_diff = interval.days
    else:
        period_diff = np.nan
    return period_diff


def calculate_maximum_drawdown_weeks_number(asset_return):
    if len(asset_return) > 1:
        asset_return = asset_return.set_index('EndDate')
        asset_return = asset_return.dropna(axis=0, how='any')
        running_max = np.maximum.accumulate(asset_return.cumsum())
        underwater = asset_return.cumsum() - running_max
        underwater = np.exp(underwater) - 1
        valley = underwater.idxmin().iloc[0]
        peak = underwater[:valley][underwater[:valley] == 0].dropna().index[-1]
        year_week_num = 52
        week_end_year = valley.year
        week_start_year = peak.year
        week_end_num = int(dt.datetime.strftime(valley, "%W"))
        week_start_num = int(dt.datetime.strftime(peak, "%W"))
        period_diff = (week_end_year - week_start_year) * year_week_num + week_end_num - week_start_num
    else:
        period_diff = np.nan
    return period_diff
