# -*- coding: utf-8 -*-
"""生成 T-20261128-02/03 交付物 D：周复盘 Excel 模板（v2 定稿，20 列 A–T 契约，公式自动算）

依据：
- mini 附件 04_周复盘字段表.md（v2，2026-11-28 15:35 定稿，20 列 A–T）
- 任务_T-20261128-02.md / 任务_T-20261128-03.md / 答复_R-20261128-02.md / 答复_R-20261128-03.md
公式：
- K 建议天数      = P / (24 * Q)
- L 油耗偏差成本  = (I − H) * 油价 * J          （参数页 B2）
- M 时间偏差成本  = (实际航行天数 − K) * 日租金  （参数页 B3 / B4）
- N 合计          = L + M（允许负值，负 = 省钱）
参数页三输入：油价、日租金、实际航行天数。
禁用固定 40/7，禁用 MAX(0,…)。
"""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment

OUT = "/Users/shawn/handoff/from_book/航速CII界面_T-20261128-01/04_周复盘模板.xlsx"

# A–T 为 mini 附件 04_周复盘字段表.md（v2 定稿）的 20 列契约，列位以此为准
HEADERS = [
    "周次", "船名", "航段", "载态", "建议转速", "实际平均转速", "转速偏差",     # A–G
    "建议日耗 t", "实际日耗 t", "执行天数", "建议天数",                       # H–K
    "油耗偏差成本 USD", "时间偏差成本 USD", "偏差成本合计 USD",               # L–N
    "是否执行", "航段里程 nm", "建议航速 kn",                                 # O–Q
    "未执行原因", "曲线修正记录", "CII 余量 %",                               # R–T
]
WIDTHS = [9, 20, 26, 11, 11, 13, 11, 12, 12, 11, 11, 15, 15, 15, 11, 13, 13, 18, 24, 12]

wb = Workbook()
ws = wb.active
ws.title = "周复盘"

thin = Side(style="thin", color="D9D9D9")
border = Border(left=thin, right=thin, top=thin, bottom=thin)
hdr_fill = PatternFill("solid", fgColor="1F4E79")
hdr_font = Font(color="FFFFFF", bold=True, size=10)
calc_fill = PatternFill("solid", fgColor="E2F0D9")   # 公式列高亮（G/K/L/M/N）
input_fill = PatternFill("solid", fgColor="FFF2CC")  # 新增输入列高亮（P/Q）

for i, h in enumerate(HEADERS, 1):
    c = ws.cell(row=1, column=i, value=h)
    c.fill = hdr_fill
    c.font = hdr_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    c.border = border
    ws.column_dimensions[get_column_letter(i)].width = WIDTHS[i - 1]
ws.row_dimensions[1].height = 30

# 公式与格式（行 2–201）
for r in range(2, 202):
    # G 转速偏差 = F − E
    ws.cell(r, 7, f'=IF(OR(E{r}="",F{r}=""),"",ROUND(F{r}-E{r},1))')
    # K 建议天数 = P / (24 * Q)
    ws.cell(r, 11, f'=IF(OR(P{r}="",Q{r}="",Q{r}=0),"",ROUND(P{r}/(24*Q{r}),1))')
    # L 油耗偏差成本 = (I − H) * 油价 * J
    ws.cell(r, 12, f'=IF(OR(H{r}="",I{r}="",J{r}=""),"",ROUND((I{r}-H{r})*参数!$B$2*J{r},0))')
    # M 时间偏差成本 = (实际航行天数 − K) * 日租金
    ws.cell(r, 13, f'=IF(OR(K{r}=""),"",ROUND((参数!$B$4-K{r})*参数!$B$3,0))')
    # N 合计 = L + M（允许负值）
    ws.cell(r, 14, f'=IF(OR(L{r}="",M{r}=""),"",L{r}+M{r})')
    for col in (7, 11, 12, 13, 14):
        ws.cell(r, col).fill = calc_fill
    for col in (16, 17):
        ws.cell(r, col).fill = input_fill
    for col in (5, 6, 7, 8, 9, 11, 17, 20):
        ws.cell(r, col).number_format = "0.0"
    for col in (12, 13, 14):
        ws.cell(r, col).number_format = '#,##0;[Red]-#,##0'
    ws.cell(r, 10).number_format = "0"
    ws.cell(r, 16).number_format = "0"
    for col in range(1, 21):
        ws.cell(r, col).border = border
        ws.cell(r, col).alignment = Alignment(vertical="center")

# 关键公式批注
ws.cell(2, 11).comment = Comment(
    "K 建议天数 = 航段里程 P ÷ (24 × 建议航速 Q)\n"
    "由里程与建议转速对应 SOG 算出，不使用固定计划天数。", "皮卡丘")
ws.cell(2, 12).comment = Comment(
    "L 油耗偏差成本 = (实际日耗 I − 建议日耗 H) × 油价 × 执行天数 J\n"
    "油价取「参数」页 B2。", "皮卡丘")
ws.cell(2, 13).comment = Comment(
    "M 时间偏差成本 = (实际航行天数 − 建议天数 K) × 日租金\n"
    "实际航行天数取「参数」页 B4（该周航行天数，不含在港/锚泊）；日租金取 B3。", "皮卡丘")
