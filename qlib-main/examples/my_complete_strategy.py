# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.
"""
Simple Strategy Tutorial - 简单策略教程

本文档详细解释了如何创建和运行一个简单的Qlib量化策略

## 策略概述

我们将创建一个简单的基于动量因子的选股策略：
- 动量因子：过去5天的收益率
- 选股数量：持有收益率最高的前50只股票
- 调仓频率：每天检查，每周调仓

## 文件说明

my_simple_strategy.py - 纯代码方式实现策略（适合学习和调试）
my_strategy_config.yaml - 配置方式实现策略（适合生产环境）
run_strategy.py - 运行策略的入口脚本

## 运行方式

1. 确保已下载Qlib数据:
   python -m qlib.cli.data qlib_data --target_dir ~/.qlib/qlib_data/cn_data --region cn

2. 运行策略:
   cd examples
   python my_simple_strategy.py
"""

import qlib
from qlib.constant import REG_CN
from qlib.utils import init_instance_by_config, flatten_dict
from qlib.workflow import R
from qlib.workflow.record_temp import SignalRecord, PortAnaRecord, SigAnaRecord
from qlib.data import D
from qlib.model import LGBModel
from qlib.data.dataset import DatasetH
from qlib.data.dataset.handler import Alpha158
import pandas as pd
from datetime import datetime

def get_model_config():
    """
    获取模型配置

    这里使用LightGBM作为预测模型
    LightGBM是一种高效的梯度提升框架，适合量化因子挖掘
    """
    model_config = {
        "class": "LGBModel",
        "module_path": "qlib.contrib.model.gbdt",
        "kwargs": {
            "loss": "mse",  # 均方误差损失
            "learning_rate": 0.05,  # 学习率
            "num_leaves": 64,  # 叶子节点数
            "max_depth": 8,  # 树深度
            "n_estimators": 100,  # 树数量
            "min_child_samples": 20,  # 最小样本数
            "subsample": 0.8,  # 行采样比例
            "colsample_bytree": 0.8,  # 列采样比例
            "reg_alpha": 0.1,  # L1正则化
            "reg_lambda": 0.1,  # L2正则化
        }
    }
    return model_config

def get_dataset_config():
    """
    获取数据集配置

    Alpha158是Qlib提供的预定义数据集，包含158个因子
    数据集划分：训练集、验证集、测试集
    """
    dataset_config = {
        "class": "DatasetH",
        "module_path": "qlib.data.dataset",
        "kwargs": {
            "handler": {
                "class": "Alpha158",
                "module_path": "qlib.contrib.data.handler",
                "kwargs": {
                    "start_time": "2008-01-01",
                    "end_time": "2020-08-01",
                    "fit_start_time": "2008-01-01",
                    "fit_end_time": "2014-12-31",
                    "instruments": "csi300",  # 沪深300成分股
                }
            },
            "segments": {
                "train": ("2008-01-01", "2014-12-31"),
                "valid": ("2015-01-01", "2016-12-31"),
                "test": ("2017-01-01", "2020-08-01"),
            }
        }
    }
    return dataset_config

def get_strategy_config(model, dataset):
    """
    获取策略配置

    TopkDropoutStrategy是Qlib提供的经典策略之一
    核心思想：持有topk只股票，每天最多替换n_drop只
    """
    strategy_config = {
        "class": "TopkDropoutStrategy",
        "module_path": "qlib.contrib.strategy.signal_strategy",
        "kwargs": {
            "signal": (model, dataset),  # 使用模型预测作为信号
            "topk": 50,  # 持有50只股票
            "n_drop": 10,  # 每次最多替换10只
            "risk_degree": 0.95,  # 使用95%的资金
        }
    }
    return strategy_config

def get_backtest_config():
    """
    获取回测配置

    定义回测的时间范围、初始资金、交易成本等参数
    """
    backtest_config = {
        "start_time": "2017-01-01",
        "end_time": "2020-08-01",
        "account": 100000000,  # 初始资金1亿
        "benchmark": "SH000300",  # 沪深300作为基准
        "exchange_kwargs": {
            "freq": "day",
            "limit_threshold": 0.095,  # 涨跌停阈值9.5%
            "deal_price": "close",  # 以收盘价成交
            "open_cost": 0.0005,  # 买入佣金0.05%
            "close_cost": 0.0015,  # 卖出佣金0.15%
            "min_cost": 5,  # 最低佣金5元
        }
    }
    return backtest_config

