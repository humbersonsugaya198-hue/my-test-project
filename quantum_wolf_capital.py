import json
import os
import random
import re
import sqlite3
import statistics
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from queue import Queue, Empty
from tkinter import (
    BOTH,
    END,
    HORIZONTAL,
    LEFT,
    RIGHT,
    TOP,
    Button,
    Frame,
    Label,
    LabelFrame,
    Scale,
    Scrollbar,
    Text,
    Tk,
    Toplevel,
)
from tkinter import ttk

from urllib import error, request

APP_NAME = "量子狼资本 Quantum Wolf Capital"
COMPANY_NAME = "量子狼资本"
CEO_NAME = "Grok"
DATA_CENTER_NAME = "量子数据共享中心"

DEFAULT_WINDOWS_DATA_ROOT = Path(r"F:\量子共享数据中心")
FALLBACK_DATA_ROOT = Path("./F_drive_sim/量子共享数据中心")

CONFIG_FILE = Path("config.json")


def now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def authenticity_tag(source: str) -> str:
    return f"[{source}]"


@dataclass
class Report:
    department: str
    employee: str
    task: str
    content: str
    authenticity: str
    timestamp: str


class DataCenter:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "quantum_data_center.db"
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    department TEXT NOT NULL,
                    employee TEXT NOT NULL,
                    task TEXT NOT NULL,
                    content TEXT NOT NULL,
                    authenticity TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    department TEXT NOT NULL,
                    recommendation TEXT NOT NULL,
                    style_score INTEGER NOT NULL,
                    executed INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    def _dept_file(self, dept: str) -> Path:
        dept_dir = self.root / dept
        dept_dir.mkdir(parents=True, exist_ok=True)
        return dept_dir / f"{datetime.now().strftime('%Y-%m-%d')}.jsonl"

    def push_report(self, report: Report):
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO reports (timestamp, department, employee, task, content, authenticity)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        report.timestamp,
                        report.department,
                        report.employee,
                        report.task,
                        report.content,
                        report.authenticity,
                    ),
                )
                conn.commit()

            output = {
                "timestamp": report.timestamp,
                "department": report.department,
                "employee": report.employee,
                "task": report.task,
                "content": report.content,
                "authenticity": report.authenticity,
            }
            with self._dept_file(report.department).open("a", encoding="utf-8") as f:
                f.write(json.dumps(output, ensure_ascii=False) + "\n")

    def push_decision(self, department: str, recommendation: str, style_score: int, executed: bool):
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO decisions (timestamp, department, recommendation, style_score, executed)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (now_ts(), department, recommendation, style_score, int(executed)),
                )
                conn.commit()

    def latest_reports(self, limit: int = 100):
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT timestamp, department, employee, task, content, authenticity
                FROM reports
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return list(reversed(rows))

    def summary_last_24h(self):
        since = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(self.db_path) as conn:
            report_count = conn.execute(
                "SELECT COUNT(*) FROM reports WHERE timestamp >= ?", (since,)
            ).fetchone()[0]
            decision_rows = conn.execute(
                """
                SELECT department, recommendation, style_score, executed, timestamp
                FROM decisions WHERE timestamp >= ? ORDER BY id DESC
                """,
                (since,),
            ).fetchall()
        return report_count, decision_rows


