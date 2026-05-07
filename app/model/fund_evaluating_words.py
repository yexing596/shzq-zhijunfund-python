from __future__ import division
from app.utils import *

import pandas as pd
import numpy as np
import pandas.tseries.offsets as offsets
from app.utils import *
from app.model.fund_radar_chart import get_asset_type_by_fund_code
from app.model.fund_radar_chart import industry_distribution
from app.model.fund_radar_chart import get_bond_kind_by_code
from app.model.fund_radar_chart import max_stocks_changes_by_code
from app.model.fund_radar_chart import max_bond_changes_by_code
from app.model.factor_attribution import get_fund_factor_exposure_by_port_type
from app.repository.fund_type import get_fund_third_type
from app.repository.fund_information import get_fund_secucodes
from app.model.scenarios_return import get_scenarios_return_pro
from app.model.fund_scenario_stats import FundScenarioAnalysisSHZQ
import re
from app.common.log import logger
#3 大类资产分类
def major_assets(fund_innercode, end_date):
    try:
        query = """
                       select * from zhijunfund.presave_asset_allocation_stability_rank
                    where innercode = {fund_innercodes}
                    and end_date =
                    (select end_date
                    from
                    (select innercode, max(end_date) as end_date
                    from zhijunfund.presave_asset_allocation_stability_rank
                    where end_date <= '{end_date}'
                    group by innercode) as sub
                    where innercode={fund_innercodes})
                       """.format(fund_innercodes=fund_innercode, end_date=end_date)
        major_assets_data = pd.read_sql(query, DbUtil.get_conn())

        stab_data = major_assets_data['rank2'].iloc[0]
        all_num_1 = major_assets_data['rank2_all_num'].iloc[0]

        s_1 = '大类资产分布'
        if stab_data / all_num_1 <= 0.5:
            s_1 += '稳定，'
        else:
            s_1 += '多变，'

        query = """
                    select * from zhijunfund.presave_asset_allocation_return
                    where innercode = {fund_innercodes}
                    and end_date =
                    (select end_date
                    from
                    (select innercode, max(end_date) as end_date
                    from zhijunfund.presave_asset_allocation_return
                     where end_date <= '{end_date}'
                    group by innercode) as sub
                    where innercode={fund_innercodes})
                       """.format(fund_innercodes=fund_innercode, end_date=end_date)
        return_assets_data = pd.read_sql(query, DbUtil.get_conn())
        allocation_return = return_assets_data.sort_values(by=['period'], ascending=False)
        if not allocation_return[allocation_return['period']==3]['allocation_return'].empty:
            allocation_return = allocation_return[allocation_return['period']==3]['allocation_return'].iloc[0]
        else:
            allocation_return = allocation_return[allocation_return['period'] == 1]['allocation_return'].iloc[0]

        s_2 = '资产配置能力'
        if allocation_return >= 0:
            s_2 += '较强。'
        else:
            s_2 += '不显著。'

        return ['近3年，该基金'+s_1 + s_2]

    except:
        return ''


#9.1回撤
def get_drawdown_new(fund_innercode, end_date):
    try:
        query = f"""select SecuCode
                            from fund_information
                            where InnerCode ={fund_innercode}
                                               """
        secucode = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        secucode = secucode['SecuCode'].iloc[0]

        query = f"""select *
                            from mf_maximum_drawdown 
                            where end_date = (select max(end_date) from mf_maximum_drawdown
                            where end_date <= '{end_date}'
                            and secucode='{secucode}')
                            and secucode = '{secucode}'
                            """
        max_draw = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        A = 'rank'
        fund_type = max_draw['fund_type'].iloc[0]
        s_t=f'相比其它{fund_type}，该基金'
        s_1 = ''
        if not max_draw["maximum_drawdown_60"].isnull().any() and not max_draw["rank_60"].isnull().any():
            C = '_60'
            s_1 += '近5年，'
        elif not max_draw["maximum_drawdown_36"].isnull().any() and not max_draw["rank_36"].isnull().any():
            C = '_36'
            s_1 += '近3年，'
        elif not max_draw["maximum_drawdown_12"].isnull().any() and not max_draw["rank_12"].isnull().any():
            C = '_12'
            s_1 += '近1年，'
        elif not max_draw["maximum_drawdown_6"].isnull().any() and not max_draw["rank_6"].isnull().any():
            C = '_6'
            s_1 += '近6月，'
        elif not max_draw["maximum_drawdown_3"].isnull().any() and not max_draw["rank_3"].isnull().any():
            C = '_3'
            s_1 += '近3月，'
        elif not max_draw["maximum_drawdown_1"].isnull().any() and not max_draw["rank_1"].isnull().any():
            C = '_1'
            s_1 +='近1月，'
        else:
            return ''
    except:
        return ''

    try:
        D = '_all_num'
        All_num = max_draw[A + D + C].iloc[0]
        fund_max_draw = max_draw[A + C].iloc[0]
        R1= fund_max_draw / All_num
        if R1>0:
            R1=int((1-round(R1,2))*100)
            s_2 =f'最大回撤小于{R1}%同类基金'
    except:
        s_2 = ''
        s_1 += ''

    try:
        E = '_straightdown'
        fund_straightdown = max_draw[A + E].iloc[0]
        stra_all_num = max_draw[A + D + E].iloc[0]
        if fund_straightdown>0:
            R2=fund_straightdown / stra_all_num
            R2 =int((1-round(R2, 2)) * 100)

        s_3 = f'在股市大跌中，最大回撤小于{R2}%同类基金'
    except:
        s_3=''

    if len(s_3) > 0:
        s_4 = s_1 + s_t + s_2 + '；'+s_3 +'。'
    else:
        s_4 =s_1 + s_t + s_2 +'。'

    return [s_4]


#9.2 回撤和波动
def get_volatility_new(period, fund_innercode, end_date):
    try:
        query = f"""select SecuCode
                                    from fund_information
                                    where InnerCode ={fund_innercode}
                                                       """
        secucode = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        secucode = secucode['SecuCode'].iloc[0]

        period_list = {'since_founded': 5, 'year_start': 1, 'one_month':1,'three_months': 1 , 'six_months': 1,
                       'one_year': 1, 'three_years': 3, 'five_years': 5}
        period = period_list[period]
        if period == 5:
            s_1 = '近5年，'
            A = '_60'
        elif period == 3:
            s_1 = '近3年，'
            A = '_36'
        else:
            s_1 = '近1年，'
            A = '_12'

        query = f"""select secucode,end_date,rank_12,rank_36,rank_60,rank_all_num_12,
                           rank_all_num_36,rank_all_num_60,fund_type,volatility_60,volatility_36,
                           volatility_24,volatility_12,volatility_6,volatility_3
                            from mf_volatility
                            where end_date = (select max(end_date) from mf_volatility
                            where end_date <= '{end_date}' and secucode='{secucode}')  
                            and secucode='{secucode}'
                            """
        data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = data2['fund_type'].iloc[0]

        s_t = f'相比其它{fund_type}，该基金'

        C = 'rank'
        D = '_all_num'
        E = C + A
        F = C + D + A

        volatility_data = data2[E][0]
        all_num2 = data2[F][0]
        volatility_rank = volatility_data / all_num2
        volatility_rank = int((1 - volatility_rank) * 100)
        s_3 = f'波动率小于{volatility_rank}%同类基金'

    except:
        return ''

    try:
        G = C + D + '_straightdown'
        H = C + '_straightdown'
        fund_vola_stra = data2[H].iloc[0]
        vola_all_num = data2[G].iloc[0]

        s_2 = ''
        if fund_vola_stra > 0:
            R2 = fund_vola_stra / vola_all_num
            R2 = int((1 - round(R2, 2)) * 100)
            s_2 += f'在股市大跌中，年化波动率小于{R2}%同类基金'



    except:
        return [s_1+s_t+s_3+'。']

    s_4=''

    if len(s_2) > 0:

        s_4 += s_1 + s_t + s_3 + '；' + s_2 + '。'

    else:

        s_4 += s_1 + s_t +s_3 + '。'
    return [s_4]


