# qlib/backtest/__init__.py 代码解析笔记

## 文件定位

`qlib/backtest/__init__.py` 本质上是**回测入口封装层**。  
它主要负责“组装对象 + 调用回测循环”，而不是实现具体的交易算法。

---

## 这个文件在整体流程中的作用

可以把它理解为 5 个步骤：

1. 创建交易所环境：`get_exchange()`
2. 创建账户：`create_account_instance()`
3. 初始化策略和执行器并注入公共基础设施：`get_strategy_executor()`
4. 执行回测：`backtest()`
5. 采集决策数据（用于 RL 训练等）：`collect_data()`

---

## 逐个函数理解

### 1) `get_exchange(...)`

作用：统一返回 `Exchange` 对象。

- `exchange is None`：按参数新建 `Exchange`（频率、手续费、涨跌停阈值、成交价字段等）
- `exchange` 有值：走 `init_instance_by_config(...)`，支持配置字典/对象/路径等方式实例化
- `limit_threshold` 不传时使用全局配置 `C.limit_threshold`

一句话：**统一“交易所对象怎么构造”**。

---

### 2) `create_account_instance(...)`

作用：把输入参数转换为标准 `Account`。

支持两类输入：

- `int/float`：仅初始现金
- `dict`：可包含 `cash` 与初始持仓（股票数量、可选价格）

最后构造 `Account` 时会设置：

- `init_cash`
- `position_dict`
- `benchmark_config`（用于和基准对比报表）

注意：函数内部对 `dict` 使用了 `pop("cash")`，会修改传入字典本身。

---

### 3) `get_strategy_executor(...)`

作用：核心装配器，负责把回测需要的对象连起来。

主要流程：

1. 创建账户 `trade_account`
2. 处理 `exchange_kwargs`（自动补 `start_time/end_time`）
3. 创建交易所 `trade_exchange`
4. 构造 `CommonInfrastructure(trade_account, trade_exchange)`
5. 初始化 `strategy`
6. 初始化 `executor`
7. 分别调用 `reset_common_infra(...)` 注入同一套基础设施

返回：`(trade_strategy, trade_executor)`。

一句话：**让策略和执行器共享同一账户与交易所上下文**。

---

### 4) `backtest(...)`

作用：最常用回测入口。

执行逻辑：

- 先调用 `get_strategy_executor(...)` 完成对象初始化
- 再调用 `backtest_loop(...)` 真正开始回测

返回两个结果：

- `portfolio_dict`：组合层面的指标
- `indicator_dict`：执行/交易相关指标

---

### 5) `collect_data(...)`

作用：用于采集决策过程数据（生成器形式）。

- 内部同样先初始化策略和执行器
- 然后 `yield from collect_data_loop(...)`

适合用于：

- 强化学习训练数据采集
- 决策链路调试
- 行为分析

---

### 6) `format_decisions(...)`

作用：把 `collect_data` 得到的决策列表整理成树形结构。

背景：Qlib 支持嵌套执行（例如日频外层 + 分钟内层）。  
该函数会按 `trade_calendar.get_freq()` 递归分组，形成“当前频率 -> 当前决策 -> 子频率决策”的结构，便于阅读与分析。

---

## 阅读这个文件时的核心抓手

- 它是“入口与组装层”，不是策略逻辑实现层。
- 真正回测执行在：`qlib/backtest/backtest.py` 中的 `backtest_loop` / `collect_data_loop`。
- 策略“决定买什么”在 `strategy`。
- 执行器“决定如何执行订单”在 `executor`。
- 这个文件最大价值：**统一初始化流程，降低外部调用复杂度**。

---

## 一句话总览

`qlib/backtest/__init__.py` 的核心使命是：  
**把账户、交易所、策略、执行器装配好，然后把控制权交给回测主循环。**
