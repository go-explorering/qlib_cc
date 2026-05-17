# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.
"""
Simple Momentum Strategy - 简单动量策略示例

这个策略的核心思想是：
- 每天计算股票在过去N天的收益率
- 选择收益率最高的前topk只股票持有
- 每月调仓一次

这个策略展示了如何在Qlib中：
1. 定义和使用自己的交易信号
2. 创建简单的策略
3. 运行回测
"""

import qlib
from qlib.constant import REG_CN
from qlib.utils import init_instance_by_config
from qlib.data import D
from qlib.workflow import R
from qlib.contrib.strategy import TopkDropoutStrategy
from qlib.backtest import backtest_daily
import pandas as pd
import numpy as np

def init_qlib(provider_uri="~/.qlib/qlib_data/cn_data"):
    """初始化Qlib"""
    qlib.init(provider_uri=provider_uri, region=REG_CN)
    print(f"Qlib initialized with data from: {provider_uri}")

def get_momentum_signal(instruments, start_time, end_time, N=5):
    """
    计算动量信号

    参数:
        instruments: 股票池
        start_time: 开始时间
        end_time: 结束时间
        N: 计算N天收益率

    返回:
        pd.Series: 动量信号值（收益率）
    """
    fields = [f"Ref($close, {N})/$close - 1"]
    df = D.features(
        instruments=instruments,
        fields=fields,
        start_time=start_time,
        end_time=end_time,
        freq="day"
    )
    df.columns = ["momentum"]
    return df["momentum"]

def simple_momentum_strategy():
    """
    简单动量策略示例

    策略逻辑：
    1. 每次持有50只股票
    2. 每周调仓一次
    3. 卖出跌出前50的股票，买入新进入前50的股票
    """
    # 策略参数
    start_time = "2017-01-01"
    end_time = "2020-08-01"
    benchmark = "SH000300"
    topk = 50
    n_drop = 10

    print(f"策略参数:")
    print(f"  - 回测期间: {start_time} 到 {end_time}")
    print(f"  - 基准: {benchmark}")
    print(f"  - 持有股票数: {topk}")
    print(f"  - 每次调仓数量: {n_drop}")

    instruments = D.instruments(market="csi300")
    print(f"  - 股票池: csi300 (沪深300)")

    signal = get_momentum_signal(
        instruments=instruments,
        start_time=start_time,
        end_time=end_time,
        N=5
    )

    strategy_config = {
        "topk": topk,
        "n_drop": n_drop,
        "signal": signal,
        "risk_degree": 0.95,
    }

    report, positions = backtest_daily(
        start_time=start_time,
        end_time=end_time,
        strategy=strategy_config,
        benchmark=benchmark,
        exchange_kwargs={
            "freq": "day",
            "limit_threshold": 0.095,
            "deal_price": "close",
            "open_cost": 0.0005,
            "close_cost": 0.0015,
            "min_cost": 5,
        }
    )

    print("\n回测结果:")
    print(report.head(10))
    print("\n策略统计指标:")
    print(report.tail(1))

    return report, positions

def main():
    """主函数"""
    print("=" * 60)
    print("Qlib 简单动量策略示例")
    print("=" * 60)

    try:
        init_qlib()
        report, positions = simple_momentum_strategy()

        print("\n" + "=" * 60)
        print("回测完成！")
        print("=" * 60)

    except FileNotFoundError:
        print("\n错误: 找不到数据文件！")
        print("请先下载Qlib数据:")
        print("  python -m qlib.cli.data qlib_data --target_dir ~/.qlib/qlib_data/cn_data --region cn")
    except Exception as e:
        print(f"\n发生错误: {e}")
        raise

if __name__ == "__main__":
    main()