#10情景分析 (/)
def get_scenarios_analysis(fund_innercode, end_date, scenario_type):
    logger.info(f'start get_scenarios_analysis')
    try:
        end_date = pd.to_datetime(end_date)
        fund_secucodes = get_fund_secucodes([fund_innercode])
        fund_secucode = fund_secucodes['SecuCode'].iloc[0]
        handle = FundScenarioAnalysisSHZQ(end_date=end_date)
        df = handle.get_capture_ratio(secucode=fund_secucode)
        if df.empty:
            return pd.DataFrame()
        bull = df['bull'].iloc[0]
        bear = df['bear'].iloc[0]
        big = df['big'].iloc[0]
        small = df['small'].iloc[0]
        value = df['value'].iloc[0]
        growth = df['growth'].iloc[0]
        # market_capture_up = df['market_capture_up'].iloc[0]
        # market_capture_down = df['market_capture_down'].iloc[0]
        big_capture_up = df['big_capture_up'].iloc[0]
        # big_capture_down = df['big_capture_down'].iloc[0]
        small_capture_up = df['small_capture_up'].iloc[0]
        # small_capture_down = df['small_capture_down'].iloc[0]
        value_capture_up = df['value_capture_up'].iloc[0]
        # value_capture_down = df['value_capture_down'].iloc[0]
        growth_capture_up = df['growth_capture_up'].iloc[0]
        # growth_capture_down = df['growth_capture_down'].iloc[0]
        if not pd.isnull(bull):
            l = bull.find('/')
            bull_num = int(bull[:l])
            bull_total = int(bull[l+1:])
        else:
            bull_num = np.nan
            bull_total = np.nan
        if not pd.isnull(bear):
            l = bear.find('/')
            bear_num = int(bear[:l])
            bear_total = int(bear[l+1:])
        else:
            bear_num = np.nan
            bear_total = np.nan
        if not pd.isnull(big):
            l = big.find('/')
            big_num = int(big[:l])
            big_total = int(big[l+1:])
        else:
            big_num = np.nan
            big_total = np.nan
        if not pd.isnull(small):
            l = small.find('/')
            small_num = int(small[:l])
            small_total = int(small[l+1:])
        else:
            small_num = np.nan
            small_total = np.nan
        if not pd.isnull(value):
            l = value.find('/')
            value_num = int(value[:l])
            value_total = int(value[l+1:])
        else:
            value_num = np.nan
            value_total = np.nan
        if not pd.isnull(growth):
            l = growth.find('/')
            growth_num = int(growth[:l])
            growth_total = int(growth[l+1:])
        else:
            growth_num = np.nan
            growth_total = np.nan
        if scenario_type == 4:
            market = '债券'
        else:
            market = '股票'
        if bull_num/bull_total >= 2/3:
            manager_r_4 = "该基金自成立以来在{market}牛市中总体跑赢市场".format(market=market)
        elif bull_num/bull_total >= 1/3 and bull_num/bull_total < 2/3:
            manager_r_4 = "该基金自成立以来在{market}牛市中收益表现和市场相当".format(market=market)
        elif bull_num/bull_total < 1/3:
            manager_r_4 = "该基金自成立以来在{market}牛市中收益表现总体跑输市场".format(market=market)
        else:
            manager_r_4 = ""

        if bear_num/bear_total >= 2/3:
            manager_r_4 += "，{market}熊市中风控表现总体跑赢市场".format(market=market)
        elif bear_num/bear_total >= 1/3 and bear_num/bear_total < 2/3:
            manager_r_4 += "，{market}熊市中风控表现和市场相当".format(market=market)
        elif bear_num/bear_total < 1/3:
            manager_r_4 += "，{market}熊市中风控表现总体跑输市场".format(market=market)
        else:
            manager_r_4 += ""

        if manager_r_4 != "":
            manager_r_4 += "。"
        s_1 = ''
        if big_num/big_total >= 2/3:
            if small_num/small_total >= 2/3 and big_capture_up > small_capture_up:
                s_1 += '擅长大盘行情'
            elif small_num/small_total >= 2/3 and big_capture_up < small_capture_up:
                s_1 += '擅长小盘行情'
        elif small_num/small_total >= 2/3:
            s_1 += '擅长小盘行情'

        s_2 = ''
        if value_num/value_total >= 2/3:
            if growth_num/growth_total >= 2/3 and value_capture_up > growth_capture_up:
                if s_1 != "":
                    s_2 += '，擅长价值行情'
                else:
                    s_2 += '擅长价值行情'
            elif growth_num/growth_total >= 2/3 and value_capture_up < growth_capture_up:
                if s_1 != "":
                    s_2 += '，擅长成长行情'
                else:
                    s_2 += '擅长成长行情'
            else:
                if s_1 != "":
                    s_2 += '，擅长价值行情'
                else:
                    s_2 += '擅长价值行情'
        elif growth_num/growth_total >= 2/3:
            if s_1 != "":
                s_2 += '，擅长成长行情'
            else:
                s_2 += '擅长成长行情'

        # T=tmp['update_time'].iloc[0].month
        # s_3 =f'注：数据截至{T}月底'
        if len(s_2) > 0:
            return [manager_r_4+s_1+s_2+'。']
        else:
            if len(s_1) > 0:
                return[manager_r_4 + s_1+'。']
            else:
                return[manager_r_4]


    except:
        return ''


#11 收益风险指标 (/)
def get_fund_indicator(period,fund_innercode):
    try:
        query = f"""select SecuCode
                    from fund_information
                    where InnerCode ={fund_innercode}
                 """
        secucode = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        secucode = secucode['SecuCode'].iloc[0]

        period_list = {'since_founded': 5, 'year_start': 1, 'one_month': 1, 'three_months': 1, 'six_months': 1,
                       'one_year': 1, 'three_years': 3, 'five_years': 5}
        period = period_list[period]
        if period == 5:
            s_1 = '近5年，'
            a = '60'
        elif period == 3:
            s_1 = '近3年，'
            a = '36'
        else:
            s_1 = '近1年，'
            a = '12'

        A = 'rank_' + a
        B = 'rank_all_num_' + a

        query = f"""select secucode,rank_12,rank_36,rank_60,rank_all_num_12,rank_all_num_36,rank_all_num_60,fund_type
                    from mf_maximum_drawdown 
                    where end_date = (select max(end_date) from mf_maximum_drawdown)  
                    and secucode='{secucode}'
                    """
        max_draw = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        max_draw['percentile'] = max_draw[A]/max_draw[B]
        fund_type = max_draw['fund_type'].iloc[0]
        s_t = f'相比其它{fund_type}，该基金'
        max_draw = max_draw[['percentile']]
        max_draw.index =['最大回撤']

        query = f"""select secucode,rank_12,rank_36,rank_60,rank_all_num_12,rank_all_num_36,rank_all_num_60,fund_type
                            from mf_interval_return 
                            where end_date = (select max(end_date) from mf_interval_return )  
                            and secucode='{secucode}'
                            """
        interval_return = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        interval_return['percentile'] = interval_return[A] / interval_return[B]
        interval_return = interval_return[['percentile']]
        interval_return.index = ['区间收益']

        query = f"""select secucode,rank_12,rank_36,rank_60,rank_all_num_12,rank_all_num_36,rank_all_num_60,fund_type
                                    from mf_sharpe 
                                    where end_date = (select max(end_date) from mf_sharpe  )  
                                    and secucode='{secucode}'
                                    """
        sharpe = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        sharpe['percentile'] = sharpe[A] / sharpe[B]
        sharpe = sharpe[['percentile']]
        sharpe.index = ['夏普比率']

        query = f"""select secucode,rank_12,rank_36,rank_60,rank_all_num_12,rank_all_num_36,rank_all_num_60,fund_type
                                            from mf_volatility
                                            where end_date = (select max(end_date) from mf_volatility)  
                                            and secucode='{secucode}'
                                            """
        volatility = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        volatility['percentile'] = volatility[A] / volatility[B]
        volatility = volatility[['percentile']]
        volatility.index = ['年化标准差']

        fund_data = pd.concat([interval_return, sharpe, volatility, max_draw])
        fund_rank = fund_data.sort_values(by='percentile')
        Best = round(fund_rank.iloc[0, 0] * 100, 1)
        Worst = round(fund_rank.iloc[3, 0] * 100, 1)
        Best = round(100 - Best, 1)
        Worst = round(100 - Worst, 1)
        Best_index = fund_rank.index[0]
        Worst_index = fund_rank.index[3]
        if Best > 70:
            s_2 = f'{Best_index}在同类基金中表现优秀，'
            s_2 += f"好于{Best}%的同类基金。"
        else:
            s_2 = ''
        if Worst < 30:
            s_3 = f'{Worst_index}在同类基金中表现较差，'
            s_3 += f"仅仅好于{Worst}%的同类基金。"
        else:
            s_3 = ''

        if s_3 == '' and s_2 == '':
            s_3='各项指标表现中等。'

        return [s_1 + s_t + s_2 + s_3]

    except:
        return ''



