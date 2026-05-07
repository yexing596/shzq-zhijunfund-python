#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time : 2020/1/19 10:50 上午

import time
from datetime import datetime
from app.celery_task import scheduled_tasks
from app import extensions
from app.base import *
from app.repository import fund_information, MF_FundNetValueRe, MF_MFNetValue, MF_NetValue, QT_Performance, SecuMain, \
    LC_STIBPerformance
from app.resources.TSysExecTaskResource import TSysExecTaskResource
from app.resources.TSysTaskJsidResource import TSysTaskJsidResource
from app.utils.SecucodesBatchUtil import SecucodesBatchUtil

ns = api.namespace('scheduled', description='定时调度接口')

scheduledRequestParams = api.model('scheduledRequestParams', {
    'request_id': fields.String(description='请求ID', example='test'),
})

scheduledResultData = api.model('scheduledResultData', {
    'taskId': fields.String(description='任务ID'),
})
scheduledResponse = api.clone('scheduledResponse', baseResponse, {
    'data': fields.Nested(scheduledResultData),
})


@ns.route('/shzq_fundtag_operation_status', doc={"description": "每天早上7点"})
class ScheduleSHZQFundTagOperationStatus(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_fundtag_operation_status" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fundtag_operation_status_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_fundtag_operation_status,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/pf_fundrating', doc={"description": "每天早上7点"})
class SchedulePfFundRating(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 pf_fundrating" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.pf_fundrating_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 pf_fundrating,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_fund_scenario_index_return', doc={"description": "每天早上7点"})
class ScheduleSHZQFundScenarioIndexReturn(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_fund_scenario_index_return" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fund_scenario_index_return_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_fund_scenario_index_return,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/delete_python_logs', doc={"description": "定时调度 crontab：30 8 * * *"})
class ScheduleDeletePythonLogs(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 delete_python_logs_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.delete_python_logs_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 delete_python_logs_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_rank_return_weekly', doc={"description": "定时调度 crontab：30 15 * * *"})
class ScheduleSHZQRankReturnWeekly(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_rank_return_weekly_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_rank_return_weekly_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_rank_return_weekly_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fund_warning', doc={"description": "每天早上8点"})
class ScheduleSHZQFundWarning(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_fund_warning" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fund_warning_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_fund_warning,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_manager_warning', doc={"description": "每天早上8点"})
class ScheduleSHZQManagerWarning(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_manager_warning" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_manager_warning_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_manager_warning,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/pf_distribution_abnormal', doc={"description": "每天早上6点"})
class SchedulePfDistributionAbnormal(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 pf_distribution_abnormal" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.pf_distribution_abnormal_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 pf_distribution_abnormal,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/pf_distribution', doc={"description": "每天早上5点"})
class SchedulePfDistribution(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 pf_distribution" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.pf_distribution_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 pf_distribution,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/index_indicators_ranking', doc={"description": "每天早上3点"})
class ScheduleIndexIndicatorsRanking(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 index_indicators_ranking" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.index_indicators_ranking_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 index_indicators_ranking,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_stockstyle', doc={"description": "每天早上3点"})
class ScheduleSHZQManagerStockstyle(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_stockstyle" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_stockstyle_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_stockstyle,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_fundtag_qdii', doc={"description": "每天早上3点半"})
class ScheduleSHZQFundTagQDII(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_fundtag_qdii" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fundtag_qdii_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_fundtag_qdii,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/get_kind_returns_priv', doc={"description": "每天凌晨1:00跑一次"})
class SchedulePFKindReturns(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 get_kind_returns_priv" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.get_kind_returns_priv_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 get_kind_returns_priv,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_index_correlcoeffi', doc={"description": "每天早上5点半"})
class ScheduleSHZQIndexCorrelcoeffi(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_index_correlcoeffi" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_index_correlcoeffi_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_index_correlcoeffi,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_index_dividendgr', doc={"description": "每天早上3点"})
class ScheduleSHZQIndexDividendgr(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_index_dividendgr" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_index_dividendgr_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_index_dividendgr,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_tracedindex_fund', doc={"description": "每天早上5点"})
class ScheduleSHZQTracedIndexFund(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_tracedindex_fund" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_tracedindex_fund_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_tracedindex_fund,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/pf_index_calculator', doc={"description": "每周二晚上18点"})
class SchedulePFIndexCalculatorTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 pf_index_calculator" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.pf_index_calculator_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 pf_index_calculator,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_comrank_fundprofit', doc={"description": "定时调度 crontab： 0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleSHZQComRankFundProfit(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_comrank_fundprofit" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_comrank_fundprofit_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_comrank_fundprofit error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/pf_vol_type_change', doc={"description": "定时调度-每天早上8：00运行一次"})
class SchedulePfVolTypeChange(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 pf_vol_type_change" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.pf_vol_type_change_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 pf_vol_type_change error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/index_interval_return', doc={"description": "定时调度-每天早上6：00运行一次"})
class ScheduleIndexIntervalReturn(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 index_interval_return" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.index_interval_return_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 index_interval_return error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fundbasicrisklevel', doc={"description": "定时调度-工作日9-17点每小时运行一次"})
class ScheduleSHZQFundBasicRisklevel(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fundbasicrisklevel" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fundbasicrisklevel_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fundbasicrisklevel error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/t_fund_code_dx', doc={"description": "定时调度-每天早上5：30运行一次"})
class ScheduleTFundCodeDX(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 t_fund_code_dx" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.t_fund_code_dx_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 t_fund_code_dx error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fundrisklevel_latest', doc={"description": "定时调度-每天6点、11点、15点、15点运行一次"})
class ScheduleSHZQFundRiskLevelLatest(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fundrisklevel_latest" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fundrisklevel_latest_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fundrisklevel_latest error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 季度更新，季度结束后的第2个交易日更新 定时任务crontab：0 23 * 1,2,4,5,7,8,10,11 *
@ns.route('/priv_funds_sample', doc={"description": "crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class SchedulePfSample(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 priv_funds_sample" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.priv_funds_sample_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 priv_funds_sample error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 半年度更新，08-31之后的第2个工作日更新06-30的数据，03-31之后的第2个工作日更新上一年12-31的数据
@ns.route('/shzq_com_rank_annual', doc={"description": "定时调度 crontab：30 22 1-10 4,9 *"})
class ScheduleShzqComRankAnnual(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_com_rank_annual_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_com_rank_annual_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_com_rank_annual_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 半年度更新，每年4季度结束后的第17个工作日更新截至上一年12月31日的数据；每年2季度结束后的第17个工作日更新截至当年6月30日的数据
@ns.route('/shzq_com_rank_quarterly', doc={"description": "定时调度 crontab：30 22 * 1,2,7 *"})
class ScheduleShzqComRankQuarterly(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_com_rank_quarterly_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_com_rank_quarterly_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_com_rank_annual_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 日频更新
@ns.route('/compute_custom_index', doc={"description": "定时调度 crontab：10 7 * * *"})
class ScheduleComputeCustomIndex(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_compute_custom_index_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_compute_custom_index_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_compute_custom_index_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 月度更新，每月5次：月度结束后的第1-第5个工作日早上9点更新 定时任务crontab： 20 8 1-20 * *
@ns.route('/shzq_return_rank', doc={"description": "定时调度 crontab：20 8 1-20 * *"})
class ScheduleSHZQReturnRank(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_return_rank_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_return_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_return_rank_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_return_rank_his', doc={"description": "手动触发-一次性增补历史数据"})
class ScheduleSHZQReturnRankHis(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 调度执行 shzq_return_rank_his_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_return_rank_his_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 调度 shzq_return_rank_his_task error' % task_id)
            return ResultError(msg='调度出现错误')
        finally:
            pass


# 季度更新，季度结束后的第17个工作日更新
@ns.route('/shzq_profit_rank', doc={"description": "定时调度 crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleSHZQProfitRank(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_profit_rank_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_profit_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_profit_rank_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_profit_rank_his', doc={"description": "手动触发-一次性增补历史数据"})
class ScheduleSHZQProfitRankHis(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 调度执行 shzq_profit_rank_his_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_profit_rank_his_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 调度 shzq_profit_rank_his_task error' % task_id)
            return ResultError(msg='调度出现错误')
        finally:
            pass


# 年度更新，03-31之后的第2个工作日更新上一年12-31的数据
@ns.route('/shzq_wanvprofitrate_rank', doc={"description": "定时调度-每年4月2-10日23点运行 crontab：0 23 2-10 4 *"})
class ScheduleSHZQWANVProfitRateRank(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_wanvprofitrate_rank_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_wanvprofitrate_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_wanvprofitrate_rank_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_wanvprofitrate_rank_his', doc={"description": "手动触发-一次性增补历史数据"})
class ScheduleSHZQWANVProfitRateRankHis(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 调度执行 shzq_wanvprofitrate_rank_his_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_wanvprofitrate_rank_his_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 调度 shzq_wanvprofitrate_rank_his_task error' % task_id)
            return ResultError(msg='调度出现错误')
        finally:
            pass


# 年度更新，03-31之后的第2个工作日更新上一年12-31的数据
@ns.route('/shzq_investor_return_rank', doc={"description": "定时调度-每年4月2-10日23点运行 crontab：20 23 2-10 4 *"})
class ScheduleSHZQInvestorReturnRank(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_investor_return_rank_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_investor_return_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_investor_return_rank_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 月度更新，月度结束后的前5个工作日更新 crontab： 50 8 1-20 * *
@ns.route('/shzq_info_rank', doc={"description": "定时调度 shzq_info_rank，crontab：50 8 1-20 * *"})
class ScheduleSHZQInfoRank(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_info_rank_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_info_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_info_rank_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_info_rank_his', doc={"description": "手动触发-一次性增补历史数据"})
class ScheduleSHZQInfoRankHis(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 调度执行 shzq_info_rank_his_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_info_rank_his_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 调度 shzq_info_rank_his_task error' % task_id)
            return ResultError(msg='调度出现错误')
        finally:
            pass


@ns.route('/shzq_pf_return_rank_mean', doc={"description": "定时调度-每周日早上7：00运行一次"})
class ScheduleSHZQPFReturnRankMean(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_pf_return_rank_mean_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_pf_return_rank_mean_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_pf_return_rank_mean_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/pf_strategy_type_change', doc={"description": "定时调度-每天早上7：30运行一次"})
class SchedulePfStrategyTypeChange(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 pf_strategy_type_change" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.pf_strategy_type_change_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 pf_strategy_type_change error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_cls_bd_etfkeystock', doc={"description": "定时调度-每天早上7：30运行一次"})
class ScheduleShzqClsBdETFKeyStock(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_cls_bd_etfkeystock" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_etfkeystock_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_cls_bd_etfkeystock error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_cls_bd_etfstrategy', doc={"description": "定时调度-每天早上7：30运行一次"})
class ScheduleShzqClsBdETFStrategy(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_cls_bd_etfstrategy" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_etfstrategy_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_cls_bd_etfstrategy error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_adjust_effect_daily', doc={"description": "手动调度-调仓效果增量需要重跑时"})
class ScheduleSHZQAdjustEffectDaily(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_adjust_effect_daily_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_adjust_effect_daily_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_adjust_effect_daily_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_adjust_effect', doc={"description": "手动调度-调仓效果需要跑全量时"})
class ScheduleSHZQAdjustEffect(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_adjust_effect_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_adjust_effect_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_adjust_effect_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_etf_segment', doc={"description": "定时调度-每日早上8：25运行一次"})
class ScheduleSHZQETFSegment(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_etf_segment_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_segment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_etf_segment_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_etf_size_share', doc={"description": "定时调度-每日早上8：20运行一次"})
class ScheduleSHZQETFSizeShare(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_etf_size_share_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_size_share_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_etf_size_share_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 季度更新，季度结束后的第17个工作日更新 定时任务crontab：0 23 * 1,2,4,5,7,8,10,11 *
@ns.route('/shzq_fundmanager_compositeindex', doc={"description": "crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleShzqFundManagerCompositeIndex(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fundmanager_compositeindex" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fundmanager_compositeindex_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fundmanager_compositeindex error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/etf_score_result', doc={"description": "定时调度 每周二早上9:00运行一次"})
class ScheduleShzqEtfScoreResult(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 etf_score_result" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_score_result_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 etf_score_result error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/etf_indicator_result', doc={"description": "定时调度 每日早上8：30运行一次"})
class ScheduleShzqEtfIndicatorResult(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 etf_indicator_result" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_indicator_result_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 etf_indicator_result error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_investadvisor_top3', doc={"description": "定时调度-每日早上8：00运行一次"})
class ScheduleSHZQInvestadvisorTop3(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_investadvisor_top3_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_investadvisor_top3_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_investadvisor_top3_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_investadvisor_performance', doc={"description": "定时调度-每日早上7：30运行一次"})
class ScheduleSHZQInvestadvisorPerformance(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_investadvisor_performance_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_investadvisor_performance_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_investadvisor_performance_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fund_interval_return_monthly', doc={"description": "定时调度-每日凌晨3点运行一次"})
class ScheduleFundIntervalReturnMonthly(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fund_interval_return_monthly_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fund_interval_return_monthly_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fund_interval_return_monthly_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_bd_investor_return', doc={"description": "定时调度-每年4月2-10日23点运行 crontab：20 23 2-10 4 *"})
class ScheduleSHZQBDInvestorReturn(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_bd_investor_return_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_bd_investor_return_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_bd_investor_return_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_portfolio_performance', doc={"description": "定时调度-每日凌晨2点运行一次"})
class ScheduleSHZQPortfolioPerformance(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_portfolio_performance_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_portfolio_performance_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_portfolio_performance_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_portfolio_return', doc={"description": "定时调度-每日凌晨2点运行一次"})
class ScheduleSHZQPortfolioReturn(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_portfolio_return_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_portfolio_return_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_portfolio_return_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass

@ns.route('/shzq_company_event', doc={"description": "定时调度 每天早上8:00运行一次"})
class ScheduleShzqCompanyEvent(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_company_event" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_company_event_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_company_event error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/etf_indicator', doc={"description": "定时调度 每周二早上8:00运行一次"})
class ScheduleShzqEtfIndicator(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 etf_indicator" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_indicator_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 etf_indicator error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_etfredemption_daily', doc={"description": "定时调度 每日早上7：30运行一次"})
class ScheduleShzqClsBdETFRedemptionDaily(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_etfredemption_daily" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_etfredemption_daily_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_etfredemption_daily error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_etf_type_change_his', doc={"description": "定时调度 每日凌晨0：30运行一次"})
class ScheduleSHZQETFTypeChangeHis(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_etf_type_change_his_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_type_change_his_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_etf_type_change_his_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_etf_type_change_daily', doc={"description": "定时调度-每日08:30点运行一次"})
class ScheduleSHZQETFTypeChangeDaily(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_etf_type_change_daily_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_type_change_daily_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_etf_type_change_daily_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_etf_issue_latest', doc={"description": "定时调度-每日9点运行一次"})
class ScheduleSHZQETFIssueLatest(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_etf_issue_latest_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_etf_issue_latest_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_etf_issue_latest_task error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_etfdiscountratio', doc={"description": "定时调度 每日早上7：30运行一次"})
class ScheduleShzqClsBdETFDiscountRatio(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_etfdiscountratio" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_etfdiscountratio_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_etfdiscountratio error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_etfavgamount', doc={"description": "定时调度 每日早上7：30运行一次"})
class ScheduleShzqClsBdETFAvgAmount(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_etfavgamount" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_etfavgamount_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_etfavgamount error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_fundperformance_etf', doc={"description": "定时调度 每日早上7：30运行一次"})
class ScheduleShzqClsBdFundPerformanceETF(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_fundperformance_etf" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_fundperformance_etf_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_fundperformance_etf error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/manager_ability_radar', doc={"description": "定时调度manager_ability_radar，crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleShzqManagerAbilityRadar(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 manager_ability_radar" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_manager_ability_radar_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 manager_ability_radar error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fundfourelements', doc={"description": "定时调度-每天早上6:30点运行一次"})
class ScheduleFundFourElements(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fundfourelements" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fundfourelements_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fundfourelements error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fmattribute_accession', doc={"description": "定时调度-每日23点运行一次"})
class ScheduleSHZQFMAttributeAccession(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fmattribute_accession" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fmattribute_accession_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fmattribute_accession error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_fmattribute_cntsize', doc={"description": "定时调度-每日凌晨1点运行一次"})
class ScheduleSHZQFMAttributeCntSize(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_fmattribute_cntsize" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_fmattribute_cntsize_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_fmattribute_cntsize error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_cls_interval_return', doc={"description": "定时调度-每日8点运行一次"})
class ScheduleCLSIntervalReturn(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_interval_return" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_interval_return_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_interval_return error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 季度更新，季度结束后的第17个工作日更新 定时任务crontab： 0 23 * 1,2,4,5,7,8,10,11 *
@ns.route('/cls_bd_companyprofit', doc={"description": "定时调度 cls_bd_companyprofit，crontab： 0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleClsBDCompanyProfit(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_companyprofit" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_companyprofit_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_companyprofit error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 一般在季度结束后25个工作日内，每日检查评级表是否更新，如果更新并且目标表里没有当期数据，则运行
@ns.route('/cls_bd_fivestarcompany', doc={"description": "定时调度 cls_bd_fivestarcompany，crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleClsBDFiveStarCompany(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_fivestarcompany" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_fivestarcompany_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_fivestarcompany error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_etfredemption', doc={"description": "定时调度 cls_bd_etfredemption，每周日中午12：00运行一次"})
class ScheduleClsBDETFRedemption(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_etfredemption" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_etfredemption_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_etfredemption error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_fundperformance', doc={"description": "定时调度 cls_bd_fundperformance，每日早上7：30运行一次"})
class ScheduleClsBDFundPerformance(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_fundperformance" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_fundperformance_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_fundperformance error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 月度更新，月度结束后的第5个工作日更新  定时任务(时间在夏普比率及排名任务之后) crontab： 30 23 5-20 * *
@ns.route('/cls_bd_performance', doc={"description": "定时调度 cls_bd_performance，crontab：30 23 5-20 * *"})
class ScheduleClsBDPerformance(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_performance" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_performance_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_performance error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 季度更新，季度结束后的第17个工作日更新 定时任务crontab： 0 23 * 1,2,4,5,7,8,10,11 *
@ns.route('/cls_bd_totalprofit', doc={"description": "定时调度 cls_bd_totalprofit，crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleClsBDTotalProfit(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_totalprofit" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_totalprofit_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_totalprofit error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 半年度更新，08-30之后的第2个工作日更新06-30的数据，03-31之后的第2个工作日更新上一年12-31的数据
@ns.route('/cls_bd_wanvprofitrate', doc={"description": "定时调度 cls_bd_wanvprofitrate，crontab：0 23 1-10 4,9 *"})
class ScheduleClsBDWANVProfitRate(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_wanvprofitrate" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_wanvprofitrate_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_wanvprofitrate error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 季度末后两个月内，每日检查评级表是否更新，如果更新并且目标表里没有当期数据，则运行
@ns.route('/cls_bd_fivestar', doc={"description": "定时调度 cls_bd_fivestar，crontab：0 23 * 1,2,4,5,7,8,10,11 *"})
class ScheduleClsBDFivestar(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 cls_bd_fivestar" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_cls_bd_fivestar_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 cls_bd_fivestar error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


# 月度更新，月度结束后的第5个工作日更新 定时任务(时间在cls_bd_performance任务之前) crontab： 0 23 5-20 * *
# 20240826 优化
# 月度更新，月度结束后的前5个工作日更新 crontab： 0 9 1-20 * *
@ns.route('/shzq_sharpe_rank', doc={"description": "定时调度 shzq_sharpe_rank，crontab：0 9 1-20 * *"})
class ScheduleSHZQSharpeRank(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_sharpe_rank" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_sharpe_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_sharpe_rank error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/shzq_sharpe_rank_his', doc={"description": "手动触发-一次性增补历史数据"})
class ScheduleSHZQSharpeRankHis(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 调度执行 shzq_sharpe_rank_his" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_sharpe_rank_his_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 调度 shzq_sharpe_rank_his error' % task_id)
            return ResultError(msg='调度出现错误')
        finally:
            pass


@ns.route('/cls_bd_themefund', doc={"description": "定时调度 shzq_cls_bd_themefund，每日上午8：30运行一次"})
class ScheduleClsBDThemeFund(BaseResource):
    """ 定时调度计算 """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s] 定时调度执行 shzq_cls_bd_themefund" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.cls_bd_themefund_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s] 定时调度 shzq_cls_bd_themefund error' % task_id)
            return ResultError(msg='定时调度出现错误')
        finally:
            pass


@ns.route('/fund_type_deployment', doc={"description": "定时调度fund_type_deployment计算，每天22:30、12:30"})
class ScheduleFundTypeDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算fund_type_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_type_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度fund_type_deployment计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_classify_deployment', doc={"description": "定时调度fund_classify_deployment计算，每天22:30、12:30"})
class ScheduleFundClassifyDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算fund_classify_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_classify_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度fund_classify_deployment计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_advisor_deployment', doc={"description": "定时调度fund_advisor_deployment计算，每日24:00"})
class ScheduleFundAdvisorFeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算fund_advisor_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_advisor_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度fund_advisor_deployment计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_rating_return_deployment', doc={"description": "定时调度fund_rating_return_deployment计算，每天3点 运行一次"})
class ScheduleFundRatingReturnDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算fund_rating_return_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_rating_return_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度fund_rating_return_deployment计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/my_cal_portfolio_quartly', doc={"description": "定时调度my_cal_portfolio_quartly计算，定时在2月1，5月1，8月1，和11月1日"})
class ScheduleMyCalPortfolioQuartly(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算my_cal_portfolio_quartly" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.my_cal_portfolio_quartly_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度my_cal_portfolio_quartly计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_return_risk_rank', doc={"description": "calculate_fund_return_risk_rank计算，定时在3点"})
class ScheduleCalculateFundReturnRiskRank(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算calculate_fund_return_risk_rank" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_return_risk_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度calculate_fund_return_risk_rank计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/manager_information_daily', doc={"description": "需要定时每天17点运行"})
class ScheduleManagerInformationDaily(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算manager_information_daily" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.manager_information_daily_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度manager_information_daily计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_labels_deployment', doc={"description": "每天0点"})
class ScheduleFundLabelsDeployment(BaseResource):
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
        logger.info("[taskId:%s]fund_labels_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_labels_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]fund_labels_deployment,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_change_deployment', doc={"description": "每天21:30、11:30"})
class ScheduleFundChangeDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算fund_change_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_change_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度fund_change_deployment计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/update_scenarios', doc={"description": "每天0点"})
class ScheduleUpdateScenarios(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算update_scenarios" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_scenarios_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度update_scenarios计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/update_all_clients_holding_revenue', doc={"description": "每天凌晨1:00跑一次"})
class ScheduleUpdateAllClientsHoldingRevenue(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算update_all_clients_holding_revenue" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_all_clients_holding_revenue_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度update_all_clients_holding_revenue计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


# @ns.route('/get_tracking_data_server', doc={"description": "每天凌晨3:00各跑一次"})
# class ScheduleGetTrackingDataServer(BaseResource):
#     """
#       定时调度计算
#     """
#
#     def __init__(self, *args, **kwargs):
#         super().__init__(*args, **kwargs)
#         self.parser.add_argument('name', required=True, type=str,
#                                  location=['form', 'json', 'args', 'files', 'values', 'headers'])
#
#     @ns.expect(scheduledRequestParams)
#     @ns.marshal_with(scheduledResponse)
#     def post(self):
#         data = api.payload
#         task_id = GetUUID.getTaskId(data)
#         logger.info("[taskId:%s]定时调度计算 get_tracking_data_server" % task_id)
#         try:
#             data = {"taskId": task_id}
#             scheduled_tasks.get_tracking_data_server_task.apply_async(kwargs={'task_id': task_id})
#             return ResultSuccess(data=data)
#         except Exception as e:
#             logger.exception('[taskId:%s]定时调度 get_tracking_data_server,error' % task_id)
#             return ResultError(msg='定时调度计算出现错误')
#         finally:
#             pass


# @ns.route('/get_stats_data', doc={"description": "每天凌晨4:00各跑一次"})
# class ScheduleUpdateUserClientsHoldingRevenue(BaseResource):
#     """
#       定时调度计算
#     """
#
#     def __init__(self, *args, **kwargs):
#         super().__init__(*args, **kwargs)
#         self.parser.add_argument('name', required=True, type=str,
#                                  location=['form', 'json', 'args', 'files', 'values', 'headers'])
#
#     @ns.expect(scheduledRequestParams)
#     @ns.marshal_with(scheduledResponse)
#     def post(self):
#         data = api.payload
#         task_id = GetUUID.getTaskId(data)
#         logger.info("[taskId:%s]定时调度计算 get_stats_data" % task_id)
#         try:
#             data = {"taskId": task_id}
#             scheduled_tasks.get_stats_data_task.apply_async(kwargs={'task_id': task_id})
#             return ResultSuccess(data=data)
#         except Exception as e:
#             logger.exception('[taskId:%s]定时调度 get_stats_data,error' % task_id)
#             return ResultError(msg='定时调度计算出现错误')
#         finally:
#             pass


# @ns.route('/top_ten_stocks_style_deployment', doc={"description": "每月1日凌晨2:00运行"})
# class ScheduleUpdateTopTenStocksStyleDeployment(BaseResource):
#     """
#       定时调度计算
#     """
#
#     def __init__(self, *args, **kwargs):
#         super().__init__(*args, **kwargs)
#         self.parser.add_argument('name', required=True, type=str,
#                                  location=['form', 'json', 'args', 'files', 'values', 'headers'])
#
#     @ns.expect(scheduledRequestParams)
#     @ns.marshal_with(scheduledResponse)
#     def post(self):
#         data = api.payload
#         task_id = GetUUID.getTaskId(data)
#         logger.info("[taskId:%s]定时调度计算 top_ten_stocks_style_deployment" % task_id)
#         try:
#             data = {"taskId": task_id}
#             scheduled_tasks.top_ten_stocks_style_deployment_task.apply_async(kwargs={'task_id': task_id})
#             return ResultSuccess(data=data)
#         except Exception as e:
#             logger.exception('[taskId:%s]定时调度 top_ten_stocks_style_deployment,error' % task_id)
#             return ResultError(msg='定时调度计算出现错误')
#         finally:
#             pass


@ns.route('/risk_indicators_kind_stats_deployment', doc={"description": "每天凌晨2:00各跑一次"})
class ScheduleRiskIndicatorsKindStatsDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 risk_indicators_kind_stats_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.risk_indicators_kind_stats_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 risk_indicators_kind_stats_deployment,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_assetallocation_mean_deployment', doc={"description": "2月1日，5月1日， 8月1日， 11月1日 运行"})
class ScheduleFundAssetallocationMeanDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_assetallocation_mean_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_assetallocation_mean_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_assetallocation_mean_deployment,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/cal_index_indicators_deployment', doc={"description": "每天凌晨2:00各跑一次"})
class ScheduleCalIndexIndicatorsDeployment(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 cal_index_indicators_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.cal_index_indicators_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 cal_index_indicators_deployment,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/product_summary', doc={"description": "每天凌晨1:00各跑一次"})
class ScheduleProductSummary(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 product_summary" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.product_summary_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 product_summary,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/update_fund_factor_exposures', doc={"description": "每天23点"})
class ScheduleUpdateFundFactorExposures(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 update_fund_factor_exposures" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_fund_factor_exposures_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 update_fund_factor_exposures,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_company_info', doc={"description": "每天凌晨1:00各跑一次"})
class ScheduleSyncFundCompanyInfoTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_company_info" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_company_info_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_company_info,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/update_fund_key_factor_exposures', doc={"description": "每天凌晨23:00各跑一次"})
class ScheduleUpdateFundKeyFactorExposuresTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 update_fund_key_factor_exposures" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_fund_key_factor_exposures_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 update_fund_key_factor_exposures,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_quick_select_labels', doc={"description": "每周一凌晨1:00各跑一次"})
class ScheduleFundQuickSelectLabelsTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_quick_select_labels" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_quick_select_labels_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_quick_select_labels,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/warning_v16', doc={"description": "每天11:00各跑一次"})
class ScheduleWarningV16Task(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 warning_v16" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.warning_v16_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 warning_v16,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/good_pools_rev_history', doc={"description": "每天凌晨2点运行"})
class ScheduleGoodPoolsRevHistoryTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 good_pools_rev_history" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.good_pools_rev_history_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 good_pools_rev_history,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_bond_style_BondStyle', doc={"description": "每周末跑"})
class ScheduleFundBondStyleBondStyleTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_bond_style_BondStyle_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_bond_style_BondStyle_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_bond_style_BondStyle_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/user_portfolio_indicators_calculator', doc={"description": "每天早上5点的"})
class ScheduleUserPortfolioIndicatorsCalculatorTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 user_portfolio_indicators_calculator" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.user_portfolio_indicators_calculator_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 user_portfolio_indicators_calculator,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/managerScenarioAnalysis', doc={"description": "每天跑早上1点的"})
class ScheduleManagerScenarioAnalysisTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 ManagerScenarioAnalysis" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.managerScenarioAnalysisTask.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 ManagerScenarioAnalysis,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/SHZQmanagerScenarioAnalysis', doc={"description": "每天跑早上1点的"})
class ScheduleSHZQManagerScenarioAnalysisTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 SHZQManagerScenarioAnalysis" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.SHZQmanagerScenarioAnalysisTask.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 SHZQManagerScenarioAnalysis,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_manager_radar_chart', doc={"description": "每月9号0点"})
class ScheduleFundManagerRadarChartTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_manager_radar_chart" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fundManagerRadarChartTask.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_manager_radar_chart,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_size', doc={"description": "定时调度 sync_fund_size 每天 2:00"})
class ScheduleSyncFundSize(BaseResource):
    """
      定时调度 sync_fund_size 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_size " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_size_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_size 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_size 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_keystock', doc={"description": "定时调度 sync_fund_keystock 每天 2:00"})
class ScheduleSyncFundKeyStock(BaseResource):
    """
      定时调度 sync_fund_keystock 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_keystock " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_keystock_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_keystock 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_keystock 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_stockdetail', doc={"description": "定时调度 sync_fund_stockdetail 每天 2:00"})
class ScheduleSyncFundStockDetail(BaseResource):
    """
      定时调度 sync_fund_stockdetail 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_stockdetail " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_stockdetail_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_stockdetail 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_stockdetail 计算出现错误')
        finally:
            pass


@ns.route('/sync_qdii_keystock', doc={"description": "定时调度 sync_qdii_keystock 每天 2:00"})
class ScheduleSyncQDIIKeyStock(BaseResource):
    """
      定时调度 sync_qdii_keystock 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_qdii_keystock " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_qdii_keystock_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_qdii_keystock 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_qdii_keystock 计算出现错误')
        finally:
            pass


@ns.route('/sync_qdii_stockdetail', doc={"description": "定时调度 sync_qdii_stockdetail 每天 2:00"})
class ScheduleSyncQDIIStockDetail(BaseResource):
    """
      定时调度 sync_qdii_stockdetail 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_qdii_stockdetail " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_qdii_stockdetail_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_qdii_stockdetail 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_qdii_stockdetail 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_assetallocation', doc={"description": "定时调度 sync_fund_assetallocation 每天 2:00"})
class ScheduleSyncFundAssetAllocation(BaseResource):
    """
      定时调度 sync_fund_assetallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_assetallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_assetallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_assetallocation 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_assetallocation 计算出现错误')
        finally:
            pass


@ns.route('/fund_radar_chart', doc={"description": "每月9号"})
class ScheduleFundRadarChart(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_radar_chart" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fundRadarChartTask.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_radar_chart,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/save_fund_factor_attribution_multithreading', doc={"description": "每个月3号 3:00"})
class ScheduleFundFactorAttrMulti(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 save_fund_factor_attribution_multithreading" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.save_fund_factor_attribution_multithreading_Task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 save_fund_factor_attribution_multithreading,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/save_fund_multi_brinson_multithreading', doc={"description": "每个月3号 3:00"})
class ScheduleFundBrinsonMulti(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 save_fund_multi_brinson_multithreading" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.save_fund_multi_brinson_multithreading_Task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 save_fund_multi_brinson_multithreading,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/save_fund_industry_contribution_multithreading', doc={"description": "每个月3号 3:00"})
class ScheduleFundIndustryContrMulti(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 save_fund_industry_contribution_multithreading" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.save_fund_industry_contribution_multithreading_Task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 save_fund_industry_contribution_multithreading,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/save_fund_indicators_multithreading', doc={"description": "每个月3号 3:00"})
class ScheduleFundIndicatorsMulti(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 save_fund_indicators_multithreading" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.save_fund_indicators_multithreading_Task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 save_fund_indicators_multithreading,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/manager_classifier', doc={"description": "定时调度manager_classifier计算，每季度前5天運行"})
class ScheduleManagerClassifier(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 manager_classifier" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.manager_classifier_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 manager_classifier 计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/manager_index_daily', doc={"description": "定时调度manager_index_daily计算，每天23点"})
class ScheduleManagerIndexDaily(BaseResource):
    """
      定时调度manager_index_daily计算
        manager_index_daily, cal_indicators_daily, cal_indicators_year_daily这几个每天下午或者晚上跑。
        先要跑了manager_index_daily再跑后面俩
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
        logger.info("[taskId:%s]定时调度计算manager_index_daily" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.manager_index_daily_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度manager_index_daily计算,error' % task_id)
            return ResultError(msg='定时调度manager_index_daily计算出现错误')
        finally:
            pass


@ns.route('/sync_stock_daily_quote', doc={"description":
                                              "定时调度 sync_stock_daily_quote 每天15:00 到 20:00 每10分钟一次"})
class ScheduleSyncStockDailyQuote(BaseResource):
    """
      定时调度 sync_stock_daily_quote_quick 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_stock_daily_quote_quick " % task_id)
        try:
            data = {"taskId": task_id}
            tSysTaskJsid = TSysTaskJsidResource().query_by_task_name('sync_stock_daily_quote_quick')
            QT_Performance_df = QT_Performance.get_data_by_jsid(tSysTaskJsid.jsid)
            if QT_Performance_df.empty:
                start_time = datetime.now()
                TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=start_time,
                                                         progress=1, status="2",
                                                         insert_rows=0)
                data['no_exec_task'] = True
            else:
                max_jsid = QT_Performance_df['jsid'].iloc[-1]
                innercodes = QT_Performance_df['innercode'].values.tolist()
                logger.info("sync_stock_daily_quote_quick:" + task_id + " size:" + str(len(innercodes)))
                stock_information_df = SecuMain.get_secucodes(innercodes)
                secucodes = stock_information_df['SecuCode'].values.tolist()
                # secucodes = None
                celery_uuid = scheduled_tasks.sync_stock_daily_quote_task.apply_async(
                    kwargs={'task_id': task_id, 'secucodes': secucodes})
                TSysTaskJsidResource().update_jsid_by_task_name('sync_stock_daily_quote_quick', max_jsid)
                TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_stock_daily_quote_quick 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_stock_daily_quote_quick 计算出现错误')
        finally:
            pass


@ns.route('/sync_kc_stock_daily_quote', doc={"description":
                                                 "定时调度 sync_kc_stock_daily_quote 每天15:00 到 20:00 每10分钟一次"})
class ScheduleSyncKCStockDailyQuote(BaseResource):
    """
      定时调度 sync_kc_stock_daily_quote_quick 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_kc_stock_daily_quote_quick " % task_id)
        try:
            data = {"taskId": task_id}
            tSysTaskJsid = TSysTaskJsidResource().query_by_task_name('sync_kc_stock_daily_quote_quick')
            LC_STIBPerformance_df = LC_STIBPerformance.get_data_by_jsid(tSysTaskJsid.jsid)
            if LC_STIBPerformance_df.empty:
                start_time = datetime.now()
                TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=start_time,
                                                         progress=1, status="2",
                                                         insert_rows=0)
            else:
                max_jsid = LC_STIBPerformance_df['jsid'].iloc[-1]
                innercodes = LC_STIBPerformance_df['innercode'].values.tolist()
                logger.info("sync_kc_stock_daily_quote_quick:" + task_id + " size:" + str(len(innercodes)))
                stock_information_df = SecuMain.get_secucodes(innercodes)
                secucodes = stock_information_df['SecuCode'].values.tolist()
                # secucodes = None
                celery_uuid = scheduled_tasks.sync_kc_stock_daily_quote_task.apply_async(
                    kwargs={'task_id': task_id, 'secucodes': secucodes})
                TSysTaskJsidResource().update_jsid_by_task_name('sync_kc_stock_daily_quote_quick', max_jsid)
                TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_kc_stock_daily_quote_quick 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_kc_stock_daily_quote_quick 计算出现错误')
        finally:
            pass


@ns.route('/cal_indicators_year', doc={"description": "定时调度cal_indicators_year_daily计算，每月8日0点"})
class ScheduleCalIndicatorsYear(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算cal_indicators_year" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.cal_indicators_year_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度cal_indicators_year计算,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/cal_indicators_subclass', doc={"description": "定时调度 cal_indicators_subclass 计算，每天0点"})
class ScheduleCalIndicatorsSubclassTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 cal_indicators_subclass" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.cal_indicators_subclass_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 cal_indicators_subclass,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/define_fund_stock_style', doc={"description": "定时调度 define_fund_stock_style 每天4:00"})
class ScheduleDefineFundStockStyle(BaseResource):
    """
      定时调度 define_fund_stock_style 计算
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
        logger.info("[taskId:%s]定时调度计算 define_fund_stock_style " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.define_fund_stock_style_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 define_fund_stock_style 计算, error' % task_id)
            return ResultError(msg='定时调度 define_fund_stock_style 计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_accuunit_return',
          doc={"description": "定时调度 calculate_fund_accuunit_return 每天 20:30, 22:30, 1:30"})
class ScheduleCalculateFundAccuunitReturn(BaseResource):
    """
      定时调度 calculate_fund_accuunit_return 计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        start_time = datetime.now()
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 calculate_fund_accuunit_return " % task_id)
        try:
            result = SecucodesBatchUtil.exec_batch_task(data, task_id, "calculate_fund_accuunit_return",
                                                        scheduled_tasks.calculate_fund_accuunit_return_task, start_time,
                                                        fund_type='non_monetary_fund')
            return result
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_accuunit_return 计算,error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_accuunit_return 计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_accuunit_return_quick', doc={"description":
                                                            "定时调度 calculate_fund_accuunit_return_quick 每10分钟一次"})
class ScheduleCalculateFundAccuunitReturnQuick(BaseResource):
    """
      定时调度 calculate_fund_accuunit_return_quick 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_accuunit_return_quick " % task_id)
        try:
            data = {"taskId": task_id}
            tSysTaskJsid = TSysTaskJsidResource().query_by_task_name('calculate_fund_accuunit_return_quick')
            fundNetValue_df = MF_NetValue.get_data_by_jsid(tSysTaskJsid.jsid)
            if fundNetValue_df.empty:
                start_time = datetime.now()
                logger.info("[taskId:%s]定时调度计算 calculate_fund_accuunit_return_quick 无数据" % task_id)
                TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=start_time,
                                                         progress=1, status="2",
                                                         insert_rows=0, level=0)
                data['no_exec_task'] = True
            else:
                max_jsid = fundNetValue_df['jsid'].iloc[-1]
                innercodes = fundNetValue_df['innercode'].values.tolist()
                logger.info("calculate_fund_accuunit_return_quick:" + task_id + " size:" + str(len(innercodes)))
                fund_information_df = fund_information.get_fund_secucodes(innercodes)
                secucodes = fund_information_df['SecuCode'].values.tolist()
                celery_uuid = scheduled_tasks.calculate_fund_accuunit_return_task.apply_async(
                    kwargs={'task_id': task_id, 'secucodes': secucodes})
                TSysTaskJsidResource().update_jsid_by_task_name('calculate_fund_accuunit_return_quick', max_jsid)
                TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_accuunit_return_quick 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_accuunit_return_quick 计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_complex_return', doc={"description": "定时调度 calculate_fund_complex_return 每天 20:00, 22:00"})
class ScheduleCalculateFundComplexReturn(BaseResource):
    """
      定时调度 calculate_fund_complex_return 计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        start_time = datetime.now()
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 calculate_fund_complex_return " % task_id)
        try:
            result = SecucodesBatchUtil.exec_batch_task(data, task_id, "calculate_fund_complex_return",
                                                        scheduled_tasks.calculate_fund_complex_return_task, start_time, fund_type='all')
            return result
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_complex_return 计算,error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_complex_return 计算出现错误')
        finally:
            pass


@ns.route('/calculate_funds_period_return', doc={"description": "定时调度 calculate_funds_period_return 每天 5:00 "})
class ScheduleCalculateFundsPeriodReturn(BaseResource):
    """
      定时调度 calculate_funds_period_return 计算
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.parser.add_argument('name', required=True, type=str,
                                 location=['form', 'json', 'args', 'files', 'values', 'headers'])

    @ns.expect(scheduledRequestParams)
    @ns.marshal_with(scheduledResponse)
    def post(self):
        start_time = datetime.now()
        data = api.payload
        task_id = GetUUID.getTaskId(data)
        logger.info("[taskId:%s]定时调度计算 calculate_funds_period_return " % task_id)
        try:
            result = SecucodesBatchUtil.exec_batch_task(data, task_id, "calculate_funds_period_return",
                                                        scheduled_tasks.calculate_funds_period_return_task, start_time, fund_type='all')
            return result
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_funds_period_return 计算,error' % task_id)
            return ResultError(msg='定时调度 calculate_funds_period_return 计算出现错误')
        finally:
            pass

@ns.route('/calculate_fund_complex_return_quick', doc={"description":
                                                           "定时调度 calculate_fund_complex_return_quick 每3分钟一次"})
class ScheduleCalculateFundComplexReturnQuick(BaseResource):
    """
      定时调度 calculate_fund_complex_return_quick 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_complex_return_quick " % task_id)
        try:
            data = {"taskId": task_id}
            tSysTaskJsid = TSysTaskJsidResource().query_by_task_name('calculate_fund_complex_return_quick')
            fundNetValueRe_df = MF_FundNetValueRe.get_data_by_jsid(tSysTaskJsid.jsid)
            if fundNetValueRe_df.empty:
                start_time = datetime.now()
                TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=start_time,
                                                         progress=1, status="2",
                                                         insert_rows=0)
                data['no_exec_task'] = True
            else:
                max_jsid = fundNetValueRe_df['jsid'].iloc[-1]
                innercodes = fundNetValueRe_df['innercode'].values.tolist()
                logger.info("calculate_fund_complex_return_quick:" + task_id + " size:" + str(len(innercodes)))
                fund_information_df = fund_information.get_fund_secucodes(innercodes)
                secucodes = fund_information_df['SecuCode'].values.tolist()
                celery_uuid = scheduled_tasks.calculate_fund_complex_return_task.apply_async(
                    kwargs={'task_id': task_id, 'secucodes': secucodes})
                TSysTaskJsidResource().update_jsid_by_task_name('calculate_fund_complex_return_quick', max_jsid)
                TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_complex_return_quick 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_complex_return_quick 计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_complex_return_orig', doc={"description":
                                                          "定时调度 calculate_fund_complex_return_orig 每天 21:00, 23:00, 3:30"})
class ScheduleCalculateFundComplexReturnOrig(BaseResource):
    """
      定时调度 calculate_fund_complex_return_orig 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_complex_return_orig " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_complex_return_orig_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_complex_return_orig 计算,error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_complex_return_orig 计算出现错误')
        finally:
            pass


@ns.route('/calculate_period_return_ranking', doc={"description":
                                                       "定时调度 calculate_period_return_ranking 每日2点"})
class ScheduleCalculatePeriodReturnRanking(BaseResource):
    """
      定时调度 calculate_period_return_ranking 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_period_return_ranking " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_period_return_ranking_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_period_return_ranking 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_period_return_ranking 计算出现错误')
        finally:
            pass

@ns.route('/calculate_period_return_ranking_weekend', doc={"description":
                                                       "定时调度 calculate_period_return_ranking_weekend 周六9点"})
class ScheduleCalculatePeriodReturnRankingWeekend(BaseResource):
    """
      定时调度 calculate_period_return_ranking 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_period_return_ranking " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_period_return_ranking_weekend_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_period_return_ranking 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_period_return_ranking 计算出现错误')
        finally:
            pass



@ns.route('/sync_index_daily_quote',
          doc={"description": "定时调度 sync_index_daily_quote 每日 8:30 AM、3:30 PM、6:30 PM、9:30 PM"})
class ScheduleSyncIndexDailyQuote(BaseResource):
    """
      定时调度 sync_index_daily_quote 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_index_daily_quote " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_index_daily_quote_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_index_daily_quote 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_index_daily_quote 计算出现错误')
        finally:
            pass

@ns.route('/sync_index_daily_all_quote',
          doc={"description": "定时调度 sync_index_daily_all_quote 跑全部数据，需要时在启动"})
class ScheduleSyncIndexDailyAllQuote(BaseResource):
    """
      定时调度 sync_index_daily_all_quote 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_index_daily_all_quote " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_index_daily_all_quote_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_index_daily_all_quote 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_index_daily_all_quote 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_industryallocation', doc={"description": "定时调度 sync_fund_industryallocation 每天 2:00"})
class ScheduleSyncFundIndustryAllocation(BaseResource):
    """
      定时调度 sync_fund_industryallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_industryallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_industryallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_industryallocation 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_industryallocation 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_funds', doc={"description": "定时调度 sync_manager_funds 每天 0:00"})
class ScheduleSyncManagerFunds(BaseResource):
    """
      定时调度 sync_manager_funds 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_funds " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_funds_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_funds 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_manager_funds 计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_indicators', doc={"description": "定时调度 calculate_fund_indicators 每天 4:00"})
class ScheduleCalculateFundIndicators(BaseResource):
    """
      定时调度 calculate_fund_indicators 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_indicators " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_indicators_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_indicators 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_indicators 计算出现错误')
        finally:
            pass

@ns.route('/calculate_fund_indicators_new', doc={"description": "定时调度 calculate_fund_indicators_new 每天 4:00"})
class ScheduleCalculateFundIndicatorsNew(BaseResource):
    """
      定时调度 calculate_fund_indicators 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_indicators_new " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_indicators_new_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_indicators_new 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_indicators_new 计算出现错误')
        finally:
            pass

@ns.route('/calculate_fund_indicators_weekend', doc={"description": "定时调度 calculate_fund_indicators_weekend 每天 4:00"})
class ScheduleCalculateFundIndicatorsWeekend(BaseResource):
    """
      定时调度 calculate_fund_indicators 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_indicators_weekend " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_indicators_weekend_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_indicators_weekend 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_indicators_weekend 计算出现错误')
        finally:
            pass

@ns.route('/calculate_fund_manager_interval_rank', doc={"description": "定时调度 calculate_fund_manager_interval_rank 每天 4:00"})
class ScheduleCalculateFundManagerIntervalRank(BaseResource):
    """
      定时调度 calculate_fund_indicators 计算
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_manager_interval_rank " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_manager_interval_rank_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_manager_interval_rank 计算, error' % task_id)
            return ResultError(msg='定时调度 calculate_fund_manager_interval_rank 计算出现错误')
        finally:
            pass

@ns.route('/sync_fund_bondtype', doc={"description": "定时调度 sync_fund_bondtype 每天 2:00"})
class ScheduleSyncFundBondType(BaseResource):
    """
      定时调度 sync_fund_bondtype 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_bondtype " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_bondtype_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_bondtype 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_bondtype 计算出现错误')
        finally:
            pass


@ns.route('/sync_qdii_assetallocation', doc={"description": "定时调度 sync_qdii_assetallocation 每天 2:00"})
class ScheduleSyncQDIIAssetAllocation(BaseResource):
    """
      定时调度 sync_qdii_assetallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_qdii_assetallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_qdii_assetallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_qdii_assetallocation 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_qdii_assetallocation 计算出现错误')
        finally:
            pass


@ns.route('/zj_fund_labels_deployment', doc={"description": "每天0点"})
class ScheduleZJFundLabelsDeployment(BaseResource):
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
        logger.info("[taskId:%s]zj_fund_labels_deployment" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.zj_fund_labels_deployment_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]zj_fund_labels_deployment,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/save_fund_asset_type', doc={"description": "定时调度 save_fund_asset_type 每天 24:00"})
class ScheduleSaveFundAssetType(BaseResource):
    """
      定时调度 save_fund_asset_type 计算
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
        logger.info("[taskId:%s]定时调度计算 save_fund_asset_type " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.save_fund_asset_type_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 save_fund_asset_type 计算, error' % task_id)
            return ResultError(msg='定时调度 save_fund_asset_type 计算出现错误')
        finally:
            pass


@ns.route('/cal_shzq_manager_indicators', doc={"description": "定时调度 cal_shzq_manager_indicators 每天 3:00"})
class ScheduleCalSHZQManagerIndicators(BaseResource):
    """
      定时调度 cal_shzq_manager_indicators 计算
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
        logger.info("[taskId:%s]定时调度计算 cal_shzq_manager_indicators " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.cal_shzq_manager_indicators_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 cal_shzq_manager_indicators 计算,error' % task_id)
            return ResultError(msg='定时调度 cal_shzq_manager_indicators 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_sectorallocation', doc={"description": "定时调度 sync_fund_sectorallocation 每天 2:00"})
class ScheduleSyncFundSectorAllocation(BaseResource):
    """
      定时调度 sync_fund_sectorallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_sectorallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_sectorallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_sectorallocation 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_sectorallocation 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_keybond', doc={"description": "定时调度 sync_fund_keybond 每天 2:00"})
class ScheduleSyncFundKeyBond(BaseResource):
    """
      定时调度 sync_fund_keybond 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_keybond " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_keybond_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_keybond 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_keybond 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_assetallocation', doc={"description": "定时调度 sync_manager_assetallocation 每天 4:00"})
class ScheduleSyncManagerAssetAllocation(BaseResource):
    """
      定时调度 sync_manager_assetallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_assetallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_assetallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_assetallocation 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_assetallocation 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_keystock', doc={"description": "定时调度 sync_manager_keystock 每天 4:00"})
class ScheduleSyncManagerKeyStock(BaseResource):
    """
      定时调度 sync_manager_keystock 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_keystock " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_keystock_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_keystock 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_keystock 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_bondtype', doc={"description": "定时调度 sync_manager_bondtype 每天 4:00"})
class ScheduleSyncManagerBondType(BaseResource):
    """
      定时调度 sync_manager_bondtype 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_bondtype " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_bondtype_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_bondtype 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_bondtype 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_bondrating', doc={"description": "定时调度 sync_manager_bondrating 每天 4:00"})
class ScheduleSyncManagerBondRating(BaseResource):
    """
      定时调度 sync_manager_bondrating 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_bondrating " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_bondrating_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_bondrating 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_bondrating 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_industryallocation', doc={"description": "定时调度 sync_manager_industryallocation 每天 4:00"})
class ScheduleSyncManagerIndustryAllocation(BaseResource):
    """
      定时调度 sync_manager_industryallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_industryallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_industryallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_industryallocation 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_industryallocation 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_sectorallocation', doc={"description": "定时调度 sync_manager_sectorallocation 每天 4:00"})
class ScheduleSyncManagerSectorAllocation(BaseResource):
    """
      定时调度 sync_manager_sectorallocation 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_sectorallocation " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_sectorallocation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_sectorallocation 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_sectorallocation 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_keybond', doc={"description": "定时调度 sync_manager_keybond 每天 4:00"})
class ScheduleSyncManagerKeybond(BaseResource):
    """
      定时调度 sync_manager_keybond 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_keybond " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_keybond_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_keybond 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_keybond 计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_stockdetail', doc={"description": "定时调度 sync_manager_stockdetail 每天 4:00"})
class ScheduleSyncManagerStockdetail(BaseResource):
    """
      定时调度 sync_manager_stockdetail 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_stockdetail " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_stockdetail_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_stockdetail 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_manager_stockdetail 计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_bondrating', doc={"description": "定时调度 sync_fund_bondrating 每天 2:00"})
class ScheduleSyncFundBondRating(BaseResource):
    """
      定时调度 sync_fund_bondrating 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_bondrating " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_bondrating_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_bondrating 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_fund_bondrating 计算出现错误')
        finally:
            pass


@ns.route('/sync_qdii_keybond', doc={"description": "定时调度 sync_qdii_keybond 每天 2:00"})
class ScheduleSyncQDIIKeyBond(BaseResource):
    """
      定时调度 sync_qdii_keybond 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_qdii_keybond " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_qdii_keybond_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_qdii_keybond 计算,error' % task_id)
            return ResultError(msg='定时调度 sync_qdii_keybond 计算出现错误')
        finally:
            pass


@ns.route('/update_abnormal_fund_returns', doc={"description": "定时调度 update_abnormal_fund_returns 每小时"})
class ScheduleUpdateAbnormalFundReturns(BaseResource):
    """
      定时调度 update_abnormal_fund_returns 计算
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
        logger.info("[taskId:%s]定时调度计算 update_abnormal_fund_returns " % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_abnormal_fund_returns_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 update_abnormal_fund_returns 计算, error' % task_id)
            return ResultError(msg='定时调度 update_abnormal_fund_returns 计算出现错误')
        finally:
            pass


@ns.route('/fund_scenario_stats', doc={"description": "每天1点"})
class ScheduleFundScenarioStatsTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_scenario_stats" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_scenario_stats_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_scenario_stats_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/update_all_clients_indicators', doc={"description": "每天2点10分"})
class ScheduleUpdateAllClientsIndicatorsTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 update_all_clients_indicators" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_all_clients_indicators_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 update_all_clients_indicators_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_awards', doc={"description": "每天2点"})
class ScheduleSyncFundAwardsTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_awards" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_awards_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_awards_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_awards', doc={"description": "每天0点"})
class ScheduleSyncManagerAwardsTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_awards" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_awards_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_awards_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_mf_mfweeklyyield_quick', doc={"description":
                                                   "定时调度 sync_mf_mfweeklyyield_quick 每10分钟一次"})
class ScheduleSyncMfMfWeeklyYieldQuick(BaseResource):
    """
      定时调度 sync_mf_mfweeklyyield_quick 计算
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
        logger.info("[taskId:%s]定时调度计算 sync_mf_mfweeklyyield_quick " % task_id)
        try:
            data = {"taskId": task_id}
            tSysTaskJsid = TSysTaskJsidResource().query_by_task_name('sync_mf_mfweeklyyield_quick')
            mfMFNetValue_df = MF_MFNetValue.get_data_by_jsid(tSysTaskJsid.jsid)
            if mfMFNetValue_df.empty:
                start_time = datetime.now()
                TSysExecTaskResource().update_by_task_id(task_id=task_id, start_time=start_time, end_time=start_time,
                                                         progress=1, status="2",
                                                         insert_rows=0)
                data['no_exec_task'] = True
            else:
                max_jsid = mfMFNetValue_df['jsid'].iloc[-1]
                innercodes = mfMFNetValue_df['innercode'].values.tolist()
                logger.info("sync_mf_mfweeklyyield_quick:" + task_id + " size:" + str(len(innercodes)))
                fund_information_df = fund_information.get_fund_secucodes(innercodes)
                secucodes = fund_information_df['SecuCode'].values.tolist()
                # secucodes = None
                celery_uuid = scheduled_tasks.sync_mf_mfweeklyyield_task.apply_async(
                    kwargs={'task_id': task_id, 'secucodes': secucodes})
                TSysTaskJsidResource().update_jsid_by_task_name('sync_mf_mfweeklyyield_quick', max_jsid)
                TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_mf_mfweeklyyield_quick 计算, error' % task_id)
            return ResultError(msg='定时调度 sync_mf_mfweeklyyield_quick 计算出现错误')
        finally:
            pass


@ns.route('/sync_mf_purchaseandredeem', doc={"description": "每天5点"})
class ScheduleSyncMFPurchaseAndRedeemTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_mf_purchaseandredeem" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_mf_purchaseandredeem_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_mf_purchaseandredeem_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_stock_industry', doc={"description": "每天1点"})
class ScheduleSyncStockIndustryTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_stock_industry" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_stock_industry_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_stock_industry_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass

@ns.route('/calculate_index_earning_probability_task', doc={"description": "每天3点"})
class ScheduleCalIndexEarningsProbTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_index_earning_probability_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_index_earning_probability_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_index_earning_probability_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass

@ns.route('/calculate_index_invest_cost_effect', doc={"description": "每天4点"})
class ScheduleCalIndexInvestCostEffectTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_index_invest_cost_effect" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_index_invest_cost_effect.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_index_invest_cost_effect,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass

@ns.route('/sync_index_industryallocation', doc={"description": "每天12点"})
class ScheduleSyncIndexIndustryAllocationTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_index_industryallocation" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_index_industryallocation.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_index_industryallocation,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass

@ns.route('/calculate_index_stock_style_by_date', doc={"description": "每天14点"})
class ScheduleCalIndexStockStyleTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_index_stock_style_by_date" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_index_stock_style_by_date.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_index_stock_style_by_date,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_size', doc={"description": "每天5点"})
class ScheduleSyncManagerSizeTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_size" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_size_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_size_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_termtime', doc={"description": "每天5点"})
class ScheduleSyncManagerTermtimeTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_termtime" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_termtime_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_termtime_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_mf_investindustry', doc={"description": "每天1点"})
class ScheduleSyncMFInvestindustryTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_mf_investindustry" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_mf_investindustry_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_mf_investindustry_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_keyfund', doc={"description": "每天1点"})
class ScheduleSyncFundKeyfundTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_keyfund" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_keyfund_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_keyfund_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_funddetail', doc={"description": "每天1点"})
class ScheduleSyncFundFunddetailTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_funddetail" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_funddetail_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_funddetail_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_stock_valuation', doc={"description": "每天1点"})
class ScheduleSyncStockValuationTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_stock_valuation" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_stock_valuation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_stock_valuation_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_index_valuation', doc={"description": "每天3点"})
class ScheduleSyncIndexValuationTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_index_valuation" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_index_valuation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_index_valuation_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_turnover', doc={"description": "每周日1点"})
class ScheduleFundTurnoverTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_turnover" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_turnover_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_turnover_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_stock_valuation', doc={"description": "每周日2点"})
class ScheduleFundStockValuationTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_stock_valuation" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_stock_valuation_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_stock_valuation_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_keystock_stats', doc={"description": "每周日3点"})
class ScheduleFundKeystockStatsTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_keystock_stats" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_keystock_stats_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_keystock_stats_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_mf_fundtradeinfo', doc={"description": "每天1点"})
class ScheduleSyncMFFundTradeInfoTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_mf_fundtradeinfo" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_mf_fundtradeinfo_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_mf_fundtradeinfo_task, error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_qdii_keyfund', doc={"description": "每天1点"})
class ScheduleSyncQDIIKeyfundTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_qdii_keyfund" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_qdii_keyfund_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_qdii_keyfund_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_company_information', doc={"description": "每天0点"})
class ScheduleSyncFundCompanyInformationTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_company_information" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_company_information_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_company_information_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_manager_experience', doc={"description": "每天0点"})
class ScheduleSyncManagerExperienceTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_experience" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_experience_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_experience_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_shzq_stock_factor_exposures', doc={"description": "每天0点"})
class ScheduleSyncSHZQStockFactorExposuresTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_shzq_stock_factor_exposures" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_shzq_stock_factor_exposures_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_shzq_stock_factor_exposures_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_shareschange', doc={"description": "每天0点"})
class ScheduleSyncFundSharesChangeTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_shareschange" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_shareschange_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_shareschange_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_style_square_lable', doc={"description": "每天0点"})
class ScheduSyncFundStyleSquareLableTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_style_square_lable" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_style_square_lable_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_style_square_lable_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_index_componentsweight', doc={"description": "每天0点"})
class ScheduSyncIndexComponentsWeightTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_index_componentsweight" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_index_componentsweight_task.apply_async(kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_index_componentsweight_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass

@ns.route('/sync_fund_scenarios_return', doc={"description": "每天2点"})
class ScheduSyncFundScenariosReturnTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_scenarios_return" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_scenarios_return_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_scenarios_return_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_earning_probability', doc={"description": "每天1点"})
class ScheduleCalFundEarningProbTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_earning_probability" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_earning_probability_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_earning_probability_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/calculate_fund_summarizes', doc={"description": "每天2点"})
class ScheduleFundSummarizeTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_summarizes" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_summarize_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_summarizes,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/calculate_manager_summarizes', doc={"description": "每天2点"})
class ScheduleManagerSummarizeTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_manager_summarizes" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.manager_summarize_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_manager_summarizes,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/shzq_index_calculator', doc={"description": "每天4点"})
class ScheduleSHZQIndexCalculatorTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 shzq_index_calculator" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.shzq_index_calculator_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 shzq_index_calculator,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/fund_five_star_index', doc={"description": "每天1点"})
class ScheduleFundFiveStarIndexTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 fund_five_star_index" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.fund_five_star_index_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 fund_five_star_index,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_five_star_year', doc={"description": "每天3点"})
class ScheduleSyncFundFiveStarYearTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_five_star_year" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_five_star_year_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_five_star_year,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass



@ns.route('/sync_manager_fund_max_rank', doc={"description": "每月第一天1点"})
class ScheduleSyncManagerFundMaxRankTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_manager_fund_max_rank" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_manager_fund_max_rank_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_manager_fund_max_rank,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/sync_fund_hist_ret_calculator', doc={"description": "每天1点"})
class SyncFundHistRetCalculatorTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 sync_fund_his_interval_return_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.sync_fund_hist_ret_calculator_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 sync_fund_his_interval_return_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass

@ns.route('/calculate_fund_brinson', doc={"description": "每天2点"})
class CalculateFundBrinsonTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 calculate_fund_brinson_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.calculate_fund_brinson_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 calculate_fund_brinson_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/update_specific_funds_return', doc={"description": "手动启动"})
class UpdateSpecificFundsReturnTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 update_specific_funds_return_task" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.update_specific_funds_return_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 update_specific_funds_return_task,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass


@ns.route('/funds_test', doc={"description": "手动启动"})
class FundsTestTask(BaseResource):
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
        logger.info("[taskId:%s]定时调度计算 funds_test" % task_id)
        try:
            data = {"taskId": task_id}
            celery_uuid = scheduled_tasks.funds_test_task.apply_async(
                kwargs={'task_id': task_id})
            TSysExecTaskResource().update_uuid_by_task_id(task_id=task_id, uuid=celery_uuid)
            return ResultSuccess(data=data)
        except Exception as e:
            logger.exception('[taskId:%s]定时调度 funds_test,error' % task_id)
            return ResultError(msg='定时调度计算出现错误')
        finally:
            pass