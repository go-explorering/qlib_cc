# qlib/backtest/exchange.py 代码解析笔记

## 文件定位

`qlib/backtest/exchange.py` 是回测中的**交易执行环境与成交规则中心**。  
它负责：

- 从 Qlib 拉行情并构建报价缓存
- 判断股票是否可交易（停牌/涨跌停/容量限制）
- 根据订单计算实际成交量、成交额、成本
- 把目标仓位转换成订单

一句话：这是“订单能不能成交、能成交多少、成交代价是多少”的统一裁判层。

---

## 核心职责总览

`Exchange` 的功能可以分成 5 块：

1. **行情准备**：加载 `quote_df` 并构造 `quote` 访问器
2. **可交易性判断**：停牌 + 涨跌停 + 方向限制
3. **成交计算**：价格、量、成本、滑点、交易单位裁剪
4. **目标仓位工具**：权重仓位/股数仓位转订单
5. **数据查询接口**：`get_close/get_volume/get_deal_price/get_factor`

---

## 1) 初始化流程（`__init__`）

### 关键入参

- 时间与频率：`freq/start_time/end_time`
- 股票池：`codes`
- 成交价规则：`deal_price`（可买卖分开）
- 限制规则：
  - `limit_threshold`（涨跌停限制）
  - `volume_threshold`（成交量容量限制）
- 成本模型：
  - `open_cost/close_cost`
  - `min_cost`
  - `impact_cost`（市场冲击）
- 可选扩展行情：`extra_quote`
- 交易单位：`trade_unit`（从 `kwargs` 读取，默认 `C.trade_unit`）

### 初始化关键步骤

1. 解析 `limit_threshold` 类型（`tuple/float/None`）
2. 解析 `deal_price` 为 `buy_price/sell_price`
3. 解析 `volume_threshold` 为买卖限制列表
4. 组装 `all_fields`（必要字段 + 限制字段 + 订阅字段）
5. `get_quote_from_qlib()` 拉取并处理行情
6. 用 `quote_cls`（默认 `NumpyQuote`）构造高性能查询对象 `self.quote`

---

## 2) 行情与限制字段处理（`get_quote_from_qlib`）

### 拉取数据

- 调 `D.features(...)` 拉多字段行情，索引通常是 `(instrument, datetime)`
- 关键字段包括 `$close/$change/$factor/$volume` 与买卖成交价字段

### 异常与兼容处理

- 若买卖价字段有 NaN，打 warning
- 若 `$factor` 缺失但 `$close` 存在：
  - 进入 `trade_w_adj_price=True`（按复权价模式）
  - 提示 `trade_unit` 在该模式下不支持

### 涨跌停字段生成

调用 `_update_limit(...)` 生成两列：

- `limit_buy`
- `limit_sell`

### 合并 `extra_quote`

对外部附加行情做完整性兜底：

- 必须有 `$close`
- 缺买卖价则回退 `$close`
- 缺 `$factor` 则填 1.0
- 缺 limit 列则默认 `False`
- 最后拼接到主 `quote_df`

---

## 3) 涨跌停限制模型（`_get_limit_type` / `_update_limit`）

支持三种类型：

- `LT_NONE`：不设涨跌停限制（仅停牌禁交易）
- `LT_FLT`：用 `$change` 与阈值比较
  - 买限制：`$change >= threshold`
  - 卖限制：`$change <= -threshold`
- `LT_TP_EXP`：传入两个表达式字段（买限制表达式、卖限制表达式）

共同规则：若 `$close` 缺失（停牌），买卖都限制为 `True`。

---

## 4) 成交量容量限制（`_get_vol_limit` / `_clip_amount_by_volume`）

`volume_threshold` 支持：

- 单个 tuple：`("cum"|"current", expr)`，默认作用于买卖两侧
- dict：可分别配置 `all/buy/sell`

执行时：

- `current`：直接取当前区间容量值
- `cum`：取累计值减去已成交量（`dealt_order_amount`）

最终对 `order.deal_amount` 做裁剪：

- `order.deal_amount = max(min(vol_limit_min, original), 0)`

这一步是成交量约束最先发生的裁剪。

---

## 5) 可交易性判断链路

### `check_stock_suspended(...)`

判定是否停牌：

- 股票不在行情池 -> 视为停牌
- `$close` 不存在/全 NaN -> 视为停牌