#17Brinson归因（待定，基于自身，对*行业的配置能力最强，对*行业的选股能力最强。) (/)
def get_fund_Brinson_rank(fund_innercode,period,industry_standard,end_date):
    try:
        period_list = {'since_founded': 5, 'year_start': 1, 'one_month': 1, 'three_months': 1, 'six_months': 1,
                       'one_year': 1, 'three_years': 3, 'five_years': 5}
        period1 = period_list[period]

        if period1 == 5:
            s_1 = '近5年，'

        elif period1 == 3:
            s_1 = '近3年，'

        else:
            s_1 = '近1年，'

        LB = {'sw': 24, 'zjh': 22, 'zz': 28}
        industry_standard = LB[industry_standard]
        industry = '合计'
        query = f"""select innercode,end_date,industry,industry_standard,allocation_effect_rank,
                    selection_effect_rank,period,fund_type
                    from presave_fund_brinson
                    where innercode={fund_innercode}
                    and industry_standard ={industry_standard} 
                    and industry='{industry}'
                    and end_date <= '{end_date}'
                    """
        fund_brinson_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = get_fund_third_type(fund_innercode).iloc[0,0]
        s_t = f'相比其它{fund_type}，该基金'
        fund_brinson_data = fund_brinson_data[fund_brinson_data['end_date'] == fund_brinson_data['end_date'].max()]
        fund_brinson_data = fund_brinson_data[fund_brinson_data['period'] == period1]


        # 测试
        # fund_brinson_data['allocation_effect_rank']='1/3'
        # fund_brinson_data['selection_effect_rank'] = '1/3'
        allocation_rank = \
            fund_brinson_data['allocation_effect_rank'].apply(
                lambda x: int(x.split('/')[0]) / int(x.split('/')[1])).iloc[0]
        selection_rank = \
            fund_brinson_data['selection_effect_rank'].apply(
                lambda x: int(x.split('/')[0]) / int(x.split('/')[1])).iloc[0]
        s_2 = ''
        if allocation_rank > 0:
            rank1=int((1-round(allocation_rank,2))*100)
            s_2 += f'配置能力高于{rank1}%同类基金，'


        if selection_rank > 0:
            rank2=int((1-round(selection_rank,2))*100)
            s_2 += f'选股能力高于{rank2}%同类基金。'
        return [s_1 + s_t + s_2]

    except:
        return ''




#14 前10大/5大股债持仓 (-)
def get_start_time(fund_Innercode):
    query = f"""
    select StartDate
    from fund_information
    where InnerCode = {fund_Innercode}
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data



#14.1 股票 (/)
def get_max_time_stock(fund_class,fund_innercode, end_date):
    try:
        # end_date = pd.to_datetime(end_date).strftime("%Y-%m-%d")
        start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")
        fund_st = fund_class
        if_stock = False

        if fund_st == "偏股型":
            if_stock = True

        s_1 = ''
        tmp = max_stocks_changes_by_code(fund_innercode, start_date, end_date)
        # select only the latest 12 quarters
        r = re.compile("\d+-\d+-\d+")
        # note: dates "YYYY-mm-dd" can be directly sorted in string format
        cols = sorted(list(filter(r.match, tmp.columns.tolist())))
        tmp = tmp[cols[-12:]]  # keep at maximum the latest 12 quarters

        if if_stock and tmp.shape[1] > 4:
            # if tmp.shape[1] <= 4:
            # pass
            # else:
            tmp = tmp[~tmp.iloc[:, -1].isnull()]  # keep only current key stocks
            tmp = tmp.sort_values(tmp.columns[-1], ascending=False).iloc[:10, :]  # keep only the top 10
            tmp = tmp.isnull().astype(int)
            if (tmp == 0).sum(axis=1).mean() > 4:
                s_1 += "重仓股票持有时间长"
            else:
                s_1 += "重仓股票持有时间短"

            start_time = (get_start_time(fund_innercode)).iloc[0, 0]
            end_date = pd.to_datetime(end_date)
            data = max_stocks_changes_by_code(fund_innercode, start_time, end_date)
            top_10 = data.iloc[0:10, :]
            top_10 = top_10.dropna(subset=[data.columns[2]])
            the_longest = top_10['num'].max()
            the_longest_fund = top_10[top_10['num'] == the_longest].loc[:, 'ChiNameAbbr'].to_list()

            s_3 = ''
            if len(the_longest_fund) == 0:
                s_3 += '。'
            elif len(the_longest_fund) == 1:
                s_3 += f'，持有时间最长的股票为{the_longest_fund[0]}。'
            elif len(the_longest_fund) == 2:
                s_3 += f'，持有时间最长的股票为{the_longest_fund[0]}，{the_longest_fund[1]}。'
            else:
                s_3 += f'，持有时间最长的股票为{the_longest_fund[0]}，{the_longest_fund[1]}，{the_longest_fund[2]}。'

            query = f"""
                   select innercode,secucode from fund_information
                   where innercode={fund_innercode}
                   """
            fund_info = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            secucode = fund_info.iloc[0, 1]

            query = f"""
                   select secucode,report_date,asset_type, ratio_nv from fund_assetallocation
                   where secucode='{secucode}'
                   """
            fund_allocation = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            ratio = fund_allocation[fund_allocation['report_date'] == data.columns[2]]
            ratio = ratio[ratio['asset_type'] == '股票'].iloc[0, 3]
            ratio_1 = fund_allocation[fund_allocation['report_date'] == data.columns[3]]
            ratio_1 = ratio_1[ratio_1['asset_type'] == '股票'].iloc[0, 3]
            ratio_2 = fund_allocation[fund_allocation['report_date'] == data.columns[4]]
            ratio_2 = ratio_2[ratio_2['asset_type'] == '股票'].iloc[0, 3]
            ratio_3 = fund_allocation[fund_allocation['report_date'] == data.columns[5]]
            ratio_3 = ratio_3[ratio_3['asset_type'] == '股票'].iloc[0, 3]

            s_2 = ''
            total_ratio = top_10.iloc[:, 2].sum()
            r_0 = total_ratio / ratio
            if r_0 >= 0.64:
                s_2 += '重仓股占全部股票持仓比例高'
            elif r_0 >= 0.48:
                s_2 += '重仓股占全部股票持仓比例中等'
            else:
                s_2 += '重仓股占全部股票持仓比例低'

            total_ratio_1 = data.iloc[:, 3].dropna().sum()
            r_1 = total_ratio_1 / ratio_1
            total_ratio_2 = data.iloc[:, 4].dropna().sum()
            r_2 = total_ratio_2 / ratio_2
            total_ratio_3 = data.iloc[:, 5].dropna().sum()
            r_3 = total_ratio_3 / ratio_3

            # to avoid misinfo due to rounding errors, a haircut is needed.
            haircut = 0.99
            if r_0 * haircut > r_1 and r_1 * haircut > r_2 and r_2 * haircut > r_3 and s_2 == '重仓股占全部股票持仓比例高':
                s_2 += '，并且近期持仓持续增加。'
            elif r_0 < r_1 * haircut and r_1 < r_2 * haircut and r_2 < r_3 * haircut and s_2 == '重仓股占全部股票持仓比例低':
                s_2 += '，并且近期持仓持续降低。'
            elif r_0 < r_1 * haircut and r_1 < r_2 * haircut and r_2 < r_3 * haircut and s_2 == '重仓股占全部股票持仓比例中等':
                s_2 += '，近期持仓持续降低。'
            elif r_0 * haircut > r_1 and r_1 * haircut > r_2 and r_2 * haircut > r_3 and s_2 == '重仓股占全部股票持仓比例中等':
                s_2 += '，近期持仓持续增加。'
            elif r_0 < r_1 * haircut and r_1 < r_2 * haircut and r_2 < r_3 * haircut and s_2 == '重仓股占全部股票持仓比例高':
                s_2 += '，但是近期持仓持续降低。'
            elif r_0 * haircut > r_1 and r_1 * haircut > r_2 and r_2 * haircut > r_3 and s_2 == '重仓股占全部股票持仓比例低':
                s_2 += '，但是近期持仓持续增加。'
            else:
                s_2 += '。'

            return ['近3年，该基金' + s_1 + s_3 + s_2]
        else:
            return ''

    except:
        return ''


#14.2 债券 (/)
def get_max_time_bond(fund_class,fund_innercode, end_date):
    try:
        # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
        start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")
        fund_st = fund_class
        if_stock = False

        if fund_st == "偏股型":
            if_stock = True

        s_1 = ''

        if not if_stock:
            tmp = max_bond_changes_by_code(fund_innercode, start_date, end_date)
            # select only the latest 12 quarters
            r = re.compile("\d+-\d+-\d+")
            # note: dates "YYYY-mm-dd" can be directly sorted in string format
            cols = sorted(list(filter(r.match, tmp.columns.tolist())))
            tmp = tmp[cols[-12:]]  # keep at maximum the latest 12 quarters
            if tmp.shape[1] <= 4:
                pass
            else:
                tmp = tmp[~tmp.iloc[:, -1].isnull()]  # keep only current key bonds
                tmp = tmp.sort_values(tmp.columns[-1], ascending=False).iloc[:5, :]  # keep only the top 5
                tmp = tmp.isnull().astype(int)
                if (tmp == 0).sum(axis=1).mean() > 4:
                    s_1 += "重仓债券持有时间长"
                else:
                    s_1 += "重仓债券持有时间短"

            start_time = (get_start_time(fund_innercode)).iloc[0, 0]
            end_date = pd.to_datetime(end_date)
            data = max_bond_changes_by_code(fund_innercode, start_time, end_date)
            top_5 = data.iloc[0:10, :]
            top_5 = top_5.dropna(subset=[data.columns[2]])
            the_longest = top_5['num'].max()
            the_longest_bond = top_5[top_5['num'] == the_longest].loc[:, 'ChiNameAbbr'].to_list()

            s_3 = ''
            if len(the_longest_bond) == 0:
                s_3 += '。'
            elif len(the_longest_bond) == 1:
                s_3 += f'，持有时间最长的债券为{the_longest_bond[0]}。'
            elif len(the_longest_bond) == 2:
                s_3 += f'，持有时间最长的债券为{the_longest_bond[0]}，{the_longest_bond[1]}。'
            else:
                s_3 += f'，持有时间最长的债券为{the_longest_bond[0]}，{the_longest_bond[1]}，{the_longest_bond[2]}。'

            query = f"""
                           select innercode,secucode from zhijunfund.fund_information
                           where innercode={fund_innercode}
                           """
            fund_info = pd.read_sql(query, DbUtil.get_conn())
            secucode = fund_info.iloc[0, 1]

            query = f"""
                           select secucode,report_date,asset_type, ratio_nv from fund_assetallocation
                           where secucode='{secucode}'
                           """
            bond_allocation = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            ratio = bond_allocation[bond_allocation['report_date'] == data.columns[2]]
            ratio = ratio[ratio['asset_type'] == '债券'].iloc[0, 3]
            ratio_1 = bond_allocation[bond_allocation['report_date'] == data.columns[3]]
            ratio_1 = ratio_1[ratio_1['asset_type'] == '债券'].iloc[0, 3]
            ratio_2 = bond_allocation[bond_allocation['report_date'] == data.columns[4]]
            ratio_2 = ratio_2[ratio_2['asset_type'] == '债券'].iloc[0, 3]
            ratio_3 = bond_allocation[bond_allocation['report_date'] == data.columns[5]]
            ratio_3 = ratio_3[ratio_3['asset_type'] == '债券'].iloc[0, 3]

            s_2 = ''
            total_ratio = top_5.iloc[:, 2].sum()
            r_0 = total_ratio / ratio
            if r_0 >= 0.8:
                s_2 += '重仓债券占全部持仓比例高'
            else:
                s_2 += '重仓债券占全部持仓比例低'

            total_ratio_1 = data.iloc[:, 3].dropna().sum()
            r_1 = total_ratio_1 / ratio_1
            total_ratio_2 = data.iloc[:, 4].dropna().sum()
            r_2 = total_ratio_2 / ratio_2
            total_ratio_3 = data.iloc[:, 5].dropna().sum()
            r_3 = total_ratio_3 / ratio_3

            # to avoid misinfo due to rounding errors, a haircut is needed.
            haircut = 0.99
            if r_0 * haircut > r_1 and r_1 * haircut > r_2 and r_2 * haircut > r_3 and s_2 == '重仓债券占全部持仓比例高':
                s_2 += '，并且近期持仓持续增加。'
            elif r_0 < r_1 * haircut and r_1 < r_2 * haircut and r_2 < r_3 * haircut and s_2 == '重仓债券占全部持仓比例低':
                s_2 += '，并且近期持仓持续降低。'
            elif r_0 < r_1 * haircut and r_1 < r_2 * haircut and r_2 < r_3 * haircut and s_2 == '重仓债券占全部持仓比例高':
                s_2 += '，但是近期持仓持续降低。'
            elif r_0 * haircut > r_1 and r_1 * haircut > r_2 and r_2 * haircut > r_3 and s_2 == '重仓债券占全部持仓比例低':
                s_2 += '，但是近期持仓持续增加。'
            else:
                s_2 += '。'

            return ['近3年，该基金' + s_1 + s_3]  # s_2 is removed for bond funds. syl

        else:
            return ''
    except:
        return ''


#16股票/债券资产收益贡献 (/)
def get_fund_industry_tips(fund_innercode, industry_standard, end_date):
    #start = time.time()
    LB={'sw': 24, 'zjh': 22, 'zz': 28, 'zx': 37}
    industry_standard=LB[industry_standard]

    try:
        semi_list = []
        today = pd.to_datetime(end_date)
        if today.month in [6, 12]:
            start_counter = 0
        else:
            start_counter = 1
        for i in range(start_counter, 14, 2):
            semi_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))


        query = f"""select innercode,end_date,industry,industry_standard,interval_return,interval_return_rank,period,fund_type  
                from zhijunfund.presave_fund_industry_contribution
                where innercode={fund_innercode} and industry_standard={industry_standard}
                and end_date <= '{end_date}'
                """
        contribution_data = pd.read_sql(query, DbUtil.get_conn())
        fund_type = get_fund_third_type(fund_innercode).iloc[0, 0]
        s_t = f'相比其它{fund_type}，'
        fund_1year_contri = contribution_data[contribution_data['period'] == 1]
        fund_1year_contri = fund_1year_contri[fund_1year_contri['end_date'] == fund_1year_contri['end_date'].max()]
        max_indsutry = \
            fund_1year_contri[fund_1year_contri['interval_return'] == fund_1year_contri['interval_return'].max()].iloc[
                0, 2]
        min_indsutry = \
            fund_1year_contri[fund_1year_contri['interval_return'] == fund_1year_contri['interval_return'].min()].iloc[
                0, 2]

        rank=fund_1year_contri[fund_1year_contri['industry']==max_indsutry]['interval_return_rank'].iloc[0]
        rank=int(rank.split('/')[0])/int(rank.split('/')[1])
        rank=int((1-round(rank,2))*100)
        T = fund_1year_contri['end_date'].iloc[0].month
        # s_6 = f'截至{T}月底，'
        s_1 = ''
        A = fund_1year_contri['interval_return'].max()
        B = fund_1year_contri['interval_return'].min()
        if A > 0 and B < 0:
            s_1 += f'该基金近1年收益贡献正向最大的行业为{max_indsutry}，超过了{rank}%同类基金'
            if B < -0.01:  # syl
                s_1 += f'；贡献负向最大的行业为{min_indsutry}。'
            else:
                s_1 += '。'
        elif A > 0 and B >= 0:
            s_1 += f'该基金近1年收益贡献正向最大的行业为{max_indsutry}，超过了{rank}%同类基金。'
        elif A <= 0 and B < -0.01:  # changed 0 to 0.01 - syl
            s_1 += f'该基金近1年收益贡献负向最大的行业为{min_indsutry}。'
        else:
            s_1 = ''
    except:
        return ''

    return [s_t+s_1]



#4 股票/债券资产分类(/)
def get_assets_class_data(fund_class, fund_innercode, end_date):
    try:

        fund_st = fund_class
        # 投资侧重和风格
        s_3 = ""
        # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
        # start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")
        # if_stock = False
        query = f"""
                        select delta_percentile
                        from fund_radar_chart
                        where InnerCode = {fund_innercode}
                        """
        delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        s_1 = ""

        if fund_st == "偏股型":
            if not delta_data.empty:
                if delta_data.iloc[0, 0] > 0.5:
                    s_1 += "股票行业分布稳定"
                else:
                    s_1 += "股票行业分布多变"
        elif fund_st == "偏债型":
            if not delta_data.empty:
                if delta_data.iloc[0, 0] > 0.5:
                    s_1 += "券种分布稳定"
                else:
                    s_1 += "券种分布多变"
        else:
            s_1 += ""

    except:
        return ''

    try:
        s_2 = ''
        query = """
                       select * from presave_fund_industry_timing_return
                       where innercode = {fund_innercodes}
                       and end_date =
                       (select end_date
                       from
                       (select innercode, max(end_date) as end_date
                       from presave_fund_industry_timing_return
                       where end_date <= '{date}'
                       group by innercode) as sub
                       where innercode={fund_innercodes})
                        """.format(fund_innercodes=fund_innercode, date=end_date)
        timing_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        timing_data = timing_data.sort_values(by=['period'], ascending=False)
        timing_data = timing_data.iloc[0, :]
        timing_data = timing_data['timing_return']

        if timing_data >= 0:
            s_2 += '行业择时能力较强'
        else:
            s_2 += '行业择时能力较弱'


    except:
        s_2 =''

    if len(s_1)!=0 and len(s_2)!=0:
        return ['该基金'+s_1+'，'+s_2+'。']
    elif len(s_1)==0 and len(s_2)!=0:
        return ['该基金'+s_2+'。']
    elif len(s_1)!=0 and len(s_2)==0:
        return ['该基金'+s_1+'。']
    else:
        return ''



#4.1 股票(/)
def get_assets_class_data_stock(fund_class,fund_innercode):
    try:

        fund_st = fund_class
        # 投资侧重和风格
        s_3 = ""
        # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
        # start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")
        # if_stock = False
        query = f"""
                        select delta_percentile
                        from fund_radar_chart
                        where InnerCode = {fund_innercode}
                        """
        delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        s_1 = ""

        if fund_st == "偏股型":
            if not delta_data.empty:
                if delta_data.iloc[0, 0] > 0.5:
                    s_1 += "股票行业分布稳定"
                else:
                    s_1 += "股票行业分布多变"

            try:
                s_2 = ''
                query = """
                               select * from presave_fund_industry_timing_return
                               where innercode = {fund_innercodes}
                               and end_date =
                               (select end_date
                               from
                               (select innercode, max(end_date) as end_date
                               from presave_fund_industry_timing_return
                               group by innercode) as sub
                               where innercode={fund_innercodes})
                                """.format(fund_innercodes=fund_innercode)
                timing_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
                timing_data = timing_data.sort_values(by=['period'], ascending=False)
                timing_data = timing_data.iloc[0, :]
                timing_data = timing_data['timing_return']

                if timing_data >= 0:
                    s_2 += '行业择时能力较强'
                else:
                    s_2 += '行业择时能力较弱'

                if len(s_1) != 0 and len(s_2) != 0:
                    return ['该基金' + s_1 + '，' + s_2 + '。']
                elif len(s_1) == 0 and len(s_2) != 0:
                    return ['该基金' + s_2 + '。']
                elif len(s_1) != 0 and len(s_2) == 0:
                    return ['该基金' + s_1 + '。']
                else:
                    return ''

            except:
                s_2=''

            return ['该基金'+s_1+'。']
        else:
            return ''
    except:
        return ''


#4.2 债券(/)
def get_assets_class_data_bond(fund_class,fund_innercode):
    try:
        fund_st = fund_class
        # 投资侧重和风格
        s_3 = ""
        # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
        # start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")
        # if_stock = False
        query = f"""
                        select delta_percentile
                        from fund_radar_chart
                        where InnerCode = {fund_innercode}
                        """
        delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        s_1 = ""

        if fund_st == "偏债型":
            if not delta_data.empty:
                if delta_data.iloc[0, 0] > 0.5:
                    s_1 += "券种分布稳定"
                else:
                    s_1 += "券种分布多变"

            try:
                s_2 = ''
                query = """
                               select * from presave_fund_industry_timing_return
                               where innercode = {fund_innercodes}
                               and end_date =
                               (select end_date
                               from
                               (select innercode, max(end_date) as end_date
                               from presave_fund_industry_timing_return
                               group by innercode) as sub
                               where innercode={fund_innercodes})
                                """.format(fund_innercodes=fund_innercode)
                timing_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
                timing_data = timing_data.sort_values(by=['period'], ascending=False)
                timing_data = timing_data.iloc[0, :]
                timing_data = timing_data['timing_return']

                if timing_data >= 0:
                    s_2 += '行业择时能力较强'
                else:
                    s_2 += '行业择时能力较弱'

                if len(s_1) != 0 and len(s_2) != 0:
                    return ['该基金' + s_1 + '，' + s_2 + '。']
                elif len(s_1) == 0 and len(s_2) != 0:
                    return ['该基金' + s_2 + '。']
                elif len(s_1) != 0 and len(s_2) == 0:
                    return ['该基金' + s_1 + '。']
                else:
                    return ''

            except:
                s_2=''

            return ['该基金'+s_1+'。']
        else:
            return ''
    except:
        return ''

#13大类资产/股票/债券资产分布 (/)

def major_assets_distribution(fund_class,fund_innercode):
    #start = time.time()
    try:
        end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
        start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")

        fund_st = fund_class
        if_stock = False
        quarter_list = []
        today = pd.to_datetime('today')
        s_5 = ''
        for i in range(1, 14):
            quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

        query = f"""
                                                       select innercode,secucode from zhijunfund.fund_information
                                                       where innercode={fund_innercode}
                                                       """
        fund_info = pd.read_sql(query, DbUtil.get_conn())
        secucode = fund_info.iloc[0, 1]
        if fund_st == "偏股型":
            major = "股票"
            if_stock = True

        s_4 = ''
        s_1 = ""
        try:
            tmp1 = industry_distribution(fund_innercode, start_date, end_date)
            if tmp1.empty:
                pass
            else:
                tmp1 = tmp1.sort_values(by=['RatioInNV'], ascending=False)
            tmp2 = get_bond_kind_by_code(fund_innercode, start_date, end_date)
            if tmp2.empty:
                pass
            else:
                tmp2 = tmp2.sort_values(by=['RatioInNV'], ascending=False)
        except:
            pass

        if if_stock:
            # 股票偏好集中度和偏好行业
            concentration = '集中' if ((tmp1.iloc[:, 1] / tmp1.iloc[:, 1].sum()) ** 2).sum() >= 0.25 else '分散'
            try:
                query = f"""
                            select secucode,report_date,standard,industry,ratio_nv from fund_industryallocation
                            where secucode={secucode}        
                            and report_date in {tuple(quarter_list)}
                            and standard = 24
                            """
                industry_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            except:
                pass
            industry_list = industry_data['industry'].unique()
            target_list_rise = []
            target_list_down = []
            for i in industry_list:
                aver_ratio = industry_data[industry_data['industry'] == i]['ratio_nv'].mean()
                single_data = industry_data[industry_data['industry'] == i]
                single_data = \
                    single_data[single_data['report_date'] == max(single_data['report_date'])]['ratio_nv'].iloc[0]
                if single_data > aver_ratio * 1.5:
                    target_list_rise.append(i)
                elif single_data < aver_ratio * 0.5:
                    target_list_down.append(i)
            if len(target_list_rise) > 0 and len(target_list_down) > 0:
                target_list_rise = '、'.join(target_list_rise)
                target_list_down = '、'.join(target_list_down)
                s_5 = f'{target_list_rise}行业占比显著增加，{target_list_down},行业占比显著减小。'
            elif len(target_list_rise) > 0 and len(target_list_down) < 0:
                target_list_rise = '、'.join(target_list_rise)
                s_5 = f'{target_list_rise}行业占比显著增加。'
            elif len(target_list_rise) < 0 and len(target_list_down) > 0:
                target_list_down = '、'.join(target_list_down)
                s_5 = f'{target_list_down}行业占比显著减小。'
            else:
                s_5 = ''

        elif not if_stock:
            if tmp2.empty:
                s_4 += ""
            else:
                # 债券偏好集中度和偏好券种
                concentration = '集中' if ((tmp2.iloc[:, 3] / tmp2.iloc[:, 3].sum()) ** 2).sum() >= 0.25 else '分散'
            try:
                query = f"""
                            select secucode,report_date,bond_type,ratio_nv from fund_bondtype
                            where secucode={secucode}        
                            and report_date in {tuple(quarter_list)}
                            """
                bond_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
                bond_list = bond_data['bond_type'].unique()
                target_list_rise = []
                target_list_down = []
                for i in bond_list:
                    aver_ratio = bond_data[bond_data['bond_type'] == i]['ratio_nv'].mean()
                    single_data = bond_data[bond_data['bond_type'] == i]
                    single_data = \
                        single_data[single_data['report_date'] == max(single_data['report_date'])]['ratio_nv'].iloc[0]
                    if single_data > aver_ratio * 1.5:
                        target_list_rise.append(i)
                    elif single_data < aver_ratio * 0.5:
                        target_list_down.append(i)
                if len(target_list_rise) > 0 and len(target_list_down) > 0:
                    target_list_rise = '、'.join(target_list_rise)
                    target_list_down = '、'.join(target_list_down)
                    s_5 = f'{target_list_rise}占比显著增加，{target_list_down}占比显著减小。'
                elif len(target_list_rise) > 0 and len(target_list_down) < 0:
                    target_list_rise = '、'.join(target_list_rise)
                    s_5 = f'{target_list_rise}占比显著增加。'
                elif len(target_list_rise) < 0 and len(target_list_down) > 0:
                    target_list_down = '、'.join(target_list_down)
                    s_5 = f'{target_list_down}占比显著减小。'
                else:
                    s_5 = ''
            except:
                pass

        else:
            s_4 += ''
        s_2 = f'资产分布{concentration}，'

        try:
            funds_style = get_asset_type_by_fund_code(fund_innercode)
            fund_st = funds_style['asset_type'].values[0]
            # 投资侧重和风格
            s_3 = ""
            # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
            # start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")
            # if_stock = False

            query = f"""
                                    select delta_percentile
                                    from fund_radar_chart
                                    where InnerCode = {fund_innercode}
                                    """
            delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

            if fund_st == "偏股型":
                if not delta_data.empty:
                    if delta_data.iloc[0, 0] > 0.5:
                        s_1 += "偏好稳定。"
                    else:
                        s_1 += "偏好多变。"
                else:
                    s_1 += '偏好不明确。'
            elif fund_st == "偏债型":
                if not delta_data.empty:
                    if delta_data.iloc[0, 0] > 0.5:
                        s_1 += "偏好稳定。"
                    else:
                        s_1 += "偏好多变。"
                else:
                    s_1 += '偏好不明确。'
            else:
                s_1 += "偏好不明确。"

        except:
            s_1 += '偏好不明确。'

        #print(f"{round((time.time() - start), 2)} seconds elapsed...s_1")
        return ['近3年，该基金'+s_2 + s_1 + s_5]
    except:
        return''

#13(股票)(/)
def major_assets_distribution_stock(fund_class, industry_standard, port_type, fund_innercode, end_date):
    try:
        fund_st = fund_class
        if fund_st == "偏股型":
            if port_type == 'top10':
                port_type='0'
                LB = {'sw': 24, 'zjh': 22, 'zz': 28}
                industry_standard = LB[industry_standard]

                # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
                start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")

                quarter_list = []
                today = pd.to_datetime(end_date)
                s_5 = ''
                for i in range(1, 14):
                    quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

                tmp1 = industry_distribution(fund_innercode, start_date, end_date)
                if tmp1.empty:
                    pass
                else:
                    tmp1 = tmp1.sort_values(by=['RatioInNV'], ascending=False)

                # 股票偏好集中度和偏好行业
                concentration = '集中' if ((tmp1.iloc[:, 1] / tmp1.iloc[:, 1].sum()) ** 2).sum() >= 0.25 else '分散'
                s_1 = f'资产分布{concentration}，'

                query = f"""
                select fid.secucode,fid.report_date,fid.standard,fid.industry,fid.ratio_nv,
                fi.innercode,fi.secucode
                from fund_industryallocation fid inner join fund_information fi
                on fi.secucode=fid.secucode
                where fi.innercode={fund_innercode}        
                and report_date in {tuple(quarter_list)}
                and standard = '{industry_standard}'
                and fid.port_type={port_type}
                """
                industry_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

                industry_data1=industry_data[industry_data['report_date']==industry_data['report_date'].max()]
                industry_list = industry_data['industry'].unique()
                industry_list1 = industry_data1['industry'].unique()
                df = pd.DataFrame(columns=['industry', 'single_data', 'aver_data'])
                df.iloc[:,0]=industry_list
                df.iloc[:,1]=0
                target_list_rise = []
                target_list_down = []
                for i in industry_list:
                    aver_ratio = (industry_data[industry_data['industry'] == i]['ratio_nv'].sum() /
                                  industry_data['report_date'].unique().shape[0])
                    df.loc[df['industry']==i,'aver_data']=aver_ratio
                for i in industry_list1:
                    single_data=industry_data[industry_data['industry']==i]
                    single_data=single_data[single_data['report_date']==single_data['report_date'].max()]['ratio_nv'].iloc[0]
                    df.loc[df['industry']==i,'single_data']=single_data
                df['difference']=df['single_data']-df['aver_data']
                df['ratio']=df['single_data']/df['aver_data']
                df=df.sort_values(by='difference',ascending=False)
                target_list=df['industry'].unique()
                for i in target_list:
                    if df[df['industry']==i]['difference'].iloc[0]>0.05 and df[df['industry']==i]['ratio'].iloc[0]>1.1:
                        target_list_rise.append(i)
                    elif df[df['industry']==i]['difference'].iloc[0]<-0.05 and df[df['industry']==i]['ratio'].iloc[0]<0.9:
                        target_list_down.append(i)
                target_list_rise = target_list_rise[0:3]
                target_list_down = target_list_down[0:3]
                if len(target_list_rise) > 0 and len(target_list_down) > 0:
                    target_list_rise = '、'.join(target_list_rise)
                    target_list_down = '、'.join(target_list_down)
                    s_5 = f'{target_list_rise}行业占比显著增加，{target_list_down}行业占比显著减小。'
                elif len(target_list_rise) > 0 and len(target_list_down) == 0:
                    target_list_rise = '、'.join(target_list_rise)
                    s_5 = f'{target_list_rise}行业占比显著增加。'
                elif len(target_list_rise) == 0 and len(target_list_down) > 0:
                    target_list_down = '、'.join(target_list_down)
                    s_5 = f'{target_list_down}行业占比显著减小。'
                else:
                    s_5 = ''

                query = f"""
                select delta_percentile
                from fund_radar_chart
                where InnerCode = {fund_innercode}
                """
                delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

                s_2 = ''
                if not delta_data.empty:
                    if delta_data.iloc[0, 0] > 0.5:
                        s_2 += "偏好稳定。"
                    else:
                        s_2 += "偏好多变。"
                else:
                    s_2 += '偏好不明确。'
                return ['根据前十大重仓股，近3年该基金' + s_1 + s_2 + s_5]
            else:
                port_type = '1'
                LB = {'sw': 38, 'zjh': 22, 'zz': 28}
                industry_standard = LB[industry_standard]

                end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
                start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")

                quarter_list = []
                today = pd.to_datetime(end_date)
                s_5 = ''
                for i in range(1, 14):
                    quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

                tmp1 = industry_distribution(fund_innercode, start_date, end_date)
                if tmp1.empty:
                    pass
                else:
                    tmp1 = tmp1.sort_values(by=['RatioInNV'], ascending=False)

                # 股票偏好集中度和偏好行业
                concentration = '集中' if ((tmp1.iloc[:, 1] / tmp1.iloc[:, 1].sum()) ** 2).sum() >= 0.25 else '分散'
                s_1 = f'资产分布{concentration}，'

                query = f"""
                select fid.secucode,fid.report_date,fid.standard,fid.industry,fid.ratio_nv,
                fi.innercode,fi.secucode
                from fund_industryallocation fid inner join fund_information fi
                on fi.secucode=fid.secucode
                where fi.innercode={fund_innercode}        
                and report_date in {tuple(quarter_list)}
                and standard = {industry_standard}
                and fid.port_type={port_type}
                """
                industry_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

                industry_data1 = industry_data[industry_data['report_date'] == industry_data['report_date'].max()]
                industry_list = industry_data['industry'].unique()
                industry_list1 = industry_data1['industry'].unique()
                logger.info(industry_list)
                logger.info(industry_list1)
                df = pd.DataFrame(columns=['industry', 'single_data', 'aver_data'])
                df.iloc[:, 0] = industry_list
                df.iloc[:, 1] = 0
                target_list_rise = []
                target_list_down = []
                for i in industry_list:
                    aver_ratio = (industry_data[industry_data['industry'] == i]['ratio_nv'].sum() /
                                  industry_data['report_date'].unique().shape[0])
                    if aver_ratio!=0:
                        df.loc[df['industry'] == i, 'aver_data'] = aver_ratio
                for i in industry_list1:
                    single_data = industry_data[industry_data['industry'] == i]
                    single_data = \
                        single_data[single_data['report_date'] == single_data['report_date'].max()]['ratio_nv'].iloc[0]
                    df.loc[df['industry'] == i, 'single_data'] = single_data
                df['difference'] = df['single_data'] - df['aver_data']
                df=df.dropna(axis=0,how='any')
                df['ratio'] = df['single_data'] / df['aver_data']
                df = df.sort_values(by='difference', ascending=False)
                target_list = df['industry'].unique()
                for i in target_list:
                    if df[df['industry'] == i]['difference'].iloc[0] > 0.05 and df[df['industry'] == i]['ratio'].iloc[
                        0] > 1.1:
                        target_list_rise.append(i)
                    elif df[df['industry'] == i]['difference'].iloc[0] < -0.05 and \
                            df[df['industry'] == i]['ratio'].iloc[0] < 0.9:
                        target_list_down.append(i)
                target_list_rise = target_list_rise[0:3]
                target_list_down = target_list_down[0:3]
                if len(target_list_rise) > 0 and len(target_list_down) > 0:
                    target_list_rise = '、'.join(target_list_rise)
                    target_list_down = '、'.join(target_list_down)
                    s_5 = f'{target_list_rise}行业占比显著增加，{target_list_down}行业占比显著减小。'
                elif len(target_list_rise) > 0 and len(target_list_down) == 0:
                    target_list_rise = '、'.join(target_list_rise)
                    s_5 = f'{target_list_rise}行业占比显著增加。'
                elif len(target_list_rise) == 0 and len(target_list_down) > 0:
                    target_list_down = '、'.join(target_list_down)
                    s_5 = f'{target_list_down}行业占比显著减小。'
                else:
                    s_5 = ''

                query = f"""
                select delta_percentile
                from fund_radar_chart
                where InnerCode = {fund_innercode}
                """
                delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

                s_2 = ''
                if not delta_data.empty:
                    if delta_data.iloc[0, 0] > 0.5:
                        s_2 += "偏好稳定。"
                    else:
                        s_2 += "偏好多变。"
                else:
                    s_2 += '偏好不明确。'
                return ['根据全部持仓，近3年该基金' + s_1 + s_2 + s_5]
        else:
            return ''


    except:
        return''


#13（债券）(/)
def major_assets_distribution_bond(fund_class, fund_innercode, end_date):
    try:
        fund_st = fund_class
        if fund_st == "偏债型":

            # end_date = pd.to_datetime('today').strftime("%Y-%m-%d")
            start_date = (pd.to_datetime(end_date) - offsets.QuarterEnd(14)).strftime("%Y-%m-%d")

            quarter_list = []
            today = pd.to_datetime(end_date)
            s_5 = ''
            for i in range(1, 14):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            tmp2 = get_bond_kind_by_code(fund_innercode, start_date, end_date)
            if tmp2.empty:
                pass
            else:
                tmp2 = tmp2.sort_values(by=['RatioInNV'], ascending=False)

            try:
                # 债券偏好集中度和偏好行业
                concentration = '集中' if ((tmp2.iloc[:, 3] / tmp2.iloc[:, 3].sum()) ** 2).sum() >= 0.25 else '分散'
                s_1 = f'资产分布{concentration}，'
            except:
                pass

            query = f"""
            select fb.secucode,fb.report_date,fb.bond_type,fb.ratio_nv,
            fi.innercode,fi.secucode
            from fund_bondtype fb inner join fund_information fi
            on fb.secucode=fi.secucode
            where fi.innercode={fund_innercode}        
            and fb.report_date in {tuple(quarter_list)}
            """
            industry_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            # bond_data1 = bond_data[bond_data['report_date'] == bond_data['report_date'].max()]
            # bond_list = bond_data1['bond_type'].unique()

            industry_data1 = industry_data[industry_data['report_date'] == industry_data['report_date'].max()]
            industry_list = industry_data['bond_type'].unique()
            industry_list1 = industry_data1['bond_type'].unique()

            df = pd.DataFrame(columns=['industry', 'single_data', 'aver_data'])
            df.iloc[:, 0] = industry_list
            df.iloc[:, 1] = 0
            target_list_rise = []
            target_list_down = []
            for i in industry_list:
                aver_ratio = (industry_data[industry_data['bond_type'] == i]['ratio_nv'].sum() /
                              industry_data['report_date'].unique().shape[0])
                df.loc[df['industry'] == i, 'aver_data'] = aver_ratio
            for i in industry_list1:
                single_data = industry_data[industry_data['bond_type'] == i]
                single_data = \
                    single_data[single_data['report_date'] == single_data['report_date'].max()]['ratio_nv'].iloc[0]
                df.loc[df['industry'] == i, 'single_data'] = single_data
            df['difference'] = df['single_data'] - df['aver_data']
            df['ratio'] = df['single_data'] / df['aver_data']
            df = df.sort_values(by='difference', ascending=False)
            target_list = df['industry'].unique()
            for i in target_list:
                if df[df['industry'] == i]['difference'].iloc[0] > 0.05 and df[df['industry'] == i]['ratio'].iloc[
                    0] > 1.1:
                    target_list_rise.append(i)
                elif df[df['industry'] == i]['difference'].iloc[0] < -0.05 and df[df['industry'] == i]['ratio'].iloc[
                    0] < 0.9:
                    target_list_down.append(i)
            target_list_rise = target_list_rise[0:3]
            target_list_down = target_list_down[0:3]
            if len(target_list_rise) > 0 and len(target_list_down) > 0:
                target_list_rise = '、'.join(target_list_rise)
                target_list_down = '、'.join(target_list_down)
                s_5 = f'{target_list_rise}占比显著增加，{target_list_down}占比显著减小。'
            elif len(target_list_rise) > 0 and len(target_list_down) == 0:
                target_list_rise = '、'.join(target_list_rise)
                s_5 = f'{target_list_rise}占比显著增加。'
            elif len(target_list_rise) == 0 and len(target_list_down) > 0:
                target_list_down = '、'.join(target_list_down)
                s_5 = f'{target_list_down}占比显著减小。'
            else:
                s_5 = ''

            query = f"""
                                                    select delta_percentile
                                                    from fund_radar_chart
                                                    where InnerCode = {fund_innercode}
                                                    """
            delta_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

            s_2 = ''
            if not delta_data.empty:
                if delta_data.iloc[0, 0] > 0.5:
                    s_2 += "偏好稳定。"
                else:
                    s_2 += "偏好多变。"
            else:
                s_2 += '偏好不明确。'


        else:
            return ''

        return ['近3年，该基金' + s_1 + s_2 + s_5]

    except:
        return ''


#5(确定临界值)
def get_funds_stock_style_new_3(fund_innercode):
    try:
        quarter_list = []
        today = pd.to_datetime('today')
        for i in range(1, 10):
            quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

        Date = str(tuple(quarter_list)).replace(',)', ')')

        query = """
                    select InnerCode,EndDate,Style,Ratio
                    from fund_style_squared_up
                    where EndDate in %s       
                    """ % str(tuple(quarter_list)).replace(',)', ')')
        class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        mic = class_data.groupby(['InnerCode', 'EndDate']).apply(lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

        mic = mic[['InnerCode', 'EndDate', 'Style']]
        mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
        mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
        mic.loc[mic['S1'] == '大盘', 'S1'] = 2
        mic.loc[mic['S1'] == '中盘', 'S1'] = 1
        mic.loc[mic['S1'] == '小盘', 'S1'] = 0
        mic.loc[mic['S2'] == '价值型', 'S2'] = 2
        mic.loc[mic['S2'] == '平衡型', 'S2'] = 1
        mic.loc[mic['S2'] == '成长型', 'S2'] = 0
        mic = mic.dropna()
        code_list = mic['InnerCode'].unique().tolist()
        all_num = len(code_list)
        rank_1 = pd.DataFrame(columns=['innercode', "ex_index"])
        for i in code_list:
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().mean()
            rank_S2_sum = rank_S2.dropna().mean()
            rank_total = rank_S1_sum + rank_S2_sum
            rank_1 = rank_1.append({'innercode': i, 'ex_index': rank_total}, ignore_index=True)
        df = rank_1.sort_values(by='ex_index', ascending=True)
        #df['rank'] = df['ex_index'].rank(method='min', ascending=True)
        df=df.reset_index(drop=True)
        s_1 = ""
        fund_rank = df[df['innercode'] == fund_innercode]
        funds_style = get_asset_type_by_fund_code(fund_innercode)
        fund_st = funds_style['asset_type'].values[0]
        if fund_st == "偏股型":
            s_1 += '股票'
        elif fund_st == "偏债型":
            s_1 += '债券'
        else:
            s_1 += ''
        if not np.isnan(fund_rank['rank'].iloc[0]):
            if fund_rank['rank'].iloc[0] / all_num <= 0.5:
                s_1 += '投资风格稳定'
            else:
                s_1 += '投资风格多变'
        else:
            s_1 += ''
        return s_1
    except:
        return''


#5 股票/债券风格
def get_funds_stock_style_new_2(fund_class,fund_innercode, end_date):
    try:


        s_1 = ""

        fund_st = fund_class
        if fund_st == "偏股型":
            s_1 += '该基金股票'
            quarter_list = []
            today = pd.to_datetime(end_date)
            if today.month in [6, 12]:
                start_counter = 0
            else:
                start_counter = 1
            for i in range(start_counter, 18, 1):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
            select InnerCode,EndDate,Style,Ratio
            from fund_style_squared_up_all_stock
            where EndDate in {Date}
            and InnerCode = {fund_innercode}      
            """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '大盘', 'S1'] = 2
            mic.loc[mic['S1'] == '中盘', 'S1'] = 1
            mic.loc[mic['S1'] == '小盘', 'S1'] = 0
            mic.loc[mic['S2'] == '价值型', 'S2'] = 2
            mic.loc[mic['S2'] == '平衡型', 'S2'] = 1
            mic.loc[mic['S2'] == '成长型', 'S2'] = 0
            mic = mic.dropna()

            rank_1 = pd.DataFrame(columns=['innercode', "ex_index"])
            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().mean()
            rank_S2_sum = rank_S2.dropna().mean()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 0.85714:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'

        elif fund_st == "偏债型":
            s_1 += '该基金，债券'
            quarter_list = []
            today = pd.to_datetime(end_date)
            for i in range(1, 9):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
            select InnerCode,EndDate,Style,Ratio
            from fund_style_squared_up_bond
            where EndDate in {Date}
            and InnerCode = {fund_innercode}      
            """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '长久期', 'S1'] = 2
            mic.loc[mic['S1'] == '中久期', 'S1'] = 1
            mic.loc[mic['S1'] == '短久期', 'S1'] = 0
            mic.loc[mic['S2'] == '高信用', 'S2'] = 2
            mic.loc[mic['S2'] == '中信用', 'S2'] = 1
            mic.loc[mic['S2'] == '低信用', 'S2'] = 0
            mic = mic.dropna()

            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().sum()
            rank_S2_sum = rank_S2.dropna().sum()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 2:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'

        else:
            s_1 += ''


        return [s_1]
    except:
        return''


#5 股票风格（所有，半年）
def get_funds_stock_style_new_2_stock(fund_class,fund_innercode):
    s_1 = ""
    try:
        fund_st = fund_class
        if fund_st == "偏股型":
            s_1 += '根据全部持仓，该基金股票'  # syl
            quarter_list = []
            today = pd.to_datetime('today')
            if today.month in [6, 12]:
                start_counter = 0
            else:
                start_counter = 1
            for i in range(start_counter, 18, 2):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
            select InnerCode,EndDate,Style,Ratio
            from fund_style_squared_up_all_stock
            where EndDate in {Date}
            and InnerCode = {fund_innercode}      
            """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '大盘', 'S1'] = 2
            mic.loc[mic['S1'] == '中盘', 'S1'] = 1
            mic.loc[mic['S1'] == '小盘', 'S1'] = 0
            mic.loc[mic['S2'] == '价值型', 'S2'] = 2
            mic.loc[mic['S2'] == '平衡型', 'S2'] = 1
            mic.loc[mic['S2'] == '成长型', 'S2'] = 0
            mic = mic.dropna()

            rank_1 = pd.DataFrame(columns=['innercode', "ex_index"])
            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().mean()
            rank_S2_sum = rank_S2.dropna().mean()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 0.85714:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'

        else:
            s_1 += ''



    except:
        s_1+=''
    return [s_1]


