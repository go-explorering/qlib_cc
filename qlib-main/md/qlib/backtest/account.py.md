# qlib/backtest/account.py 代码解析笔记

## 文件定位

`qlib/backtest/account.py` 是回测系统里的**账户状态中心**。  
它负责维护资金与持仓、累计交易信息、组合指标、交易指标，并在每个交易步骤结束时统一更新。

你可以把它理解为：  
**“订单执行结果”与“报表指标计算”之间的桥梁层**。

---

## 核心类总览

本文件主要有两个类：

1. `AccumulatedInfo`：维护累计值（收益/成本/换手）
2. `Account`：维护账户状态与所有指标更新流程

---

## 1) `AccumulatedInfo`：累计量容器

### 职责

记录跨步骤累积的三类数据：

- `rtn`：累计收益（不含成本）
- `cost`：累计交易成本
- `to`：累计成交额（turnover）

### 关键点

- `reset()` 清零所有累计值
- `add_return_value / add_cost / add_turnover` 分别累加
- 通过属性 `get_return/get_cost/get_turnover` 提供只读访问

这个对象会被 `Account` 持有，并在多层执行场景下共享累计逻辑。

---

## 2) `Account`：账户与指标中枢

## 初始化与共享关系

### 构造参数（重点）

- `init_cash`：初始现金
- `position_dict`：初始持仓
- `freq`：账户更新频率
- `benchmark_config`：基准配置（报表用）
- `pos_type`：持仓类名（默认 `Position`）
- `port_metr_enabled`：是否启用组合层指标

### `init_vars(...)` 的结构设计

它把状态分成两类：

1. **多层共享状态**（嵌套执行会浅拷贝共享）
   - `init_cash`
   - `current_position`
   - `accum_info`
2. **每层独立状态**
   - `portfolio_metrics`
   - `hist_positions`

这和注释里提到的 NestedExecutor 设计一致：  
不同层 `Account` 实例可以不同，但底层持仓对象是共享的。

---

## 组合指标开关逻辑

### `is_port_metr_enabled()`

组合指标真正启用条件是：

- `_port_metr_enabled == True`
- 且 `current_position.skip_update() == False`

也就是说，即使你配置开启，若当前持仓类型声明“无需更新”，组合指标仍会被跳过。

---

## 订单执行时如何更新（`update_order`）

## 方法目标

在订单成交后更新：

- 持仓状态（现金、仓位、成本价等）
- 累计成交额/成本/收益（`accum_info`）

### 调用链

- `update_order(...)` -> `_update_state_from_order(...)`

### `_update_state_from_order(...)` 的计算逻辑

仅在组合指标启用时更新累计量：

1. `turnover += trade_val`
2. `cost += cost`
3. 计算不含成本的订单收益并累加到 `rtn`

收益定义：

- 卖出：`trade_val - old_price * trade_amount`
- 买入：`old_price * trade_amount - trade_val`

这里特意不扣成本，注释也明确说明：  
`rtn - cost = earning`（用于与账户价值口径对齐）。

### 买卖方向的更新顺序不同（关键）

- **SELL**：先更新账户累计，再更新持仓  
  （因为可能卖完后仓位被移除，需要先拿到旧价格）
- **BUY**：先更新持仓，再更新账户累计  
  （买入前可能无该股票记录）

这是一个容易忽略但非常重要的细节。

---

## 每个 Bar 结束时更新什么（`update_bar_end`）

`update_bar_end(...)` 是这个类的主流程入口，每个交易步结束都会走它。

顺序如下：

1. 参数合法性检查（`atomic` 模式需要不同输入）
2. `update_current_position(...)`
3. 若启用组合指标：
   - `update_portfolio_metrics(...)`
   - `update_hist_positions(...)`
4. `update_indicator(...)`

---

## 子流程细拆

### A. `update_current_position(...)`

作用：

- 用当前 bar 的收盘价刷新持仓股票价格
- 更新持有周期计数（`add_count_all`）

细节：

- 停牌股票会跳过价格更新
- 价格来自 `trade_exchange.get_close(...)`

这一步会影响后续策略判断（不只是报表）。

### B. `update_portfolio_metrics(...)`

作用：写入组合层指标记录。

关键步骤：

1. 取上次账户值/累计成本/累计换手（首日用初始值）
2. 计算当前账户值、股票市值、当期收益、当期成本、当期换手
3. 调 `portfolio_metrics.update_portfolio_metrics_record(...)` 入库

核心口径：

- `now_earning = now_account_value - last_account_value`
- `return_rate = (now_earning + now_cost) / last_account_value`

注释说明这是为了和旧评估口径保持一致。

### C. `update_hist_positions(...)`

作用：

- 给当前持仓打上 `now_account_value`
- 更新权重
- 深拷贝保存到 `hist_positions[trade_start_time]`

注意这里是 `deepcopy`，保证历史快照不会被后续修改污染。

### D. `update_indicator(...)`

作用：更新交易侧指标（如高频执行指标）。

两种模式：

- `atomic=True`：直接用当前层 `trade_info` 计算
- `atomic=False`：聚合内层执行器传上的 `inner_order_indicators`

最后统一：

1. `cal_trade_indicators(...)`
2. `record(trade_start_time)`

---

## 对外取数接口

- `get_portfolio_metrics()`：返回
  - 组合指标 DataFrame
  - 历史持仓快照字典
- `get_trade_indicator()`：返回 `Indicator` 实例（交易执行相关指标）

若组合指标未启用，`get_portfolio_metrics()` 会抛错。

---

## 你读这个文件时最该抓住的主线

按“时间维度”读最容易：

1. **初始化阶段**：`__init__ -> init_vars -> reset_report`
2. **成交时更新**：`update_order`
3. **Bar 结束更新**：`update_bar_end`
4. **结果查询**：`get_portfolio_metrics / get_trade_indicator`

一句话总结：

`Account` 不负责撮合下单本身，它负责把“成交结果”持续转成“可追踪的账户状态与指标数据”。
