# qlib/backtest/decision.py 代码解析笔记

## 文件定位

`qlib/backtest/decision.py` 定义了回测里的**决策数据模型**：  
策略产出什么、执行器如何读取、时间范围怎么限制、外层如何影响内层决策，基本都在这里约定。

一句话：这是“策略意图 -> 可执行订单”之间的协议层。

---

## 这个文件的核心构成

按职责可分成 4 组：

1. 订单表示：`OrderDir`、`Order`、`OrderHelper`
2. 交易时间范围：`TradeRange`、`IdxTradeRange`、`TradeRangeByTime`
3. 通用决策基类：`BaseTradeDecision`
4. 具体决策实现：`EmptyTradeDecision`、`TradeDecisionWO`、`TradeDecisionWithDetails`

---

## 1) 订单模型：`Order`

`Order` 是 dataclass，字段分三类：

- **用户给定（相对稳定）**
  - `stock_id`
  - `amount`（非负，且是调整后的 amount）
  - `direction`（`SELL=0` / `BUY=1`）
- **区间信息（可由系统补齐）**
  - `start_time`
  - `end_time`
- **执行结果（系统回填）**
  - `deal_amount`（成交量）
  - `factor`（复权因子等）

### 关键属性

- `sign`：买是 `+1`，卖是 `-1`
- `amount_delta`：`amount * sign`
- `deal_amount_delta`：`deal_amount * sign`
- `key`：按完整时间区间唯一标识订单
- `key_by_day`：按天粒度唯一标识
- `date`：订单日期（时分秒清零）

### `parse_dir(...)`

支持多种输入方向并统一转换：

- `OrderDir`
- 数值（`>0` 视为买，否则卖）
- 字符串 `"buy"/"sell"`
- `np.ndarray`（向量化转换）

---

## 2) 订单辅助：`OrderHelper`

`OrderHelper.create(...)` 是简化构造器：

- 用最少参数创建 `Order`
- 自动把字符串时间转 `pd.Timestamp`
- 不要求用户关心结果字段（`factor`、`deal_amount`）

主要作用是降低策略生成订单时的样板代码。

---

## 3) 交易范围抽象：`TradeRange`

`TradeRange` 是抽象接口，定义两件事：

1. `__call__(trade_calendar) -> (start_idx, end_idx)`  
   给出可交易的步索引范围
2. `clip_time_range(start_time, end_time)`  
   给定时间区间后，返回与自身规则的交集

### 实现 1：`IdxTradeRange`

- 直接保存索引区间
- `__call__` 直接返回
- `clip_time_range` 未实现（抛错）

### 实现 2：`TradeRangeByTime`

按日内时刻定义范围（如 09:30~14:30），典型用于分钟级日内交易。

关键点：

- 构造时把字符串转 `time`
- `__call__` 使用 inner calendar 将时刻映射为索引
- `clip_time_range` 求交集时只基于 `start_date`（注释已说明假设是日内场景）

---

## 4) 决策基类：`BaseTradeDecision`

这是最重要的协议类，持有：

- `strategy`（谁做出的决策）
- 当前 step 的 `start_time/end_time`
- 可选 `trade_range`
- `total_step`（在 `update` 时由 inner calendar 提供）

---

## `BaseTradeDecision` 的关键方法

### `get_decision()`

返回“具体决策对象列表”（常见是订单列表），子类实现。

### `update(trade_calendar)`

在每个 step 开始时被调用，做两件事：

1. 记录 inner 执行层总步数 `total_step`
2. 把更新机会交给策略：`strategy.update_trade_decision(...)`

### `get_range_limit(...)`

获取执行区间限制（闭区间），用于 `NestedExecutor`。

逻辑：

1. 从 `trade_range` 取范围（可能抛 `NotImplementedError`）
2. 没有范围时，若给了 `default_value` 则返回默认值
3. 若 `total_step` 已知，则自动裁剪越界范围并打 warning

这保证了外层决策给的范围不会越界破坏执行流程。

### `get_data_cal_range_limit(rtype, raise_error)`

把范围映射到“数据日历索引”下（常用于日内切片）。

- `rtype="full"`：决策在整天的限制
- `rtype="step"`：仅当前 step 的限制

若无 `trade_range`：

- `raise_error=True`：抛错
- 否则返回全日范围

### `empty()`

判定决策是否为空。对 `Order` 类型按 `amount > 1e-6` 判断是否有有效订单。

### `mod_inner_decision(inner_trade_decision)`

外层影响内层的默认钩子：

- 若内层 `trade_range` 为空，就把外层范围透传给内层

这是“跨层传递交易窗口约束”的关键设计。

---

## 5) 具体决策实现

### `EmptyTradeDecision`

- `get_decision()` 返回空列表
- `empty()` 恒为 `True`

用于明确表达“本步无交易决策”。

### `TradeDecisionWO`（With Order）

最常用实现，包含订单列表。

构造时会自动补全订单时间：

- 订单没填 `start_time/end_time`，则使用当前 step 时间

因此策略层可以只关心“买卖什么、买卖多少”，时间可让框架补齐。

### `TradeDecisionWithDetails`

在 `TradeDecisionWO` 基础上增加 `details` 字段，主要用于生成更丰富执行报告。

---

## 你读这个文件时最该抓住的主线

按“协议链路”理解最稳：

1. 策略产出 `BaseTradeDecision` 子类（通常 `TradeDecisionWO`）
2. 决策里携带 `Order` 列表与可选 `trade_range`
3. 执行前 `update()` 可动态修正决策
4. `NestedExecutor` 通过 `get_range_limit()` 控制内层可执行窗口
5. 外层可通过 `mod_inner_decision()` 影响内层限制

---

## 一句话总结

`qlib/backtest/decision.py` 的核心使命是：  
**用统一的“决策对象协议”连接多层策略与执行器，并提供可传播、可裁剪的交易时间范围控制能力。**