def get_funds_stock_style_new_2_stock_top10(fund_class,fund_innercode):
    s_1 = ""
    try:
        fund_st = fund_class
        if fund_st == "偏股型":
            s_1 += '根据前十大重仓股，该基金股票'
            quarter_list = []
            today = pd.to_datetime('today')
            for i in range(1, 10):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
                                select InnerCode,EndDate,Style,Ratio
                                from fund_style_squared_up
                                where EndDate in {Date}
                                and InnerCode = {fund_innercode}      
                                """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '大盘', 'S1'] = 2
            mic.loc[mic['S1'] == '中盘', 'S1'] = 1
            mic.loc[mic['S1'] == '小盘', 'S1'] = 0
            mic.loc[mic['S2'] == '价值型', 'S2'] = 2
            mic.loc[mic['S2'] == '平衡型', 'S2'] = 1
            mic.loc[mic['S2'] == '成长型', 'S2'] = 0
            mic = mic.dropna()

            rank_1 = pd.DataFrame(columns=['innercode', "ex_index"])
            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().mean()
            rank_S2_sum = rank_S2.dropna().mean()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 0.71429:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'

        else:
            s_1 += ''



    except:
        s_1+=''
    return [s_1]


def get_funds_stock_style_new_2_bond(fund_class, fund_innercode, end_date):
    try:


        s_1 = ""

        fund_st = fund_class

        if fund_st == "偏债型":
            s_1 += '该基金债券'
            quarter_list = []
            today = pd.to_datetime(end_date)
            for i in range(1, 9):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
                                select InnerCode,EndDate,Style,Ratio
                                from fund_style_squared_up_bond
                                where EndDate in {Date}
                                and InnerCode = {fund_innercode}      
                                """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '长久期', 'S1'] = 2
            mic.loc[mic['S1'] == '中久期', 'S1'] = 1
            mic.loc[mic['S1'] == '短久期', 'S1'] = 0
            mic.loc[mic['S2'] == '高信用', 'S2'] = 2
            mic.loc[mic['S2'] == '中信用', 'S2'] = 1
            mic.loc[mic['S2'] == '低信用', 'S2'] = 0
            mic = mic.dropna()

            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().sum()
            rank_S2_sum = rank_S2.dropna().sum()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 3:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'

        else:
            s_1 += ''


        return [s_1]
    except:
        return''