def train_and_backtest():
    """
    完整的训练和回测流程

    流程说明：
    1. 初始化Qlib
    2. 创建数据集（加载数据）
    3. 训练模型
    4. 保存模型预测结果
    5. 运行回测
    6. 分析结果
    """
    print("=" * 60)
    print("Qlib 完整策略流程")
    print("=" * 60)

    provider_uri = "~/.qlib/qlib_data/cn_data"

    print("\n[1] 初始化Qlib...")
    qlib.init(provider_uri=provider_uri, region=REG_CN)
    print(f"    数据路径: {provider_uri}")

    print("\n[2] 创建数据集...")
    dataset_config = get_dataset_config()
    dataset = init_instance_by_config(dataset_config)
    print(f"    数据集类型: {dataset_config['kwargs']['handler']['class']}")

    print("\n[3] 训练模型...")
    model_config = get_model_config()
    model = init_instance_by_config(model_config)

    print("\n    开始训练...")
    model.fit(dataset)
    print("    训练完成!")

    print("\n[4] 保存预测结果...")
    with R.start(experiment_name="simple_strategy"):
        R.log_params(**flatten_dict(model_config))

        recorder = R.get_recorder()
        sr = SignalRecord(model, dataset, recorder)
        sr.generate()

        print("\n[5] 运行回测...")
        strategy_config = get_strategy_config(model, dataset)
        backtest_config = get_backtest_config()

        port_analysis_config = {
            "executor": {
                "class": "SimulatorExecutor",
                "module_path": "qlib.backtest.executor",
                "kwargs": {
                    "time_per_step": "day",
                    "generate_portfolio_metrics": True,
                },
            },
            "strategy": strategy_config,
            "backtest": backtest_config,
        }

        par = PortAnaRecord(recorder, port_analysis_config, "day")
        par.generate()

        print("\n[6] 回测完成!")
        print(f"    实验记录已保存到: {recorder.path}")

def quick_backtest_with_signal():
    """
    快速回测：使用预计算信号

    如果已经有模型预测结果，可以直接进行回测
    """
    print("\n" + "=" * 60)
    print("快速回测模式")
    print("=" * 60)

    provider_uri = "~/.qlib/qlib_data/cn_data"
    qlib.init(provider_uri=provider_uri, region=REG_CN)

    print("\n[1] 加载预计算信号...")

    instruments = D.instruments(market="csi300")
    fields = ["Ref($close, 5)/$close - 1"]
    signal = D.features(
        instruments=instruments,
        fields=fields,
        start_time="2017-01-01",
        end_time="2020-08-01",
        freq="day"
    )
    signal.columns = ["momentum_5d"]

    print(f"    信号数据形状: {signal.shape}")

    print("\n[2] 配置策略...")
    strategy_config = {
        "class": "TopkDropoutStrategy",
        "module_path": "qlib.contrib.strategy.signal_strategy",
        "kwargs": {
            "signal": signal["momentum_5d"],
            "topk": 50,
            "n_drop": 10,
            "risk_degree": 0.95,
        }
    }

    print("\n[3] 运行回测...")
    from qlib.contrib.evaluate import backtest_daily

    report, positions = backtest_daily(
        start_time="2017-01-01",
        end_time="2020-08-01",
        strategy=strategy_config,
        benchmark="SH000300",
        exchange_kwargs={
            "freq": "day",
            "limit_threshold": 0.095,
            "deal_price": "close",
            "open_cost": 0.0005,
            "close_cost": 0.0015,
            "min_cost": 5,
        }
    )

    print("\n[4] 回测结果:")
    print(report.tail(1))

def main():
    """主函数"""
    try:
        train_and_backtest()
    except FileNotFoundError as e:
        print(f"\n错误: 找不到数据文件 - {e}")
        print("\n请先下载Qlib数据:")
        print("  python -m qlib.cli.data qlib_data --target_dir ~/.qlib/qlib_data/cn_data --region cn")
    except Exception as e:
        print(f"\n发生错误: {e}")
        raise

if __name__ == "__main__":
    main()