#! usr/bin/env python3
# -*- coding:utf-8 -*-

from dateutil.relativedelta import relativedelta
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20231127 ETF基金评价指标
# 更新频率: 周度更新——每个自然周后的第二个交易日早上更新截至上一周末的数据
# 范围: ETF


def format_week(d):
    iso_year, iso_week, _ = d.date().isocalendar()
    week_number_str = str(iso_week).zfill(2)
    return f"{iso_year}-{week_number_str}"


# 函数：计算etf基金的跟踪误差及其标准差
def cal_tra_err_std(dict_ret):
    fund_ret = pd.DataFrame(None)
    tra_err_list = []
    for keys in dict_ret:
        fund_ret = pd.concat([fund_ret, dict_ret[keys]], axis=0, ignore_index=True)  # 将按小周期分的收益率序列合并
        tra_err_tmp = np.std(dict_ret[keys]['fund_ret'] - dict_ret[keys]['index_chg'])  # 计算小周期跟踪误差
        tra_err_list.append(tra_err_tmp)  # 将小周期跟踪误差合并至列表
    tra_err = np.std(fund_ret['fund_ret'] - fund_ret['index_chg'])  # 计算收益率的跟踪误差
    tra_err_std = np.std(tra_err_list)  # 计算跟踪误差的标准差

    return [tra_err, tra_err_std]


def calc_tracking_error(df):
    # week_list = df['Week'].unique()
    # df_dict = {}
    # for k in week_list:
    #   df_dict[k] = df[df["Week"] == k]
    # tra_err, tra_err_std = cal_tra_err_std(df_dict)
    tra_err = np.std(df['diff'])  # 计算收益率的跟踪误差
    tra_err_std = np.std(df.groupby(by=["Week"]).agg(WeekStd=('diff', lambda x: np.std(x)))["WeekStd"])  # 计算跟踪误差的标准差
    return pd.Series({"TrackingError1Y": tra_err, "TrackingErrorStd1Y": tra_err_std})


# 函数：计算etf基金的跟踪误差及其标准差
def calc_1(df):
    df["diff"] = df["fund_ret"] - df["index_chg"]
    df = df.groupby(by=["InnerCode"]).apply(calc_tracking_error).reset_index()
    return df


# 函数：计算etf基金的近一年iopv溢折率及其标准差
def cal_iopv_disc_std(iopv_cls):
    iopv_cls_cp = iopv_cls.copy()
    iopv_cls_cp['iopv_disc'] = (iopv_cls_cp['close'] / iopv_cls_cp['iopv_cls'] - 1) * 100  # 计算etf的iopv溢折率（单位为100%）
    iopv_cls_cp.loc[iopv_cls_cp['iopv_disc'] == np.inf, 'iopv_disc'] = 0  # 将溢折率为inf值的替换为零值
    avg_iopv_disc = np.mean(np.abs(iopv_cls_cp['iopv_disc']))  # 计算iopv溢折率绝对值的平均值
    iopv_disc_std = np.std(iopv_cls_cp['iopv_disc'])  # 计算iopv溢折率的标准差

    return [avg_iopv_disc, iopv_disc_std]


def calc_iopv(df):
    avg_iopv_disc, iopv_disc_std = cal_iopv_disc_std(df)
    return pd.Series({"AvgIOPVDisc1Y": avg_iopv_disc, "IOPVDiscStd1Y": iopv_disc_std})


def calc_2(df):
    df = df.groupby(by=["InnerCode"]).apply(lambda x: calc_iopv(x)).reset_index()
    return df