#12因子暴露 (/)

def get_factor_exposure_new(request_id, type, fund_innercode,fund_class,port_type):
    s_3=''
    try:
        if port_type=='top10':
            # s_1=get_funds_stock_style_new_2_stock_top10(fund_class,fund_innercode)

            s_1 = '根据前十大重仓股，该基金股票'
            quarter_list = []
            today = pd.to_datetime('today')
            for i in range(1, 10):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
            select InnerCode,EndDate,Style,Ratio
            from fund_style_squared_up
            where EndDate in {Date}
            and InnerCode = {fund_innercode}      
            """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '大盘', 'S1'] = 2
            mic.loc[mic['S1'] == '中盘', 'S1'] = 1
            mic.loc[mic['S1'] == '小盘', 'S1'] = 0
            mic.loc[mic['S2'] == '价值型', 'S2'] = 2
            mic.loc[mic['S2'] == '平衡型', 'S2'] = 1
            mic.loc[mic['S2'] == '成长型', 'S2'] = 0
            mic = mic.dropna()

            rank_1 = pd.DataFrame(columns=['innercode', "ex_index"])
            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().mean()
            rank_S2_sum = rank_S2.dropna().mean()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 0.71429:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'


            # if len(s_1) > 0:
            #     s_1 = s_1[0]
        else:
            # s_1 = get_funds_stock_style_new_2_stock(fund_class,fund_innercode)
            # if len(s_1)>0:
            #     s_1=s_1[0]
            s_1 = '根据全部持仓，该基金股票'  # syl
            quarter_list = []
            today = pd.to_datetime('today')
            if today.month in [6, 12]:
                start_counter = 0
            else:
                start_counter = 1
            for i in range(start_counter, 18, 2):
                quarter_list.append((today - pd.offsets.QuarterEnd(i)).strftime("%Y-%m-%d"))

            Date = str(tuple(quarter_list)).replace(',)', ')')

            query = f"""
            select InnerCode,EndDate,Style,Ratio
            from fund_style_squared_up_all_stock
            where EndDate in {Date}
            and InnerCode = {fund_innercode}      
            """
            class_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            mic = class_data.groupby(['InnerCode', 'EndDate']).apply(
                lambda x: x.loc[x['Ratio'] == x['Ratio'].max(), 'Style']).reset_index()

            mic = mic[['InnerCode', 'EndDate', 'Style']]
            mic['S1'] = mic['Style'].map(lambda x: x.split('-')[0])
            mic['S2'] = mic['Style'].map(lambda x: x.split('-')[1])
            mic.loc[mic['S1'] == '大盘', 'S1'] = 2
            mic.loc[mic['S1'] == '中盘', 'S1'] = 1
            mic.loc[mic['S1'] == '小盘', 'S1'] = 0
            mic.loc[mic['S2'] == '价值型', 'S2'] = 2
            mic.loc[mic['S2'] == '平衡型', 'S2'] = 1
            mic.loc[mic['S2'] == '成长型', 'S2'] = 0
            mic = mic.dropna()

            rank_1 = pd.DataFrame(columns=['innercode', "ex_index"])
            i = fund_innercode
            fund_rank = mic[mic['InnerCode'] == i]
            rank_S1 = abs(fund_rank['S1'] - fund_rank['S1'].shift(1))
            rank_S2 = abs(fund_rank['S2'] - fund_rank['S2'].shift(1))
            rank_S1_sum = rank_S1.dropna().mean()
            rank_S2_sum = rank_S2.dropna().mean()
            rank_total = rank_S1_sum + rank_S2_sum
            if rank_total <= 0.85714:
                s_1 += '投资风格稳定。'
            else:
                s_1 += '投资风格多变。'

        df = get_fund_factor_exposure_by_port_type(request_id, type, fund_innercode, port_type)
        index_list = list(df)
        index_list.remove('type')
        target_list = []

        df1 = pd.DataFrame(columns=['index', 'interval','num'])
        for i in index_list:
            diffence = (df.loc[3, i] - df.loc[4, i]) / 10
            up = df.loc[0, i] + diffence
            down = df.loc[0, i] - diffence
            gray=df.loc[1,i]-df.loc[2,i]
            white=df.loc[3,i]-df.loc[4,i]
            if gray/white < 0.25 :

                A=df.loc[0,i]
                df1 = df1.append({'index': i, 'interval': gray,'num':A}, ignore_index=True)
            if df.loc[5, i] > up or down > df.loc[5, i]:
                target_list.append(i)
        df1=df1.sort_values(by='interval')
        df1 = df1.reset_index(drop=True)
        s_5= ''
        if len(df1)>1:
            B=df1.iloc[0,0]
            C=round(df1.iloc[0,2],2)
            B1 = df1.iloc[1, 0]
            C1 = round(df1.iloc[1, 2], 2)
            # s_5 +=f'{B}因子稳定在{C}上下，{B1}因子稳定在{C1}上下。'
            s_5 += f'{B}和{B1}因子较为稳定。'  # syl
        elif len(df1)==1:
            B = df1.iloc[0, 0]
            C = round(df1.iloc[0, 2], 2)
            # s_5 += f'{B}指标稳定在{C}上下。'
            s_5 += f'{B}因子较为稳定。'
        else:
            s_5+='选择股票时，没有特别稳定的因子暴露。'

        if len(target_list)>2:
            target_list=target_list[0:2]

        b = '、'.join(target_list)

        s_2 = ''
        if len(b)>0:
            s_2 += f'{b}因子显著偏离行业平均。'
        else:
            s_2 ='没有显著偏离行业平均的因子。'

        s_3 += s_1+s_2+s_5

    except:
        s_3 += ''

    return [s_3]



if __name__ == '__main__':
    fund_innercode=2516
    fund_innercode2 = 398278
    secucode = '159903'
    secucode2 = '000536'
    industry_standard='sw'
    fund_class='偏股型'
    fund_class2 = '偏债型'
    fund_class3 = '其他'
    request_id=1
    type=1
    port_type='all'
    port_type2 = 'top10'
    period = 'one_year'
    end_date = '2024-09-27'
    scenario_type = 1
    df = get_scenarios_analysis(fund_innercode, end_date, scenario_type)
    logger.info(df)
    # n = get_funds_stock_style_new_2(fund_class, fund_innercode)
    # df = get_drawdown_new(fund_innercode, end_date)