### `check_stock_limit(...)`

判定是否触发方向限制：

- `direction=None`：买或卖任一限制即不可交易
- `direction=BUY/SELL`：按方向检查对应限制

### `is_stock_tradable(...)`

统一逻辑：

`not(停牌 or 受限)`

### `check_order(...)`

基于订单字段调用 `is_stock_tradable`。

---

## 6) 订单成交主流程（`deal_order`）

这是交易执行入口，返回：

- `trade_val`
- `trade_cost`
- `trade_price`

流程：

1. 先 `check_order`，不通过直接成交 0
2. 计算成交信息：`_calc_trade_info_by_order(...)`
3. 若 `trade_val > 1e-5` 才真正更新账户或仓位
   - 有 `trade_account`：调用 `trade_account.update_order(...)`
   - 有 `position`：调用 `position.update_order(...)`

注意：`trade_account` 和 `position` 不能同时传。

---

## 7) 成交细节计算（`_calc_trade_info_by_order`，重点）

### Step 1：先拿市场信息

- `trade_price`：按买卖方向取 `buy_price/sell_price`
- `total_trade_val`：区间成交量 * 价格
- `order.factor`：复权因子
- 初始 `order.deal_amount = order.amount`

### Step 2：先做容量裁剪

调用 `_clip_amount_by_volume`，模拟“因容量不足被部分拒单”。

### Step 3：冲击成本

- `adj_cost_ratio = impact_cost * (trade_val / total_trade_val)^2`
- 再叠加开平仓成本：
  - 卖：`close_cost + adj_cost_ratio`
  - 买：`open_cost + adj_cost_ratio`

### Step 4：按方向进一步裁剪

- **卖单**：
  - 不可卖超持仓
  - 非清仓场景按交易单位取整
  - 防止现金覆盖不了交易成本
- **买单**：
  - 先判断现金能否覆盖最小费用
  - 不够则 0 成交
  - 现金不足以全买则用 `_get_buy_amount_by_cash_limit` 算最大可买量
  - 再按交易单位取整

### Step 5：算最终金额

- `trade_val = deal_amount * trade_price`
- `trade_cost = max(trade_val * cost_ratio, min_cost)`
- 若 `trade_val` 极小（未成交）则 `trade_cost = 0`

---

## 8) 交易单位与复权因子

### `get_amount_of_trade_unit(...)`

在“非复权成交模式 + 设置了 trade_unit”时：

- 交易单位（股数）= `trade_unit / factor`

否则返回 `None`（表示不按交易单位约束）。

### `round_amount_by_trade_unit(...)`

把 `deal_amount` 向下取整到可交易单位（含精度修正 `+0.1`）。

---

## 9) 目标仓位相关工具

### `generate_amount_position_from_weight_position(...)`

把权重仓位 + 现金转换为股数仓位：

- 只在可交易标的上分配资金
- 权重会先按“可交易权重和”重新归一
- 股数用价格除后向下取整

### `generate_order_for_target_amount_position(...)`

把“目标股数仓位”与“当前股数仓位”差分成订单列表：

- 对每只股票算真实应成交量（含交易单位处理）
- 正差生成买单，负差生成卖单
- 最终返回 `sell_order_list + buy_order_list`

它还做了固定随机种子洗牌（`seed=0`）以降低集合遍历顺序引入的不确定性。

---

## 10) 常用查询接口

- `get_quote_info(...)`：通用字段查询
- `get_close(...)`：收盘价
- `get_volume(...)`：成交量
- `get_deal_price(...)`：按方向取成交价，异常时回退到 close
- `get_factor(...)`：复权因子
- `get_order_helper(...)`：获取缓存的 `OrderHelper`

---

## 你读这个文件时最该抓住的主线

按“订单从输入到落地”读最清楚：

1. 能不能交易：停牌/涨跌停检查
2. 能成交多少：容量限制 + 交易单位 + 现金限制 + 持仓限制
3. 成交要花多少：开平仓费 + 最小费用 + 冲击成本
4. 如何批量生成订单：目标仓位工具函数

---

## 一句话总结

`qlib/backtest/exchange.py` 的核心使命是：  
**把行情、交易规则、成本模型、容量约束统一到一个成交引擎里，确保回测订单按真实可执行条件被裁剪和结算。**