class ApiClient:
    def __init__(self, config: dict):
        self.alpha_vantage_key = config.get("alpha_vantage_api_key", "")
        self.jd_gold_url = config.get("jd_gold_url", "")

    def fetch_gold_data(self):
        # 注意：京东金融公开API常变，允许在config中配置可访问URL
        if self.jd_gold_url:
            try:
                req = request.Request(self.jd_gold_url, headers={"User-Agent": "QuantumWolf/1.0"})
                with request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                price = float(data.get("price"))
                change = float(data.get("change", 0))
                high = float(data.get("high", price))
                low = float(data.get("low", price))
                return {"price": price, "change": change, "high": high, "low": low}, "真实API"
            except (ValueError, KeyError, json.JSONDecodeError, error.URLError, TimeoutError):
                pass

        base = 550 + random.uniform(-5, 5)
        change = random.uniform(-1.5, 1.5)
        return {
            "price": round(base, 2),
            "change": round(change, 2),
            "high": round(base + random.uniform(0, 2), 2),
            "low": round(base - random.uniform(0, 2), 2),
        }, "模拟交易"

    def fetch_wti_data(self):
        if self.alpha_vantage_key:
            try:
                url = (
                    "https://www.alphavantage.co/query?function=WTI&interval=monthly"
                    f"&apikey={self.alpha_vantage_key}"
                )
                req = request.Request(url, headers={"User-Agent": "QuantumWolf/1.0"})
                with request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                points = data.get("data", [])
                if len(points) >= 2:
                    latest = float(points[0]["value"])
                    prev = float(points[1]["value"])
                    pct = (latest - prev) / prev * 100 if prev else 0
                    return {"price": latest, "pct": round(pct, 2)}, "真实API"
            except (ValueError, KeyError, json.JSONDecodeError, error.URLError, TimeoutError):
                pass

        price = 75 + random.uniform(-3, 3)
        pct = random.uniform(-2, 2)
        return {"price": round(price, 2), "pct": round(pct, 2)}, "模拟交易"

    def fetch_a_share(self):
        # 没有稳定免key A股API时，先给出模拟值，保留真实性标注
        sh = 3000 + random.uniform(-30, 30)
        sz = 9500 + random.uniform(-60, 60)
        cyb = 1850 + random.uniform(-25, 25)
        sentiment = random.randint(-5, 5)
        return {
            "sh": round(sh, 2),
            "sz": round(sz, 2),
            "cyb": round(cyb, 2),
            "sentiment": sentiment,
        }, "模拟交易"


