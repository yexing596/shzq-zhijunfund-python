import sys
sys.path.append("/usr/orca/app")
from app.common.log import logger
from app.model import client_holding_analysis, fund_assetallocation_mean_history, fund_indicators_calculator
from app.model.fund_remark_3 import fund_remark_3_test





logger.info("========= start ==============")
logger.info("exec fund_remark_3_test start")
a = fund_remark_3_test('1', '1', 40384, '2024-08-06')
logger.info(a)
logger.info("exec fund_remark_3_test finish")

logger.info("========= end ==============")
