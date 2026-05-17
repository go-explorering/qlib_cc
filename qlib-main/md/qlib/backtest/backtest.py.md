# qlib/backtest/backtest.py 代码解析笔记

## 文件定位

`qlib/backtest/backtest.py` 是 Qlib 回测的**核心运行循环文件**。  
它负责两件事：

1. 驱动“策略 -> 执行器 -> 策略反馈”的循环
2. 在结束后汇总各层执行器的组合指标与交易指标

这个文件本身不定义策略逻辑，也不定义撮合规则，它是流程编排器。

---

## 核心类型别名

- `PORT_METRIC = Dict[str, Tuple[pd.DataFrame, dict]]`
- `INDICATOR_METRIC = Dict[str, Tuple[pd.DataFrame, Indicator]]`

含义：

- key 是频率标识（如 `"1day"`, `"30min"`）
- value 是该频率对应的指标结果

---

## 1) `backtest_loop(...)`：对外的回测主入口

## 职责

`backtest_loop` 本身非常薄，它主要是：

1. 构造一个 `return_value` 字典
2. 调用 `collect_data_loop(...)` 并跑完生成器
3. 从 `return_value` 里取回 `portfolio_dict` 和 `indicator_dict`
4. 返回二者给上层调用者

## 为什么这么设计

因为 `collect_data_loop` 既能用于“逐步产出决策数据”（生成器能力），也能在结束时回填回测结果。  
`backtest_loop` 只是把“跑完整个生成器并取最终结果”这件事封装好。

---

## 2) `collect_data_loop(...)`：真正的执行主循环

这是本文件最核心的函数，类型是生成器：

`Generator[BaseTradeDecision, Optional[BaseTradeDecision], None]`

它会逐步产出（yield）交易决策，并接收执行反馈推动下一步。

---

## 运行前初始化

在进入循环前做两件关键事：

1. `trade_executor.reset(start_time, end_time)`  
   初始化执行器时间范围与内部状态
2. `trade_strategy.reset(level_infra=trade_executor.get_level_infra())`  
   把执行层基础设施注入策略层

这一步保证策略和执行器在同一时间框架与基础设施下运行。

---

## 主循环机制（重点）

在 `while not trade_executor.finished()` 中重复：

1. 策略根据上一步执行结果生成决策  
   `generate_trade_decision(_execute_result)`
2. 把决策交给执行器执行并收集数据  
   `_execute_result = yield from trade_executor.collect_data(_trade_decision, level=0)`
3. 策略收到执行反馈后做一步后处理  
   `post_exe_step(_execute_result)`
4. 进度条 `bar.update(1)`

循环结束后还会调用一次：

- `trade_strategy.post_upper_level_exe_step()`

可理解为“最外层执行结束后的收尾钩子”。

---

## 生成器交互语义（你理解这段代码的关键）

`yield from trade_executor.collect_data(...)` 的意义是：

- 当前外层循环把“数据产出/反馈传递”委托给执行器内部生成器
- 执行器可能是嵌套结构（外层日频包内层分钟等），`yield from` 会把内层事件流透传出来
- 最终返回值再赋给 `_execute_result`，供策略下一步决策使用

一句话：  
这里实现的是**策略与多层执行器之间的协同事件流**。

---

## 回测结果汇总（`return_value` 部分）

当 `return_value is not None` 时，会把完整结果写回这个字典，供 `backtest_loop` 读取。

流程：

1. 获取所有执行器：`all_executors = trade_executor.get_all_executors()`
2. 遍历每个执行器，构造频率 key：
   - `key = "{}{}".format(*Freq.parse(executor.time_per_step))`
3. 汇总组合指标（若开启）：
   - `executor.trade_account.get_portfolio_metrics()`
4. 汇总交易指标：
   - `indicator_df = ...generate_trade_indicators_dataframe()`
   - `indicator_obj = ...get_trade_indicator()`
5. 写入：
   - `return_value["portfolio_dict"]`
   - `return_value["indicator_dict"]`

这样一来，回测结果会按不同频率层次分别保存。

---

## 你读这个文件时最该抓住的主线

按“控制流”读最简单：

1. `backtest_loop`：跑完整体并返回结果
2. `collect_data_loop`：真正的逐步执行循环
3. `yield from`：打通策略与嵌套执行器的数据流
4. 循环结束后按频率聚合指标并输出

---

## 一句话总结

`qlib/backtest/backtest.py` 的核心是：  
**用一个生成器主循环连接“策略决策”和“执行器执行”，并在结束时按执行层级汇总回测指标。**