# 函数：计算etf的年化超额、年化信息比率、年化相对卡玛比率以及周度超额胜率
def calc_ov(year, df):
    data_item = dict()
    df = df.reset_index(drop=True)

    df["fund_ret_1"] = df["fund_ret"] / 100 + 1
    df["index_chg_1"] = df["index_chg"] / 100 + 1
    tmp_df = df.groupby("Week").agg(n1=('fund_ret_1', "prod"), n2=('index_chg_1', "prod")).reset_index()
    m_ov = tmp_df["n1"] - tmp_df["n2"]
    m_ov_prob = np.sum(m_ov > 0) / len(tmp_df)  # 计算周度超额的胜率

    N = df.shape[0]  # 计算基金收益率序列中样本点数量

    ov_ret_y = (np.power(np.prod(df['fund_ret'] / 100 + 1), 252 / N) - np.power(np.prod(df['index_chg'] / 100 + 1), 252 / N)) * 100  # 计算年化超额收益

    tra_err = np.std(df['fund_ret'] - df['index_chg'])  # 计算收益率的跟踪误差
    info_ratio_y = ov_ret_y / (tra_err * np.power(252, 0.5))  # 计算年化信息比率

    # 计算近两年相对最大回撤
    ary_fund_ret = np.array(df['fund_ret_1'])
    ary_index_chg = np.array(df['index_chg_1'])
    ary_tmp = []

    for d in range(0, N):  # 计算相对最大回撤
        wdl = []
        for t in range(d, N):
            wdl.append(np.prod(ary_fund_ret) - np.prod(ary_index_chg))
        ary_tmp.append(np.min(wdl))

    calmar_ratio_y = (np.power(np.prod(ary_fund_ret), 252 / N) - np.power(np.prod(ary_index_chg), 252 / N)) / np.abs(np.min(ary_tmp))  # 计算相对卡玛比率

    data_item[f"OverReturn{year}Y"] = ov_ret_y
    data_item[f"InformationRatio{year}Y"] = info_ratio_y
    data_item[f"CalmarRatio{year}Y"] = calmar_ratio_y
    data_item[f"OverProbability{year}Y"] = m_ov_prob
    return pd.Series(data_item)


# 函数：计算etf的年化超额、年化信息比率、年化相对卡玛比率以及周度超额胜率
def calc_3(year, df):
    df = df.groupby(by=["InnerCode"]).apply(lambda x: calc_ov(year, x)).reset_index()
    return df


def df_format(df):
    # 过滤非法数据
    df = df[~df['TradingDay'].isnull()]
    # 排序
    df = df.sort_values(by=['InnerCode', 'TradingDay'])
    # 格式化周
    df['Week'] = df['TradingDay'].apply(lambda d: format_week(d))
    return df


def format_fund_type(row):
    """
    FundType：
    宽基ETF —— 当TypeCodeLevel2 = 101002，FundTypeCode not in (102020,112020,122020)
    行业主题ETF —— 当TypeCodeLevel2 = 101003，FundTypeCode not in (102020,112020,122020)
    风格策略ETF —— 当TypeCodeLevel2 = 101001，FundTypeCode not in (102020,112020,122020)
    债券ETF —— 当TypeCodeLevel1 = 104
    商品ETF —— 当TypeCodeLevel1 = 103
    货币ETF —— 当TypeCodeLevel1 = 105
    跨境ETF —— 当TypeCodeLevel1 = 102
    增强ETF—— 当TypeCodeLevel1 = 101，FundTypeCode in (102020,112020,122020)
    """
    TypeCodeLevel1 = str(row["TypeCodeLevel1"])
    TypeCodeLevel2 = str(row["TypeCodeLevel2"])
    FundTypeCode = str(row["FundTypeCode"])
    if TypeCodeLevel2 in ["101002"] and FundTypeCode not in ["102020", "112020", "122020"]:
        return "宽基ETF"
    if TypeCodeLevel2 in ["101003"] and FundTypeCode not in ["102020", "112020", "122020"]:
        return "行业主题ETF"
    if TypeCodeLevel2 in ["101001"] and FundTypeCode not in ["102020", "112020", "122020"]:
        return "风格策略ETF"
    if TypeCodeLevel1 in ["104"]:
        return "债券ETF"
    if TypeCodeLevel1 in ["103"]:
        return "商品ETF"
    if TypeCodeLevel1 in ["105"]:
        return "货币ETF"
    if TypeCodeLevel1 in ["102"]:
        return "跨境ETF"
    if TypeCodeLevel1 in ["101"] and FundTypeCode in ["102020", "112020", "122020"]:
        return "增强ETF"
    return None


