import numpy as np
import pandas as pd
from datetime import datetime
from app.repository.fund_stockdetail import *
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from app.utils import *
from app.common.log import logger

#基金经理半年度/年度持仓股票风格


class ManagerStyleAnalyzer:
    def __init__(self):
        # 初始化缓存
        self.tag_cache = None
        self.squared_tag_cache = None
        self.manager_cache = None

    def get_manager_stock_data_batch(self, manager_codes, min_date='1900-01-01'):
        """批量获取基金经理持仓数据"""
        try:
            query = f"""
            SELECT manager_code, report_date, stock_code, market_value
            FROM manager_stockdetail
            WHERE market_value <> 0 
              AND manager_code IN ({','.join(map(str, manager_codes))})
              AND report_date > '{min_date}'
            """
            return pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        except Exception as e:
            logger.error(f"获取基金经理持仓数据失败: {e}")
            return pd.DataFrame()

    def get_latest_dates_batch(self, manager_codes, table_name):
        """批量获取各经理的最新日期"""
        try:
            query = f"""
            SELECT manager_code, MAX(end_date) as end_date 
            FROM {table_name} 
            WHERE manager_code IN ({','.join(map(str, manager_codes))})
            GROUP BY manager_code
            """
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            return dict(zip(data['manager_code'], data['end_date']))
        except Exception as e:
            logger.error(f"获取最新日期失败: {e}")
            return {code: pd.to_datetime('1900-01-01') for code in manager_codes}

    def get_stock_tag_data(self, if_squared=0):
        """获取股票标签数据，带缓存"""
        if if_squared and self.squared_tag_cache is not None:
            return self.squared_tag_cache
        elif not if_squared and self.tag_cache is not None:
            return self.tag_cache

        try:
            if if_squared == 1:
                query = """
                SELECT
                    b.SecuCode,
                    a.StockTagCode,
                    a.StartDate,
                    c.TagName 
                FROM
                    jywinnet.SHZQ_StockTagChange a
                    JOIN jydb.SecuMain b ON a.InnerCode = b.InnerCode 
                    LEFT JOIN jywinnet.SHZQ_StockTag c ON a.StockTagCode = c.TagCode
                WHERE
                    a.StockTagCode IN (10201, 10202, 10203, 10204, 10205, 10206, 10207, 10208, 10209)        
                """
            else:
                query = """
                SELECT b.SecuCode, a.StockTagCode, a.StartDate
                FROM jywinnet.SHZQ_StockTagChange a
                JOIN jydb.SecuMain b ON a.InnerCode = b.InnerCode
                WHERE a.StockTagCode IN (10001, 10002, 10003, 10101, 10102, 10103)        
                """
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))

            if if_squared:
                self.squared_tag_cache = data
            else:
                self.tag_cache = data
            return data
        except Exception as e:
            logger.error(f"获取股票标签数据失败: {e}")
            return pd.DataFrame()

    def get_stock_managers(self):
        """获取所有基金经理列表，带缓存"""
        if self.manager_cache is not None:
            return self.manager_cache

        try:
            query = "SELECT DISTINCT manager_code, manager_name FROM manager_stockdetail"
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            self.manager_cache = data
            return data
        except Exception as e:
            logger.error(f"获取基金经理列表失败: {e}")
            return pd.DataFrame()

    def calculate_style_ratios(self, df_ratio, tag_df, is_squared=False):
        """计算风格比例"""
        # 合并标签数据
        merged_df = pd.merge(
            df_ratio,
            tag_df,
            left_on=['stock_code', 'report_date'],
            right_on=['SecuCode', 'StartDate'],
            how='inner'
        )

        if is_squared:
            # 平方风格处理
            merged_df['style'] = merged_df['TagName'].apply(
                lambda x: f"{x[:2]}-{x[2:]}" if pd.notna(x) and len(x) > 2 else x)

            result = merged_df.groupby(['manager_code', 'report_date', 'style'])['ratio'].sum() \
                .reset_index() \
                .rename(columns={'report_date': 'end_date'})
        else:
            # 普通风格处理
            result = merged_df.groupby(
                ['manager_code', 'report_date', 'StockTagCode']
            )['ratio'].sum().reset_index(name='ratio')

            # 提取风格代码前3位
            result['style_code'] = result['StockTagCode'].astype(str).str[:3]

            # 筛选每个日期和风格代码的最高权重记录
            result['rank'] = result.groupby(['report_date', 'style_code'])['ratio'].rank(
                method='first', ascending=False)

            final_df = result[result['rank'] == 1].copy()

            # 添加风格描述
            style_mapping = {
                (10001, 0.5): '大盘',
                (10002, 0.5): '中盘',
                (10003, 0.5): '小盘',
                (10101, 0.5): '成长',
                (10102, 0.5): '平衡',
                (10103, 0.5): '价值'
            }

            final_df['style'] = '均衡'  # 默认值
            for (tag, threshold), style in style_mapping.items():
                mask = (final_df['StockTagCode'] == tag) & (final_df['ratio'] > threshold)
                final_df.loc[mask, 'style'] = style

            result = final_df[[
                'manager_code', 'report_date', 'style_code', 'ratio', 'style'
            ]].rename(columns={'report_date': 'end_date'})

        return result

    def process_single_manager(self, manager_info, all_stock_data, tag_df, squared_tag_df,
                               latest_dates_style, latest_dates_squared):
        """处理单个基金经理的数据"""
        manager_code = manager_info['manager_code']
        manager_name = manager_info['manager_name']

        logger.info(f"开始处理经理: {manager_code}-{manager_name}")

        # 获取该经理的数据
        manager_data = all_stock_data[all_stock_data['manager_code'] == manager_code]
        if manager_data.empty:
            return None, None

        # 获取最新日期
        latest_style_date = latest_dates_style.get(manager_code, pd.to_datetime('1900-01-01'))
        latest_squared_date = latest_dates_squared.get(manager_code, pd.to_datetime('1900-01-01'))

        # 过滤需要处理的数据
        style_data = manager_data[manager_data['report_date'] > latest_style_date]
        squared_data = manager_data[manager_data['report_date'] > latest_squared_date]

        # 计算总市值
        def calculate_ratios(df):
            if df.empty:
                return pd.DataFrame()
            total_mv = df.groupby(['manager_code', 'report_date'])['market_value'].sum().reset_index()
            df_ratio = pd.merge(df, total_mv, on=['manager_code', 'report_date'])
            df_ratio['ratio'] = df_ratio['market_value_x'] / df_ratio['market_value_y']
            return df_ratio

        # 处理普通风格
        style_ratio = calculate_ratios(style_data)
        style_result = self.calculate_style_ratios(style_ratio, tag_df) if not style_ratio.empty else pd.DataFrame()

        # 处理平方风格
        squared_ratio = calculate_ratios(squared_data)
        squared_result = self.calculate_style_ratios(squared_ratio, squared_tag_df,
                                                     True) if not squared_ratio.empty else pd.DataFrame()

        return style_result, squared_result

    def sync_manager_stockstyle(self, request_id, type, max_workers=4):
        """主同步函数，使用并行处理"""
        start_time = datetime.now()
        logger.info("开始同步基金经理风格数据")

        # 获取所有基金经理
        stock_managers = self.get_stock_managers()
        if stock_managers.empty:
            logger.error("未获取到基金经理数据")
            return

        manager_codes = stock_managers['manager_code'].tolist()
        logger.info(f"共有 {len(manager_codes)} 位基金经理需要处理")

        # 批量获取最新日期
        logger.info("获取最新处理日期...")
        latest_dates_style = self.get_latest_dates_batch(manager_codes, 'manager_stock_style')
        latest_dates_squared = self.get_latest_dates_batch(manager_codes, 'manager_style_squared_up')

        # 批量获取所有持仓数据
        logger.info("获取基金经理持仓数据...")
        min_date = min(
            min(latest_dates_style.values()) if latest_dates_style else pd.to_datetime('1900-01-01'),
            min(latest_dates_squared.values()) if latest_dates_squared else pd.to_datetime('1900-01-01')
        )
        all_stock_data = self.get_manager_stock_data_batch(manager_codes, min_date.strftime('%Y-%m-%d'))

        # 获取标签数据
        logger.info("获取股票标签数据...")
        tag_df = self.get_stock_tag_data()
        squared_tag_df = self.get_stock_tag_data(if_squared=1)

        # 准备结果容器
        all_style_results = []
        all_squared_results = []

        # 使用线程池并行处理
        logger.info("开始并行处理基金经理数据...")
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 创建处理函数的部分应用
            process_func = partial(
                self.process_single_manager,
                all_stock_data=all_stock_data,
                tag_df=tag_df,
                squared_tag_df=squared_tag_df,
                latest_dates_style=latest_dates_style,
                latest_dates_squared=latest_dates_squared
            )

            # 提交所有任务
            futures = []
            for _, manager_info in stock_managers.iterrows():
                futures.append(executor.submit(process_func, manager_info))

            # 收集结果
            for future in futures:
                try:
                    style_result, squared_result = future.result()
                    if style_result is not None and not style_result.empty:
                        all_style_results.append(style_result)
                    if squared_result is not None and not squared_result.empty:
                        all_squared_results.append(squared_result)
                except Exception as e:
                    logger.error(f"处理基金经理数据时出错: {e}")

        # 合并结果并保存
        if all_style_results:
            final_style = pd.concat(all_style_results)
            DbHandleUtil.save('manager_stock_style', final_style, 'zhijunfund', False)
            logger.info(f"保存普通风格数据 {len(final_style)} 条")

        if all_squared_results:
            final_squared = pd.concat(all_squared_results)
            DbHandleUtil.save('manager_style_squared_up', final_squared, 'zhijunfund', False)
            logger.info(f"保存平方风格数据 {len(final_squared)} 条")

        logger.info(f"同步完成，耗时: {datetime.now() - start_time}")


if __name__ == '__main__':
    analyzer = ManagerStyleAnalyzer()
    analyzer.sync_manager_stockstyle(request_id=1, type='full', max_workers=8)