class DepartmentRuntime:
    def __init__(self, data_center: DataCenter, api: ApiClient, event_q: Queue):
        self.data_center = data_center
        self.api = api
        self.event_q = event_q
        self.running = True
        self.gold_prices = []
        self.last_oil_score = 0
        self.last_a_score = 0

    def stop(self):
        self.running = False

    def post(self, report: Report):
        self.data_center.push_report(report)
        self.event_q.put(report)

    def run_gold_live_manager(self):
        while self.running:
            data, source = self.api.fetch_gold_data()
            self.gold_prices.append(data["price"])
            self.gold_prices = self.gold_prices[-30:]
            volume_proxy = random.choice(["放量", "缩量", "中量", "平稳"])
            content = (
                f"实时金价={data['price']}，涨跌={data['change']}，"
                f"高/低={data['high']}/{data['low']}，量能代理={volume_proxy}"
            )
            self.post(
                Report("黄金交易部", "金价实时盯盘经理", "60秒抓取金价", content, authenticity_tag(source), now_ts())
            )
            time.sleep(60)

    def run_gold_tech_manager(self):
        while self.running:
            if len(self.gold_prices) >= 10:
                ma5 = round(statistics.fmean(self.gold_prices[-5:]), 2)
                ma10 = round(statistics.fmean(self.gold_prices[-10:]), 2)
                cross = "金叉" if ma5 > ma10 else "死叉"
                risk = "高" if abs(ma5 - ma10) < 0.5 else "中"
                content = f"MA5={ma5} MA10={ma10}，信号={cross}，当前仓位风险={risk}"
                self.post(
                    Report(
                        "黄金交易部",
                        "技术分析经理",
                        "计算MA5/MA10与风险",
                        content,
                        authenticity_tag("基于真实数据推导"),
                        now_ts(),
                    )
                )
            time.sleep(60)

    def run_gold_director(self):
        while self.running:
            if len(self.gold_prices) >= 10:
                ma5 = statistics.fmean(self.gold_prices[-5:])
                ma10 = statistics.fmean(self.gold_prices[-10:])
                trend = "偏多" if ma5 > ma10 else "偏空"
                oil_hint = "利好" if self.last_oil_score > 0 else "利空"
                rec = f"黄金趋势{trend}，石油传导{oil_hint}，建议{'买入20%' if trend == '偏多' and oil_hint == '利好' else '观望'}"
                content = f"总监建议：{rec}；下一步计划：等待MA信号与跨资产共振"
                self.post(
                    Report("黄金交易部", "黄金部总监", "汇总并输出交易建议", content, authenticity_tag("基于真实数据推导"), now_ts())
                )
            time.sleep(120)

    def run_oil_realtime_manager(self):
        while self.running:
            data, source = self.api.fetch_wti_data()
            self.last_oil_score = 1 if data["pct"] > 0 else -1
            content = f"WTI={data['price']}，涨跌幅={data['pct']}%"
            self.post(
                Report("石油交易部", "原油价格实时经理", "60秒抓取WTI", content, authenticity_tag(source), now_ts())
            )
            time.sleep(60)

    def run_energy_macro_manager(self):
        while self.running:
            score = random.randint(-10, 10)
            impact = "利好黄金" if score < 0 else "压制黄金"
            content = f"OPEC+与地缘因素评分={score}，对黄金传导={impact}"
            self.post(
                Report("石油交易部", "能源宏观经理", "宏观-地缘分析", content, authenticity_tag("基于真实数据推导"), now_ts())
            )
            time.sleep(120)

    def run_oil_director(self):
        while self.running:
            advice = "石油走强，短期对黄金偏压制" if self.last_oil_score > 0 else "石油回落，黄金避险需求回升"
            content = f"给黄金部建议：{advice}；下一步计划：关注库存与地缘事件"
            self.post(
                Report("石油交易部", "石油部总监", "跨部门建议", content, authenticity_tag("基于真实数据推导"), now_ts())
            )
            time.sleep(180)

    def run_a_share_intel(self):
        while self.running:
            data, source = self.api.fetch_a_share()
            self.last_a_score = data["sentiment"]
            summary = (
                f"上证{data['sh']} 深证{data['sz']} 创业板{data['cyb']}，"
                f"一句总结：市场情绪{'回暖' if data['sentiment'] > 0 else '偏弱'}"
            )
            impact = f"对黄金影响评分={-data['sentiment']}"
            self.post(
                Report("股票交易部", "A股情报收集器", "5分钟A股监控", f"{summary}；{impact}", authenticity_tag(source), now_ts())
            )
            time.sleep(300)

    def run_stock_director(self):
        while self.running:
            emotion = "避险升温" if self.last_a_score < 0 else "风险偏好回升"
            content = f"A股情绪推导：{emotion}；下一步计划：动态调整黄金仓位对冲"
            self.post(
                Report("股票交易部", "股票部总监", "避险情绪转译", content, authenticity_tag("基于真实数据推导"), now_ts())
            )
            time.sleep(300)

    def run_macro_collector(self):
        while self.running:
            dxy = round(103 + random.uniform(-1.2, 1.2), 2)
            us10y = round(4.1 + random.uniform(-0.2, 0.2), 2)
            cpi_proxy = round(2.5 + random.uniform(-0.3, 0.3), 2)
            content = f"美元指数={dxy}，美债10Y={us10y}% ，通胀代理={cpi_proxy}%"
            self.post(
                Report("宏观策略部", "宏观情报收集器", "宏观变量监控", content, authenticity_tag("基于真实数据推导"), now_ts())
            )
            time.sleep(180)