# 函数：根据etf类别获取计算评价指标的原始数据字段
def get_etf_cal_cols(fund_type, if_eff):
    # 根据etf类别删除不需要的字段
    if fund_type == '宽基ETF':
        cols_tmp = ['InnerCode', 'FundType', 'TrackingError1Y', 'TrackingErrorStd1Y', 'AvgIOPVDisc1Y', 'IOPVDiscStd1Y',
                    'AvgTurnover1Y', 'NetAsset', 'TotalFee', 'OverReturn1Y', 'InformationRatio1Y', 'CalmarRatio1Y', 'OverProbability1Y',
                    'OverReturn2Y', 'InformationRatio2Y', 'CalmarRatio2Y', 'OverProbability2Y']
    elif fund_type == '货币ETF':
        cols_tmp = ['InnerCode', 'FundType', 'AvgTurnover1Y', 'NetAsset', 'TotalFee']
    else:
        if if_eff:
            if fund_type == '债券ETF':
                cols_tmp = ['InnerCode', 'FundType', 'TrackingError1Y', 'TrackingErrorStd1Y', 'AvgTurnover1Y',
                            'NetAsset', 'TotalFee', 'OverReturn1Y', 'InformationRatio1Y', 'CalmarRatio1Y', 'OverProbability1Y', 'OverReturn2Y',
                            'InformationRatio2Y', 'CalmarRatio2Y', 'OverProbability2Y']
            elif fund_type == '增强ETF':
                cols_tmp = ['InnerCode', 'FundType', 'AvgIOPVDisc1Y', 'IOPVDiscStd1Y', 'AvgTurnover1Y', 'NetAsset',
                            'TotalFee', 'OverReturn1Y', 'InformationRatio1Y', 'CalmarRatio1Y', 'OverProbability1Y', 'OverReturn2Y',
                            'InformationRatio2Y', 'CalmarRatio2Y', 'OverProbability2Y']
            else:  # 行业主题ETF、风格策略ETF、跨境ETF、商品ETF
                cols_tmp = ['InnerCode', 'FundType', 'TrackingError1Y', 'TrackingErrorStd1Y', 'AvgIOPVDisc1Y',
                            'IOPVDiscStd1Y', 'AvgTurnover1Y', 'NetAsset', 'TotalFee', 'OverReturn1Y', 'InformationRatio1Y',
                            'CalmarRatio1Y', 'OverProbability1Y', 'OverReturn2Y', 'InformationRatio2Y', 'CalmarRatio2Y', 'OverProbability2Y']
        else:
            if fund_type == '债券ETF':
                cols_tmp = ['InnerCode', 'FundType', 'TrackingError1Y', 'TrackingErrorStd1Y', 'AvgTurnover1Y',
                            'NetAsset', 'TotalFee']
            elif fund_type == '增强ETF':
                cols_tmp = ['InnerCode', 'FundType', 'AvgIOPVDisc1Y', 'IOPVDiscStd1Y', 'AvgTurnover1Y', 'NetAsset',
                            'TotalFee']
            else:  # 行业主题ETF、风格策略ETF、跨境ETF、商品ETF
                cols_tmp = ['InnerCode', 'FundType', 'TrackingError1Y', 'TrackingErrorStd1Y', 'AvgIOPVDisc1Y',
                            'IOPVDiscStd1Y', 'AvgTurnover1Y', 'NetAsset', 'TotalFee']

    return cols_tmp


# 函数：记录计算etf评价得分的加权系数
def set_coef_score_tt(fund_type, if_eff):
    if fund_type in ['宽基ETF']:
        coef_score_tt = [0.1, 0.2, 0.25, 0.25, 0.2]
    elif fund_type in ['货币ETF']:
        coef_score_tt = [0.2, 0.4, 0, 0.4, 0]
    else:
        if if_eff:
            if fund_type in ['行业主题ETF', '风格策略ETF', '跨境ETF', '债券ETF', '商品ETF']:
                coef_score_tt = [0.1, 0.2, 0.25, 0.25, 0.2]
            else:  # 增强ETF
                coef_score_tt = [0.1, 0.3, 0, 0.3, 0.3]
        else:
            if fund_type in ['行业主题ETF', '风格策略ETF', '跨境ETF', '债券ETF', '商品ETF']:
                coef_score_tt = [0.1, 0.3, 0.3, 0.3, 0]
            else:  # 增强ETF
                coef_score_tt = [0.2, 0.4, 0, 0.4, 0]

    return coef_score_tt


