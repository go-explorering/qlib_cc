# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.
"""
如何运行Qlib策略 - 运行指南

本文档说明了如何运行前面创建的简单策略

## 前提条件

1. 安装Qlib
   pip install pyqlib

2. 下载数据
   python -m qlib.cli.data qlib_data --target_dir ~/.qlib/qlib_data/cn_data --region cn

## 运行方式

### 方式1：运行简单策略（纯Python代码）

cd examples
python my_simple_strategy.py

这个脚本展示了：
- 如何使用内置的动量因子
- 如何配置TopkDropoutStrategy策略
- 如何运行回测
- 如何查看回测结果

### 方式2：运行完整策略（包含模型训练）

cd examples
python my_complete_strategy.py

这个脚本展示了：
- 如何配置LightGBM模型
- 如何配置Alpha158数据集
- 如何进行完整的训练-预测-回测流程
- 如何使用Qlib的实验管理功能

### 方式3：使用配置文件运行

Qlib支持通过YAML配置文件来定义和运行策略：

1. 创建配置文件（如my_strategy.yaml）
2. 运行命令：
   cd examples  # 避免与qlib目录冲突
   qrun my_strategy.yaml

## 策略结果解读

运行回测后，你会看到类似以下的输出：

                           risk
mean               0.000708
std                0.005626
annualized_return  0.178316
information_ratio  1.996555
max_drawdown      -0.081806

指标说明：
- mean: 日均超额收益
- std: 超额收益标准差
- annualized_return: 年化收益率
- information_ratio: 信息比率（衡量主动收益与跟踪误差的比值）
- max_drawdown: 最大回撤

## 常见问题

1. 数据找不到
   错误: FileNotFoundError
   解决: 运行数据下载命令

2. 内存不足
   解决: 减小股票池范围，或使用更小的数据集

3. 回测时间过长
   解决: 缩短回测时间范围
"""

import subprocess
import sys
import os

def run_simple_strategy():
    """运行简单策略"""
    print("\n" + "=" * 60)
    print("运行简单策略")
    print("=" * 60)

    script_path = os.path.join(os.path.dirname(__file__), "my_simple_strategy.py")

    try:
        subprocess.run([sys.executable, script_path], check=True)
    except subprocess.CalledProcessError as e:
        print(f"\n策略运行失败: {e}")
        return False
    return True

def run_complete_strategy():
    """运行完整策略"""
    print("\n" + "=" * 60)
    print("运行完整策略（包含模型训练）")
    print("=" * 60)

    script_path = os.path.join(os.path.dirname(__file__), "my_complete_strategy.py")

    try:
        subprocess.run([sys.executable, script_path], check=True)
    except subprocess.CalledProcessError as e:
        print(f"\n策略运行失败: {e}")
        return False
    return True

def check_data():
    """检查数据是否准备就绪"""
    print("\n" + "=" * 60)
    print("检查数据准备情况")
    print("=" * 60)

    import qlib
    from qlib.constant import REG_CN

    provider_uri = "~/.qlib/qlib_data/cn_data"

    try:
        qlib.init(provider_uri=provider_uri, region=REG_CN)
        print("✓ Qlib初始化成功")
        print(f"  数据路径: {provider_uri}")

        from qlib.data import D
        instruments = D.instruments(market="csi300")
        print("✓ 股票池加载成功")
        print(f"  市场: csi300")

        cal = D.calendar(start_time="2017-01-01", end_time="2017-01-10")
        print("✓ 交易日历加载成功")
        print(f"  测试日期: {cal[0]} 到 {cal[-1]}")

        return True
    except FileNotFoundError:
        print("✗ 数据文件未找到")
        print("\n请先下载数据:")
        print("  python -m qlib.cli.data qlib_data --target_dir ~/.qlib/qlib_data/cn_data --region cn")
        return False
    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        return False

def main():
    """主函数"""
    print("=" * 60)
    print("Qlib策略运行器")
    print("=" * 60)

    if not check_data():
        print("\n请先准备好数据后再运行策略")
        return

    print("\n请选择要运行的策略:")
    print("1. 简单动量策略（快速回测，使用预计算信号）")
    print("2. 完整策略（包含模型训练）")
    print("3. 退出")

    choice = input("\n请输入选项 (1/2/3): ").strip()

    if choice == "1":
        run_simple_strategy()
    elif choice == "2":
        run_complete_strategy()
    elif choice == "3":
        print("\n退出")
    else:
        print("\n无效选项")

if __name__ == "__main__":
    main()