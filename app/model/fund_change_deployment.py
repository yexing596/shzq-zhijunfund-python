import pandas as pd

from app.repository.MF_CodeRelationshipNew import find_fund_last_all_innercode
from app.utils import *


def save():
    df = find_fund_last_all_innercode()
    df = df.merge(get_fund_join_data(df), on=['InnerCode', 'LastInnerCode'], how='left')
    DbHandleUtil.save(
        'fund_change', df[['InnerCode', 'LastInnerCode', 'StartDate']].drop_duplicates(), ext_sql="""delete from fund_change""")
    DbHandleUtil.save('fund_change_new', df, ext_sql="""delete from fund_change_new""")


def get_fund_join_data(df):
    total_InnerCodes = df.copy()
    total_InnerCodes = total_InnerCodes[['InnerCode', 'LastInnerCode']].drop_duplicates()
    InnerCodes = total_InnerCodes['InnerCode'].to_list()
    LastInnerCodes = total_InnerCodes['LastInnerCode'].to_list()
    # 公布频率
    query = """
    select InnerCode, min(TradingDay) minEndDate, max(TradingDay) maxEndDate, count(1) CountN
    from MF_FundNetValueRe where InnerCode in ({InnerCodes}) group by InnerCode""".format(
        InnerCodes=','.join(str(i) for i in InnerCodes))
    CodesMin = pd.read_sql(query, DbUtil.get_conn('jydb'))
    CodesMin['Mean'] = (CodesMin['maxEndDate'] - CodesMin['minEndDate']) / CodesMin['CountN']

    query = """
    select InnerCode LastInnerCode, min(TradingDay) minEndDate, max(TradingDay) maxEndDate, count(1) LastCountN
    from MF_FundNetValueRe where InnerCode in ({InnerCodes}) group by InnerCode""".format(
        InnerCodes=','.join(str(i) for i in LastInnerCodes))
    LastCodesMax = pd.read_sql(query, DbUtil.get_conn('jydb'))
    LastCodesMax['LastMean'] = (LastCodesMax['maxEndDate'] - LastCodesMax['minEndDate']) / LastCodesMax['LastCountN']
    # 筛选
    total = total_InnerCodes.merge(CodesMin[['InnerCode', 'minEndDate', 'Mean']], on='InnerCode', how='left')
    total = total.merge(LastCodesMax[['LastInnerCode', 'maxEndDate', 'LastMean']], on='LastInnerCode', how='left')
    total.loc[((total['Mean'] - total['LastMean']) <= pd.Timedelta(days=-7))
              | ((total['Mean'] - total['LastMean']) >= pd.Timedelta(days=7)), 'IfJoin'] = 0
    total.loc[(total['minEndDate'] - total['maxEndDate'] >= pd.Timedelta(days=10))
              & (total['minEndDate'] - total['maxEndDate'] <= pd.Timedelta(days=180)), 'IfJoin'] = 0
    # 类型
    query = """select fi.InnerCode, ft.third_class_type type1, fi.PerformanceBenchMark benchmark1
    from fund_information fi left join fund_type ft on fi.InnerCode = ft.innercode
    where fi.InnerCode in ({InnerCodes})""".format(InnerCodes=','.join(str(i) for i in InnerCodes))
    InnerCodesType = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """select fi.InnerCode LastInnerCode, ft.third_class_type type2, PerformanceBenchMark benchmark2
    from fund_information fi left join fund_type ft on fi.InnerCode = ft.innercode
    where fi.InnerCode in ({InnerCodes})""".format(InnerCodes=','.join(str(i) for i in LastInnerCodes))
    LastInnerCodesType = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    # 筛选
    total_type = total.merge(InnerCodesType, on='InnerCode', how='left')
    total_type = total_type.merge(LastInnerCodesType, on='LastInnerCode', how='left')
    total_type.loc[(total_type['type2'].isin(['QDII指数投资股票基金', 'QDII主动投资股票基金', 'QDII混合基金',
                            'QDII指数投资债券基金', 'QDII主动投资债券基金', '短期理财债券基金']))
                   & (~total_type['type1'].isin(['货币市场基金', '短期理财债券基金'])) & (total_type['IfJoin'].isna()), 'IfJoin'] = 1
    # 申购与赎回，若有需求，再行补充
    # query = """select InnerCode, ApplyingType ApplyingType1, count(1) CountNum
    # from JYDB.MF_PurchaseAndRedeem where InnerCode in ({InnerCodes}) group by InnerCode, ApplyingType""".format(
    #     InnerCodes=','.join(str(i) for i in InnerCodes))
    # CodesApply = pd.read_sql(query, DbUtil.get_conn())
    # CodesApply = CodesApply.groupby('InnerCode').apply(lambda x: x[x['CountNum'] == max(x['CountNum'])])
    # CodesApply = CodesApply.reset_index(drop=True)[['InnerCode', 'ApplyingType1']]
    #
    # query = """select InnerCode LastInnerCode, ApplyingType ApplyingType2, count(1) CountNum
    # from JYDB.MF_PurchaseAndRedeem where InnerCode in ({InnerCodes}) group by InnerCode, ApplyingType""".format(
    #     InnerCodes=','.join(str(i) for i in LastInnerCodes))
    # LastCodesApply = pd.read_sql(query, DbUtil.get_conn())
    # LastCodesApply = LastCodesApply.groupby('LastInnerCode').apply(lambda x: x[x['CountNum'] == max(x['CountNum'])])
    # LastCodesApply = LastCodesApply.reset_index(drop=True)[['LastInnerCode', 'ApplyingType2']]
    #
    # total_state = total_type.merge(CodesApply, on='InnerCode', how='left')
    # total_state = total_state.merge(LastCodesApply, on='LastInnerCode', how='left')
    # total_state.loc[(total_state['ApplyingType1'] != total_state['ApplyingType2']), 'join'] = 1

    total_type = total_type[['InnerCode', 'LastInnerCode', 'IfJoin']].fillna(2)
    return total_type


if __name__ == '__main__':
    save()