# 函数：计算etf指数跟踪能力
def cal_track_abt(score_etf, score_tmpdata):
    score_etf_tmp = score_etf.copy()
    # 跟踪误差、跟踪误差标准差倒序排名
    score_etf_tmp['TrackingError1Y'] = score_tmpdata['TrackingError1Y'].rank(axis=0, ascending=False, pct=True)
    score_etf_tmp['TrackingErrorStd1Y'] = score_tmpdata['TrackingErrorStd1Y'].rank(axis=0, ascending=False, pct=True)

    score_etf_tmp['TrackingAbility'] = 0.5 * score_etf_tmp['TrackingError1Y'] + 0.5 * score_etf_tmp[
        'TrackingErrorStd1Y']  # 计算基金跟踪能力指标

    return score_etf_tmp['TrackingAbility']


# 函数：计算etf交易活跃度
def cal_trade_lqd(score_etf, score_tmpdata):
    score_etf_tmp = score_etf.copy()
    # iopv溢折率、iopv溢折率标准差倒序排名
    score_etf_tmp['AvgIOPVDisc1Y'] = score_tmpdata['AvgIOPVDisc1Y'].rank(axis=0, ascending=False, pct=True)
    score_etf_tmp['IOPVDiscStd1Y'] = score_tmpdata['IOPVDiscStd1Y'].rank(axis=0, ascending=False, pct=True)

    score_etf_tmp['TradeLiquidity'] = 1 / 3 * score_etf_tmp['AvgIOPVDisc1Y'] + 1 / 3 * score_etf_tmp['IOPVDiscStd1Y' \
        ] + 1 / 3 * score_etf_tmp['AvgTurnover1Y']  # 计算基金交易活跃度指标

    return score_etf_tmp['TradeLiquidity']