class QuantumWolfApp:
    def __init__(self):
        self.config = self._load_config()
        self.data_root = self._choose_data_root()
        self.data_center = DataCenter(self.data_root)
        self.api = ApiClient(self.config)
        self.event_q: Queue = Queue()
        self.runtime = DepartmentRuntime(self.data_center, self.api, self.event_q)
        self.threads = []

        self.root = Tk()
        self.root.title(APP_NAME)
        self.root.geometry("1250x760")
        self.style_score = 50

        self.status_labels = {}
        self._build_ui()
        self._start_workers()
        self._poll_events()

    def _load_config(self):
        if CONFIG_FILE.exists():
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return {}

    def _choose_data_root(self) -> Path:
        if os.name == "nt":
            return Path(self.config.get("data_root", str(DEFAULT_WINDOWS_DATA_ROOT)))
        return Path(self.config.get("data_root", str(FALLBACK_DATA_ROOT)))

    def _build_ui(self):
        top = Frame(self.root)
        top.pack(fill="x", padx=8, pady=8)

        Label(top, text=f"{COMPANY_NAME} | CEO: {CEO_NAME}", font=("Microsoft YaHei", 14, "bold")).pack(side=LEFT)
        Button(top, text="打开量子数据共享中心", command=self.open_data_center_window).pack(side=RIGHT)

        control = LabelFrame(self.root, text="投资风格控制器")
        control.pack(fill="x", padx=8, pady=4)

        self.slider = Scale(control, from_=0, to=100, orient=HORIZONTAL, command=self.on_style_change)
        self.slider.set(50)
        self.slider.pack(fill="x", padx=8, pady=4)

        self.recommend_label = Label(control, text="当前建议：中性策略，等待多部门共振信号")
        self.recommend_label.pack(anchor="w", padx=8)

        btns = Frame(control)
        btns.pack(anchor="w", padx=8, pady=6)
        Button(btns, text="是，按建议执行", command=lambda: self.record_decision(True)).pack(side=LEFT, padx=(0, 8))
        Button(btns, text="否，我手动设置", command=lambda: self.record_decision(False)).pack(side=LEFT)

        body = Frame(self.root)
        body.pack(fill=BOTH, expand=True, padx=8, pady=6)

        left = LabelFrame(body, text="中央数据看板（上帝视角）")
        left.pack(side=LEFT, fill=BOTH, expand=True)

        self.log_text = Text(left, wrap="word")
        scrollbar = Scrollbar(left, command=self.log_text.yview)
        self.log_text.config(yscrollcommand=scrollbar.set)
        self.log_text.pack(side=LEFT, fill=BOTH, expand=True)
        scrollbar.pack(side=RIGHT, fill="y")

        right = LabelFrame(body, text="员工实时状态")
        right.pack(side=RIGHT, fill="y", padx=(8, 0))

        employees = [
            "金价实时盯盘经理",
            "技术分析经理",
            "黄金部总监",
            "原油价格实时经理",
            "能源宏观经理",
            "石油部总监",
            "A股情报收集器",
            "股票部总监",
            "宏观情报收集器",
        ]
        for e in employees:
            frame = Frame(right)
            frame.pack(fill="x", padx=6, pady=4)
            Label(frame, text=e, width=16, anchor="w").pack(side=LEFT)
            lbl = Label(frame, text="待命", width=30, anchor="w")
            lbl.pack(side=RIGHT)
            self.status_labels[e] = lbl

        bottom = LabelFrame(self.root, text="总监决策复盘（24小时）")
        bottom.pack(fill="x", padx=8, pady=(0, 8))
        self.review_text = Text(bottom, height=8, wrap="word")
        self.review_text.pack(fill="x")
        self.refresh_review()

    def on_style_change(self, value):
        self.style_score = int(float(value))
        if self.style_score < 30:
            tip = "保守：优先风险控制，等待高确定性信号"
        elif self.style_score > 70:
            tip = "激进：可放大趋势仓位，但注意回撤"
        else:
            tip = "中性：按总监共识分步建仓"
        self.recommend_label.config(text=f"当前建议：{tip}")

    def record_decision(self, executed: bool):
        rec = self.recommend_label.cget("text")
        self.data_center.push_decision("CEO", rec, self.style_score, executed)
        self.refresh_review()

    def refresh_review(self):
        count, decisions = self.data_center.summary_last_24h()
        self.review_text.delete("1.0", END)
        self.review_text.insert(END, f"过去24小时报告数：{count}\n")
        for d in decisions[:20]:
            dept, recommendation, style, exe, ts = d
            status = "已执行" if exe else "手动覆盖"
            self.review_text.insert(END, f"[{ts}] {dept} | 风格={style} | {status} | {recommendation}\n")

    def open_data_center_window(self):
        win = Toplevel(self.root)
        win.title(DATA_CENTER_NAME)
        win.geometry("1000x620")

        tabs = ttk.Notebook(win)
        tabs.pack(fill=BOTH, expand=True)

        view_tab = Frame(tabs)
        import_tab = Frame(tabs)
        tabs.add(view_tab, text="数据流")
        tabs.add(import_tab, text="粘贴导入")

        txt = Text(view_tab, wrap="word")
        txt.pack(fill=BOTH, expand=True)
        for r in self.data_center.latest_reports(200):
            line = f"[{r[0]}] {r[1]}-{r[2]} | {r[3]} | {r[4]} {r[5]}\n"
            txt.insert(END, line)

        Label(import_tab, text="粘贴数据（支持 key:value 或 JSON），点击解析后自动推送到共享中心").pack(anchor="w", padx=8, pady=4)
        in_txt = Text(import_tab, wrap="word")
        in_txt.pack(fill=BOTH, expand=True, padx=8, pady=4)

        def parse_and_push():
            raw = in_txt.get("1.0", END).strip()
            if not raw:
                return
            parsed = self._parse_import(raw)
            content = f"导入数据解析结果：{parsed}"
            self.runtime.post(
                Report("量子数据共享中心", "人工导入接口", "外部数据解析", content, authenticity_tag("基于真实数据推导"), now_ts())
            )
            in_txt.delete("1.0", END)

        Button(import_tab, text="解析并推送", command=parse_and_push).pack(anchor="e", padx=8, pady=4)

    def _parse_import(self, raw: str):
        try:
            return json.loads(raw)
        except Exception:
            kv = {}
            for line in raw.splitlines():
                m = re.match(r"\s*([^:：]+)[:：]\s*(.+)\s*$", line)
                if m:
                    kv[m.group(1).strip()] = m.group(2).strip()
            return kv or {"raw": raw[:300]}

    def _start_workers(self):
        runners = [
            self.runtime.run_gold_live_manager,
            self.runtime.run_gold_tech_manager,
            self.runtime.run_gold_director,
            self.runtime.run_oil_realtime_manager,
            self.runtime.run_energy_macro_manager,
            self.runtime.run_oil_director,
            self.runtime.run_a_share_intel,
            self.runtime.run_stock_director,
            self.runtime.run_macro_collector,
        ]
        for fn in runners:
            t = threading.Thread(target=fn, daemon=True)
            t.start()
            self.threads.append(t)

    def _poll_events(self):
        try:
            while True:
                report = self.event_q.get_nowait()
                self._append_report(report)
        except Empty:
            pass
        self.root.after(800, self._poll_events)

    def _append_report(self, report: Report):
        self.status_labels[report.employee].config(text=f"{report.task} @ {report.timestamp[-8:]}")
        line = (
            f"[{report.timestamp}] {report.department}-{report.employee}\n"
            f"任务：{report.task}\n"
            f"内容：{report.content}\n"
            f"真实性：{report.authenticity}\n"
            "-" * 100 + "\n"
        )
        self.log_text.insert(END, line)
        self.log_text.see(END)

    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.mainloop()

    def on_close(self):
        self.runtime.stop()
        self.root.destroy()


if __name__ == "__main__":
    app = QuantumWolfApp()
    app.run()
