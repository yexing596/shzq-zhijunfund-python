#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/1/19 10:50 上午

from app.base import *
from app.celery_task import scheduled_fund_evaluation_tasks

ns = api.namespace('scheduled/fund_evaluation', description='fund_evaluation定时调度接口')

scheduledRequestParams = api.model('scheduledRequestParams', {
    'request_id': fields.String(description='请求ID', example='test'),
})

scheduledResultData = api.model('scheduledResultData', {
    'taskId': fields.String(description='任务ID'),
})
scheduledResponse = api.clone('scheduledResponse', baseResponse, {
    'data': fields.Nested(scheduledResultData),
})


@ns.route('/get_interval_return_rank', doc={"description": "定时调度 get_interval_return_rank，每日4:00"})
class ScheduleGetIntervalReturnRank(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 get_interval_return_rank" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.get_interval_return_rank_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_interval_return_rank 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/get_sharpe_rank', doc={"description": "定时调度 get_sharpe_rank，每日4:00"})
class ScheduleGetSharpeRank(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 get_sharpe_rank" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.get_sharpe_rank_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_sharpe_rank 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/get_maxretrace_rank', doc={"description": "定时调度 get_maxretrace_rank，每日4:00"})
class ScheduleGetMaxretraceRank(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 get_maxretrace_rank" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.get_maxretrace_rank_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_maxretrace_rank 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/get_volatility_rank', doc={"description": "定时调度 get_volatility_rank，每日4:00"})
class ScheduleGetVolatilityRank(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 get_volatility_rank" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.get_volatility_rank_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_volatility_rank 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/monthly_distribution_stability_all', doc={"description": "定时调度 monthly_distribution_stability_all，每日4:00"})
class ScheduleMonthlyDistributionStabilityAll(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 monthly_distribution_stability_all" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.monthly_distribution_stability_all_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 monthly_distribution_stability_all 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/get_return_probability_rank', doc={"description": "定时调度 get_return_probability_rank，每日4:00"})
class ScheduleGetReturnProbabilityRank(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 get_return_probability_rank" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.get_return_probability_rank_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_return_probability_rank 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/get_manager_information', doc={"description": "定时调度 get_manager_information，每季度开始"})
class ScheduleMonthlyDistributionStabilityAll(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 get_manager_information" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.get_manager_information_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_manager_information 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_asset_stability_rank', doc={"description": "定时调度 fund_asset_stability_rank，每季度开始"})
class ScheduleFundAssetStabilityRank(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 fund_asset_stability_rank" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.fund_asset_stability_rank_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_asset_stability_rank 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/cal_allocation_return', doc={"description": "定时调度 cal_allocation_return，每季度开始"})
class ScheduleCalAllocationReturn(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 cal_allocation_return" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.cal_allocation_return_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 cal_allocation_return 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/cal_industry_timing_growth_rate', doc={"description": "定时调度 cal_industry_timing_growth_rate，每季度开始"})
class ScheduleCalIndustryTimingGrowthRate(BaseResource):
    """
      定时调度计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 cal_industry_timing_growth_rate" % task_id)
        try:
            data = {"taskId": task_id}
            scheduled_fund_evaluation_tasks.cal_industry_timing_growth_rate_task.apply_async(kwargs={'task_id': task_id})
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 cal_industry_timing_growth_rate 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass
