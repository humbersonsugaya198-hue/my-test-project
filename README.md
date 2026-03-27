# 量子狼资本（Quantum Wolf Capital）

一个可在 VS Code 直接运行的“虚拟投行”桌面程序（Tkinter）。

## 功能对应你的需求

- 四大部门并行独立线程运行：黄金、石油、股票（A股）、宏观。
- 每位员工独立职责，按分钟级周期执行任务并上报。
- 中央数据看板可实时看到“谁在做什么”。
- 所有报告强制带真实性标注：
  - `[真实API]`
  - `[基于真实数据推导]`
  - `[模拟交易]`
- 量子数据共享中心窗口支持“粘贴导入 -> 自动解析 -> 推送报告”。
- 投资风格滑条（0-100）+ CEO执行按钮。
- 总监决策复盘：记录并展示最近24小时统计。
- 数据落盘：
  - Windows 默认：`F:\量子共享数据中心`
  - 非 Windows 默认：`./F_drive_sim/量子共享数据中心`

## 目录说明

- `quantum_wolf_capital.py`：主程序
- `config.sample.json`：配置模板（复制为 `config.json`）
- `requirements.txt`：依赖

## 在 VS Code 里运行

1. 打开本项目目录。
2. 创建虚拟环境并安装依赖：

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

3. 配置（可选，但推荐）：

```bash
cp config.sample.json config.json
```

- `alpha_vantage_api_key`：用于 WTI 原油真实 API。
- `jd_gold_url`：用于黄金价格接口（如果你有可访问接口）。

4. 启动：

```bash
python quantum_wolf_capital.py
```

## 数据真实性说明（非常重要）

- 如果可用 API 配置成功：对应条目标注 `[真实API]`。
- 对真实数据做均线、风险、跨资产传导等计算：标注 `[基于真实数据推导]`。
- 无法访问稳定真实接口时使用回退模拟值：标注 `[模拟交易]`。

## 后续可扩展建议

- 增加券商/行情供应商 SDK（如 Wind/同花顺/聚宽）以增强 A 股真实数据覆盖。
- 接入消息队列（Redis/Kafka）替代本地 Queue。
- 增加回测引擎与真实模拟盘撮合模块。
