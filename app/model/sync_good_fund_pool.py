import pandas as pd
from app.repository.good_fund_pools import get_latest_good_fund_date
from app.repository.fund_information import get_good_fund_info
from app.repository.fund_rating_portfolio_analysis import get_portfolio_analysis
from app.repository.MFE_PubFundRatingRank import *
from app.repository.MFE_FundTypeChangeNew import get_fund_type_by_date
from app.repository.MF_FundStyleComp import get_fundstyle
from app.repository.good_fund_pools import get_good_funds

from app.utils import *


def get_label(fund, date, w):
    """
    :param fund:
    :param w: w = 0 表示section , w=1 表示style, w=2 表示theme
    :return:
    """
    tmp = get_fundstyle(fund, date)
    tmp = tmp[tmp.FundStyleTypeCode.isin([1010, 1013, 1014, 1110, 1111, 1310])]
    tmp.loc[tmp['FundStyleTypeCode'] == 1111, 'FundStyleName'] = '久期：' + tmp.loc[
        tmp['FundStyleTypeCode'] == 1111, 'FundStyleName']
    if w == 0:
        return tmp[tmp.FundStyleTypeCode.isin([1110])].FundStyleName.tolist()
    elif w == 1:
        return tmp[tmp.FundStyleTypeCode.isin([1014, 1013, 1310, 1111])].FundStyleName.tolist()
    elif w == 2:
        return tmp[tmp.FundStyleTypeCode.isin([1010])].FundStyleName.tolist()


def get_funds_styles(good_funds, date):
    section = list()
    style = list()
    theme = list()
    for idx, group_ in good_funds.groupby('InnerCode'):
        # print(idx)
        tmp1 = get_label(idx, date, 0)
        if len(tmp1) > 0:
            section.append(tmp1)
        else:
            pa = get_portfolio_analysis(idx)
            pa = pa.query("period==0")
            if len(pa) > 0:
                ind_lst = list()
                ind_1 = pa['industry_1'].values[0]
                ind_2 = pa['industry_2'].values[0]
                ind_3 = pa['industry_3'].values[0]
                if ind_1 is None:
                    pass
                else:
                    ind_lst.append(ind_1)
                if ind_2 is None:
                    pass
                else:
                    ind_lst.append(ind_2)
                if ind_3 is None:
                    pass
                else:
                    ind_lst.append(ind_3)
                section.append(ind_lst)
            else:
                section.append([])

        tmp2 = get_label(idx, date, 1)
        style.append(tmp2)
        tmp3 = get_label(idx, date, 2)
        theme.append(tmp3)
    return section, style, theme


def sync_good_fund_pool(request_id, type, init=False):
    if init:
        last_date = pd.DataFrame()
    else:
        last_date = get_latest_good_fund_date()
    if last_date.empty:
        dates = get_good_funds_all_dates()
        dates = sorted(dates['EndDate'].tolist())
        logger.info(dates)
        for date in dates:
            logger.info('date: %s' % date)
            good_fund_pool = get_good_funds_by_date(date)
            good_fund_pool = good_fund_pool.drop_duplicates(subset=['InnerCode'], keep='last')
            logger.info('number of funds: %s' % len(good_fund_pool))
            good_fund_pool = merge_fund_info(good_fund_pool, date)
            if not good_fund_pool.empty:
                good_fund_pool['Pub_day'] = good_fund_pool['Pub_day'].apply(lambda x: x.strftime('%Y-%m-%d'))

                DbHandleUtil.save('good_fund_pools', good_fund_pool, 'zhijunfund')
        update_good_fund_pool_in_out()

    else:
        last_date = last_date['end_date'].iloc[0]
        good_fund_pools = get_good_funds_from_date(last_date)
        if not good_fund_pools.empty:
            dates = sorted(pd.to_datetime(good_fund_pools['EndDate'].unique().tolist()))
            for date in dates:
                logger.info('date: %s' % date)
                good_fund_pool = good_fund_pools[good_fund_pools['EndDate'] == date]
                logger.info('number of funds: %s' % len(good_fund_pool))
                good_fund_pool = merge_fund_info(good_fund_pool, date)
                if not good_fund_pool.empty:
                    DbHandleUtil.save('good_fund_pools', good_fund_pool, 'zhijunfund')
            update_good_fund_pool_in_out()

    return {'if_success': 'success'}

def sync_hist_sync_good_fund_pool():
    sync_good_fund_pool('request_id', 'type', init=True)

def merge_fund_info(df, date):
    innercodes = df['InnerCode'].tolist()
    fund_types = get_fund_type_by_date(innercodes, date)
    df = pd.merge(df, fund_types, on='InnerCode', how='inner')
    df = df[df['fund_type'].isin(['普通股票基金', '港股通股票基金', '偏股混合基金', '灵活配置混合基金', '偏债混合基金',
                                  '港股通混合基金', '长期纯债基金', '中短期纯债基金', '短期纯债基金', '普通债券基金',
                                  '可转债基金'])].reset_index(level=0, drop=True)
    #logger.info('len of section: %s' % len(section))
    innercodes_new = df['InnerCode'].unique().tolist()
    #logger.info('len of innercodes_new: %s' % len(innercodes_new))
    info = get_good_fund_info(innercodes_new)
    df = pd.merge(df, info, on='InnerCode', how='inner')
    #logger.info('length of df: %s' % (len(df)))
    section, style, theme = get_funds_styles(df, date)
    #logger.info('length of section: %s' % (len(section)))
    df['section'] = section
    df['style'] = style
    df['theme'] = theme
    df['Version'] = 'v1'
    df['fund_type_2'] = np.nan
    df['section'] = df['section'].astype('str')
    df['style'] = df['style'].astype('str')
    df['theme'] = df['theme'].astype('str')
    df = df.rename(columns={'EndDate': 'Pub_day'})
    return df


def change_fund_pool_table():
    # 将增量表基金池 转换为 进出时间表
    funds = get_good_funds()
    date_lst = funds.Pub_day.drop_duplicates().tolist()
    for s in range(len(date_lst)):
        print(date_lst[s])
        if s == 0:
            pool = funds[funds['Pub_day'] == date_lst[s]]
            pool = pool[['InnerCode', 'MainCode', 'SecuCode', 'ChiName']]
            pool['in_date'] = date_lst[s]
            pool['out_date'] = np.nan
        else:
            fund_in_now = pool[pool.out_date.isna()]
            fund_new = funds[funds['Pub_day'] == date_lst[s]]
            fund_new = fund_new[['InnerCode', 'MainCode', 'SecuCode', 'ChiName']]
            fund_in_now_lst = fund_in_now.InnerCode.tolist()
            fund_new_lst = fund_new.InnerCode.tolist()
            fund_out = [s for s in fund_in_now_lst if s not in fund_new_lst]
            fund_in = [s for s in fund_new_lst if s not in fund_in_now_lst]
            pool.loc[pool.InnerCode.isin(fund_out), 'out_date'] = date_lst[s]

            fund_xz = fund_new[fund_new.InnerCode.isin(fund_in)]
            fund_xz['in_date'] = date_lst[s]
            fund_xz['out_date'] = np.nan

            pool = pd.concat([pool, fund_xz])
    return pool


def update_good_fund_pool_in_out():
    pool = change_fund_pool_table()
    DbHandleUtil.save('good_fund_pools_in_out', pool, 'zhijunfund',
                      ext_sql="""delete from good_fund_pools_in_out""")


if __name__ == '__main__':
    df = sync_hist_sync_good_fund_pool()