ws.cell(2, 14).comment = Comment(
    "N = L + M，分开算再相加，允许一正一负相抵。\n"
    "结果为负 = 省钱，正 = 多花。不使用 MAX(0,…)。", "皮卡丘")
ws.cell(2, 7).comment = Comment("G = F − E（实际平均转速 − 建议转速），保留 1 位小数。", "皮卡丘")
ws.cell(1, 16).comment = Comment(
    "P 航段里程 nm：本航段实际里程（输入列，v2 定稿采纳）。", "皮卡丘")
ws.cell(1, 17).comment = Comment(
    "Q 建议航速 kn：建议转速对应的 SOG（输入列，单位 kn 不是 rpm）。", "皮卡丘")

# 下拉：载态 D / 是否执行 O / 未执行原因 R
dv_load = DataValidation(type="list", formula1='"Laden,Ballast"', allow_blank=True)
dv_yn = DataValidation(type="list", formula1='"是,否,部分"', allow_blank=True)
dv_why = DataValidation(type="list", formula1='"船期,天气,租家要求,船长判断,其他"', allow_blank=True)
for dv, rng in [(dv_load, "D2:D201"), (dv_yn, "O2:O201"), (dv_why, "R2:R201")]:
    ws.add_data_validation(dv)
    dv.add(rng)

ws.freeze_panes = "C2"
ws.auto_filter.ref = "A1:T201"

# 参数页（三输入：油价 B2 / 日租金 B3 / 实际航行天数 B4）
p = wb.create_sheet("参数")
p_rows = [
    ["参数", "值", "说明"],
    ["油价 USD/t", 596.5, "取当日 HSFO，样例 2026-11-28 为 596.5（小虾果样例值，未独立复核）"],
    ["日租金 USD/day", 42000, "测试值(BCI系数待校准)，实际以租船部成交价为准"],
    ["实际航行天数 day", None, "本周航行天数（不含在港/锚泊），每周填写；用于 M 列时间偏差成本"],
    ["碳系数 HFO", 3.114, "t CO2 / t 油，MEPC.364(79)"],
    ["碳系数 LFO", 3.151, "t CO2 / t 油，MEPC.364(79)"],
    ["碳系数 MGO", 3.206, "t CO2 / t 油，MEPC.364(79)"],
]
for r, row in enumerate(p_rows, 1):
    for c, v in enumerate(row, 1):
        cell = p.cell(r, c, v)
        if r == 1:
            cell.fill = hdr_fill
            cell.font = hdr_font
p.column_dimensions["A"].width = 20
p.column_dimensions["B"].width = 16
p.column_dimensions["C"].width = 62
p.cell(2, 2).number_format = "0.0"
p.cell(3, 2).number_format = "#,##0"
p.cell(4, 2).number_format = "0"
p.cell(4, 2).fill = PatternFill("solid", fgColor="FFF2CC")
for r in range(2, len(p_rows) + 1):
    p.cell(r, 3).alignment = Alignment(wrap_text=True, vertical="center")

# 说明页
s = wb.create_sheet("说明")
notes = [
    ["周复盘模板 · 字段说明（v2 定稿）", ""],
    ["对应任务", "T-20261128-02 / T-20261128-03 交付物 D（20 列 A–T 定稿，已按答复 R-20261128-03 执行）"],
    ["字段来源", "mini 附件 04_周复盘字段表.md（v2，2026-11-28 15:35 定稿，20 列）；P 航段里程 / Q 建议航速为 mini 采纳的 book 提案"],
    ["使用方式", "每周填 A–F、H–J、O–T 与参数页三输入；G/K/L/M/N 为公式列自动计算，请勿手工覆盖"],
    ["参数页输入", "仅三输入：油价（B2）、日租金（B3）、实际航行天数（B4，每周填写）"],
    ["公式口径", "K=P/(24×Q)；L=(I−H)×油价×J；M=(实际航行天数−K)×日租金；N=L+M，允许负值（负=省钱）"],
    ["禁用项", "不使用固定计划天数 40/7，不使用 MAX(0,…)；油耗与时间分开算再相加"],
    ["载态口径", "Laden / Ballast，按午报"],
    ["转速精度", "0.1 rpm；航速 0.01 kn"],
    ["油耗口径", "全船油耗：主机 + 副机 + 锅炉（不含滑油）"],
    ["数据真实性", "本模板不含任何样例数值；参数页为测试值，实际使用前须替换为当日真实油价与租金"],
    ["数据缺失", "缺数据留空，不填 0、不推算；公式列遇空自动显示空"],
    ["影子模式", "O/R 列用于记录船长是否执行及原因，是评估采纳率的必需字段"],
    ["角色边界", "本表由 book 出壳；数值口径由 mini 审核；是否上线由 Shawn 决定"],
]
for r, row in enumerate(notes, 1):
    for c, v in enumerate(row, 1):
        cell = s.cell(r, c, v)
        if r == 1:
            cell.font = Font(bold=True, size=13)
s.column_dimensions["A"].width = 18
s.column_dimensions["B"].width = 88
for r in range(2, len(notes) + 1):
    s.cell(r, 2).alignment = Alignment(wrap_text=True, vertical="center")

wb.save(OUT)
print("saved:", OUT)