# 函数：计算etf超额能力评价指标
def cal_ov_ret_abt(score_etf, score_tmpdata):
    score_etf_tmp = score_etf.copy()
    score_etf_tmp['OverReturn1Y'] = score_tmpdata['OverReturn1Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp['InformationRatio1Y'] = score_tmpdata['InformationRatio1Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp['CalmarRatio1Y'] = score_tmpdata['CalmarRatio1Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp['OverProbability1Y'] = score_tmpdata['OverProbability1Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp.loc[score_tmpdata['InformationRatio1Y'] < 0, 'InformationRatio1Y'] = 0  # 将负信息比率的排序值调整为0
    score_etf_tmp.loc[score_tmpdata['CalmarRatio1Y'] < 0, 'CalmarRatio1Y'] = 0  # 将负卡玛比率的排序值调整为0

    score_etf_tmp['OverReturn2Y'] = score_tmpdata['OverReturn2Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp['InformationRatio2Y'] = score_tmpdata['InformationRatio2Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp['CalmarRatio2Y'] = score_tmpdata['CalmarRatio2Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp['OverProbability2Y'] = score_tmpdata['OverProbability2Y'].rank(axis=0, ascending=True, pct=True)
    score_etf_tmp.loc[score_tmpdata['InformationRatio2Y'] < 0, 'InformationRatio2Y'] = 0  # 将负信息比率的排序值调整为0
    score_etf_tmp.loc[score_tmpdata['CalmarRatio2Y'] < 0, 'CalmarRatio2Y'] = 0  # 将负卡玛比率的排序值调整为0

    score_etf_tmp['OverReturnAbility'] = 0.25 * (
                0.3 * score_etf_tmp['OverReturn1Y'] + 0.7 * score_etf_tmp['OverReturn2Y']) + 0.4 * (
                                                     0.15 * score_etf_tmp[ \
                                                 'InformationRatio1Y'] + 0.15 * score_etf_tmp['CalmarRatio1Y'] + 0.35 *
                                                     score_etf_tmp['InformationRatio2Y' \
                                                         ] + 0.35 * score_etf_tmp['CalmarRatio2Y']) + 0.35 * (
                                                     0.4 * score_etf_tmp['OverReturn1Y'] + 0.6 * score_etf_tmp[ \
                                                 'OverReturn2Y'])  # 计算超额能力

    return score_etf_tmp['OverReturnAbility']


# 函数：计算etf交易成本指标
def cal_fee_cost(score_etf, score_tmpdata):
    score_etf_tmp = score_etf.copy()
    score_etf_tmp['CostAbility'] = (max(score_tmpdata['TotalFee']) - score_tmpdata['TotalFee']) / (
                max(score_tmpdata['TotalFee']) - \
                min(score_tmpdata['TotalFee']))  # 计算基金交易成本指标
    # 将费率成本划分档位
    score_etf_tmp.loc[score_etf_tmp['CostAbility'] > 0.6, 'CostAbility'] = 1
    score_etf_tmp.loc[(score_etf_tmp['CostAbility'] > 0.3) & (score_etf_tmp['CostAbility'] <= 0.6), 'CostAbility'] = 0.6
    score_etf_tmp.loc[(score_etf_tmp['CostAbility'] >= 0) & (score_etf_tmp['CostAbility'] <= 0.3), 'CostAbility'] = 0.3

    return score_etf_tmp['CostAbility']


# 函数：计算etf的评价得分
def get_score_etf_tt(score_data, prop_para):
    type_list = ['宽基ETF', '行业主题ETF', '风格策略ETF', '债券ETF', '商品ETF', '货币ETF', '跨境ETF', '增强ETF']

    for t in range(0, len(type_list)):
        num_fund_eff = score_data.loc[(score_data['FundType'] == type_list[t]) & (~score_data['OverReturn2Y'].isnull()), \
                                      score_data.columns].shape[0]  # 计算上市时间满两年的样本数
        # 获取计算评价指标的原始数据字段
        if num_fund_eff >= prop_para:  # 如果两年超额数据样本点数量超过一定阈值，则加入评价指标
            cols_tmp = get_etf_cal_cols(type_list[t], True)
        else:
            cols_tmp = get_etf_cal_cols(type_list[t], False)

        score_tmpdata = score_data.loc[score_data['FundType'] == type_list[t], cols_tmp]

        score_tmpdata.dropna(axis=0, inplace=True)
        score_tmpdata.reset_index(drop=True, inplace=True)
        score_etf = score_tmpdata.loc[:, ['InnerCode', 'FundType']].copy()  # 构建记录排序评价指标的表

        # 计算etf通用的评价指标打分
        score_etf['AvgTurnover1Y'] = score_tmpdata['AvgTurnover1Y'].rank(axis=0, ascending=True, pct=True)  # 换手率顺序排名
        score_etf['NetAssetAbility'] = score_tmpdata['NetAsset'].rank(axis=0, ascending=True, pct=True)  # 净资产顺序排名

        if type_list[t] in ['宽基ETF']:
            score_etf['TrackingAbility'] = cal_track_abt(score_etf, score_tmpdata)  # 计算基金跟踪能力指标
            score_etf['TradeLiquidity'] = cal_trade_lqd(score_etf, score_tmpdata)  # 计算基金交易活跃度指标
            score_etf['OverReturnAbility'] = cal_ov_ret_abt(score_etf, score_tmpdata)  # 计算超额能力指标
        elif type_list[t] in ['行业主题ETF', '风格策略ETF', '跨境ETF', '商品ETF']:
            score_etf['TrackingAbility'] = cal_track_abt(score_etf, score_tmpdata)  # 计算基金跟踪能力指标
            score_etf['TradeLiquidity'] = cal_trade_lqd(score_etf, score_tmpdata)  # 计算基金交易活跃度指标

            if num_fund_eff >= prop_para:
                score_etf['OverReturnAbility'] = cal_ov_ret_abt(score_etf, score_tmpdata)  # 计算超额能力指标
            else:
                score_etf['OverReturnAbility'] = 0  # 不考虑超额能力
        elif type_list[t] in ['债券ETF']:
            score_etf['TrackingAbility'] = cal_track_abt(score_etf, score_tmpdata)  # 计算基金跟踪能力指标
            score_etf['TradeLiquidity'] = 1 * score_etf['AvgTurnover1Y']  # 计算基金交易活跃度指标

            if num_fund_eff >= prop_para:
                score_etf['OverReturnAbility'] = cal_ov_ret_abt(score_etf, score_tmpdata)  # 计算超额能力指标
            else:
                score_etf['OverReturnAbility'] = 0  # 不考虑超额能力
        elif type_list[t] in ['增强ETF']:
            score_etf['TrackingAbility'] = 0
            score_etf['TradeLiquidity'] = cal_trade_lqd(score_etf, score_tmpdata)  # 计算基金交易活跃度指标

            if num_fund_eff >= prop_para:
                score_etf['OverReturnAbility'] = cal_ov_ret_abt(score_etf, score_tmpdata)  # 计算超额能力指标
            else:
                score_etf['OverReturnAbility'] = 0  # 不考虑超额能力
        else:  # 货币ETF
            score_etf['TrackingAbility'] = 0
            score_etf['TradeLiquidity'] = 1 * score_etf['AvgTurnover1Y']  # 计算基金交易活跃度指标
            score_etf['OverReturnAbility'] = 0  # 不考虑超额能力

        score_etf['CostAbility'] = cal_fee_cost(score_etf, score_tmpdata)  # 计算基金交易成本指标

        if num_fund_eff >= prop_para:  # 设置计算etf评价得分的加权系数：交易成本、规模、跟踪能力、交易活跃度、超额能力
            coef_score_tt = set_coef_score_tt(type_list[t], True)
        else:
            coef_score_tt = set_coef_score_tt(type_list[t], False)

        score_etf['Score'] = coef_score_tt[0] * score_etf['CostAbility'] + coef_score_tt[1] * score_etf[
            'NetAssetAbility' \
            ] + coef_score_tt[2] * score_etf['TrackingAbility'] + coef_score_tt[3] * score_etf['TradeLiquidity' \
                                 ] + coef_score_tt[4] * score_etf['OverReturnAbility']  # 计算基金综合打分
        score_etf['FinalScore'] = 0.6 + 0.4 * (
                    (score_etf['Score'] - min(score_etf['Score'])) / (max(score_etf['Score']) - \
                                                                      min(score_etf['Score'])))  # 计算线性映射调整后的评价打分
        # 设置最终输出的表字段
        cols_score = ['InnerCode', 'FundType', 'FinalScore', 'Score', 'TrackingAbility', 'TradeLiquidity',
                      'NetAssetAbility', 'CostAbility', 'OverReturnAbility']
        # 将计算好的不同类别etf最终评价得分合并
        if type_list[t] == '宽基ETF':
            score_etf_tmp = score_etf.loc[:, cols_score].copy()
        else:
            score_etf_tmp = pd.concat([score_etf_tmp, score_etf.loc[:, cols_score]], axis=0, ignore_index=True)

    score_etf_tt = score_data.loc[:, ['InnerCode', 'FundType']].copy()  # 创建最终输出表
    score_etf_tt = pd.merge(score_etf_tt, score_etf_tmp, on=['InnerCode', 'FundType'],
                            how='left')  # 将计算好的最终评价得分赋值给全部etf列表

    return score_etf_tt


def write_db(df, table_name):
    n = len(df)
    logger.info(f'etf_indicator df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'etf_indicator old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'etf_indicator new_data write done')
    else:
        logger.info(f'etf_indicator no new_data')


def etf_indicator():
    logger.info(f'etf_indicator ------------------------------------------------')
    engine = DbUtil.get_engine('jywinnet')
    sql_enddate = """
    SELECT
        max(TradingDate) as EndDate
    FROM
        jydb.QT_TradingDayNew
    WHERE
        TradingDate < CURDATE()
    AND SecuMarket = 83
    AND IfTradingDay = 1
    AND IfWeekEnd = 1
    """
    df_enddate = pd.read_sql(sql_enddate, engine)
    end_date = df_enddate.iloc[0]['EndDate']
    end_date = pd.to_datetime(end_date)
    end_date_6MBefore = end_date - relativedelta(months=6)
    end_date_1YBefore = end_date - relativedelta(years=1)
    end_date_2YBefore = end_date - relativedelta(years=2)
    end_date_6MBefore = end_date_6MBefore.strftime('%Y-%m-%d')
    end_date_1YBefore = end_date_1YBefore.strftime('%Y-%m-%d')
    end_date_2YBefore = end_date_2YBefore.strftime('%Y-%m-%d')
    end_date = end_date.strftime('%Y-%m-%d')

    sql1 = f"""select z.* from 
    (select DISTINCT a.InnerCode,e.ListedDate,c.TradingDay,c.NVRDailyGrowthRate/100 as fund_ret,
    case when b.TargetIndexInnerCode in (24374,301402) then f.ChangePCT
    when d.ValueDailyGrowthRate is null then g.ChangePCT/100 else d.ValueDailyGrowthRate/100 end as index_chg
    from SHZQ_ETFTypeChange a
    left join (select DISTINCT a.InnerCode,case when b.RelaMainCode in (4978,4293) then b.RelaMainCode 
    else a.TargetIndexInnerCode end as TargetIndexInnerCode from jydb.MF_ETFPRList a
    left join jydb.LC_IndexBasicInfo b on a.TargetIndexInnerCode = b.IndexCode) b on a.InnerCode = b.InnerCode
    left join jydb.MF_FundNetValueRe c on a.InnerCode = c.InnerCode and c.TradingDay between DATE_SUB(
        '{end_date}',
        INTERVAL 2 year
    )
    and '{end_date}'
    left join jydb.MF_IndexReturnHis d on b.TargetIndexInnerCode = d.IndexCode and c.TradingDay = d.TradingDay
    join jydb.MF_FundArchives e on a.InnerCode = e.InnerCode
    left join jydb.QT_GoldTradeMarket f on f.InnerCode = 24374 and c.TradingDay = f.TradeDate
    left join jydb.QT_OSIndexQuote g on b.TargetIndexInnerCode = g.IndexCode and c.TradingDay = g.TradingDay
    where a.IfLatest = 1
    AND
    (a.EndDate is null or a.EndDate > '{end_date}')
    order by a.InnerCode,c.TradingDay desc) z where z.fund_ret is not null and z.index_chg is not null
    """
    df1 = pd.read_sql(sql1, engine)
    df_track = df1[(df1['TradingDay'] >= end_date_1YBefore) & (df1['ListedDate'] < end_date_6MBefore)]

    sql2 = f"""select DISTINCT a.InnerCode,b.TradingDay,b.ClosePrice as close,c.IOPV as iopv_cls from SHZQ_ETFTypeChange a
    left join jydb.QT_FundsPerformanceHis b on a.InnerCode = b.InnerCode and b.TradingDay between DATE_SUB(
        '{end_date}',
        INTERVAL 1 year
    )
    and '{end_date}'
    left join jydb.MF_ETFPRList c on a.InnerCode = c.InnerCode and c.TradingDay = b.TradingDay
    join jydb.MF_FundArchives e on a.InnerCode = e.InnerCode
    where a.IfLatest = 1 and
    e.ListedDate < DATE_SUB(
        '{end_date}',
        INTERVAL 6 MONTH
    )
    AND
    (a.EndDate is null or a.EndDate > '{end_date}') 
    order by a.InnerCode,b.TradingDay desc
    """
    df_iopv = pd.read_sql(sql2, engine)

    df_year_1 = df1[(df1['TradingDay'] >= end_date_1YBefore) & (df1['ListedDate'] < end_date_1YBefore)]
    df_year_2 = df1[(df1['TradingDay'] >= end_date_2YBefore) & (df1['ListedDate'] < end_date_2YBefore)]

    sql3 = f"""select DISTINCT a.InnerCode,a.TypeCodeLevel1,a.TypeCodeLevel2,b.FundType as FundTypeCode,
    c.AvgTurnoverRateRY/100 as AvgTurnover1Y, (d.UnitNV*e.FloatShares) as NetAsset,f.TotalFee
    from SHZQ_ETFTypeChange a 
    left join MFE_FundTypeChangeII b on a.InnerCode = b.InnerCode
    left join jydb.QT_FundsPerformanceHis c on a.InnerCode = c.InnerCode and c.TradingDay = '{end_date}'
    left join jydb.MF_FundNetValueRe d on a.InnerCode = d.InnerCode and c.TradingDay = d.TradingDay
    left join jydb.MF_SharesChange e on a.InnerCode = e.InnerCode and e.StatPeriod = 996 and c.TradingDay = e.EndDate
    left join (select InnerCode,sum(MaxChargeRate) as TotalFee from jydb.MF_ChargeRateNew 
    where (CancelDate > '{end_date}' or CancelDate is null) and DivStand1 = 170 and ChargeRateType in (15000,16000,11210,12200) group by InnerCode) f on a.InnerCode = f.InnerCode
    left join jydb.MF_FundArchives g on a.InnerCode = g.InnerCode
    where a.IfLatest = 1 and g.ListedDate < DATE_SUB(
        '{end_date}',
        INTERVAL 6 MONTH
    )
    AND
    (a.EndDate is null or a.EndDate > '{end_date}')
    """
    df_fundtype = pd.read_sql(sql3, engine)
    int_columns = ['TypeCodeLevel1', 'TypeCodeLevel2', 'FundTypeCode']
    df_fundtype[int_columns] = df_fundtype[int_columns].astype('Int64')
    df_fundtype["FundType"] = df_fundtype.apply(format_fund_type, axis=1)

    df_track = df_format(df_track)
    df_iopv = df_format(df_iopv)
    df_year_1 = df_format(df_year_1)
    df_year_2 = df_format(df_year_2)
    df_list = list()
    df_list.append(df_fundtype)
    df_list.append(calc_1(df_track))
    df_list.append(calc_2(df_iopv))
    df_list.append(calc_3(1, df_year_1))
    df_list.append(calc_3(2, df_year_2))
    df = df_list[0]
    for o in df_list[1:]:
        df = pd.merge(df, o, on='InnerCode', how='left')
    df["EndDate"] = end_date
    output_columns = ["InnerCode", "EndDate", "FundType", "TrackingError1Y", "TrackingErrorStd1Y", "AvgIOPVDisc1Y",
                      "IOPVDiscStd1Y", "AvgTurnover1Y", "NetAsset", "TotalFee", "OverReturn1Y", "InformationRatio1Y",
                      "CalmarRatio1Y", "OverProbability1Y", "OverReturn2Y", "InformationRatio2Y", "CalmarRatio2Y",
                      "OverProbability2Y"]
    columns = []
    for c in output_columns:
        if c in df.columns:
            columns.append(c)
        else:
            print(f"列 {c} 不存在")
    df = df[columns]

    fundtype_mapping = {'宽基ETF': 1, '行业主题ETF': 2, '风格策略ETF': 3, '债券ETF': 4, '商品ETF': 5, '货币ETF': 6, '跨境ETF': 7,
                        '增强ETF': 8}
    df['FundTypeCode'] = df['FundType'].map(fundtype_mapping)

    df_score = get_score_etf_tt(df, 10)
    df_score['EndDate'] = end_date
    df_score['FundTypeCode'] = df_score['FundType'].map(fundtype_mapping)
    df_score = df_score.dropna(subset=['FinalScore', 'Score', 'TrackingAbility', 'TradeLiquidity', 'NetAssetAbility',
                                       'CostAbility', 'OverReturnAbility'], how='all')
    df_score[['FinalScore', 'Score', 'TrackingAbility', 'TradeLiquidity', 'NetAssetAbility', 'CostAbility',
              'OverReturnAbility']] *= 100

    try:
        write_db(df, 'SHZQ_ETF_Indicator')
        write_db(df_score, 'SHZQ_ETF_Score')
    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    etf_indicator()
