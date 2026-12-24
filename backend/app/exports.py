import csv
import io
import os
import tempfile
from datetime import datetime
from urllib.parse import quote
from xml.sax.saxutils import escape
from fastapi import HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import or_, select
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
import qrcode

from . import models as m
from .services import demand_to_dict, claim_to_dict, shipment_to_dict, stock_rows, overview_stats, fmt_dt, PUBLIC_DEMAND_STATUSES, mask_name, mask_tracking
from .action_board import action_board
from .auth import has_role

FONT_NAME = "STSong-Light"
try:
    pdfmetrics.registerFont(UnicodeCIDFont(FONT_NAME))
except Exception:
    pass

STATUS_LABELS = {
    "PUBLISHED": "募集中/履约中", "PAUSED": "已暂停", "DRAFT": "草稿", "PENDING_REVIEW": "待初审",
    "PENDING_APPROVAL": "待批复", "RETURNED": "退回补正", "REJECTED": "已驳回", "DELISTED": "已下架",
    "COMPLETED": "已完成", "CLOSED": "已关闭", "IN_TRANSIT": "运输中", "ARRIVED": "已到集散点",
    "SIGNED": "已签收", "EXCEPTION": "异常中", "CONFIRMED": "已确认", "PENDING_CONFIRM": "待责任人确认",
    "QUALIFIED": "合格", "PENDING": "待检", "FROZEN": "冻结", "DAMAGED": "残损",
    "WAYBILL_FILLED": "已填运单待揽收", "SHIPPED": "已填运单·待揽收/在途", "PENDING_SHIPMENT": "待填运单",
    "RECEIVED": "已签收", "EXPIRED": "超时释放", "CANCELLED": "已取消", "RETURNING": "退运中",
    "VERIFIED": "已核验", "PENDING_OFFICIAL": "待官方核验", "OFFICIAL_VERIFIED": "官方已核验",
    "ARRIVAL_ASSIST": "到货协助员", "DISTRIBUTION_ASSIST": "拣货分发协助员",
}

OUTBOUND_STATUS_LABELS = {
    "PENDING_CONFIRM": "已预占·待确认出库", "SHIPPED": "已出库在途", "SIGNED": "已送达签收", "CANCELLED": "已取消",
}

def _clean_ctrl(text):
    # 去除 Excel/XML 非法控制字符（\x00-\x08、\x0b-\x0c、\x0e-\x1f），保留正常换行 \n 与制表符 \t。
    return ILLEGAL_CHARACTERS_RE.sub("", text)

def safe_cell(value):
    # CSV 导出：数值（含负数）原样输出保证可求和；对公式字符开头（含前导 Tab/CR/空白绕过）的字符串加单引号防公式注入。
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    text = _clean_ctrl(str(value))
    if text.startswith(("\t", "\r")) or text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text

def _pdf_text(value):
    # reportlab Paragraph 解析类 HTML 标签，用户文本必须先清洗控制字符并做 XML 转义（< & >），避免 500 或被当作标签吞字。
    text = "" if value is None else _clean_ctrl(str(value))
    return escape(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br/>")

def label_status(v):
    return STATUS_LABELS.get(v, v or "")

def _unlink_temp_quietly(path):
    try:
        os.unlink(path)
    except OSError:
        pass

def _file_response_cleanup(path, media_type, filename):
    # NamedTemporaryFile(delete=False) 不会自动清理；挂载后台任务在响应体发送完成后删除临时文件，防止磁盘泄漏。
    bg = BackgroundTasks()
    bg.add_task(_unlink_temp_quietly, path)
    return FileResponse(path, media_type=media_type, filename=filename, background=bg)

def collect_table(db: Session, t: str, event_id=None, user=None):
    if t in ("demands", "report"):
        rows = []
        q = db.query(m.Demand).order_by(m.Demand.updated_at.desc())
        if event_id:
            q = q.filter_by(event_id=int(event_id))
        if not (user and has_role(user, "admin", "reviewer")):
            if user and "demand" in (user.roles or []) and user.org_id:
                q = q.filter(or_(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES), m.Demand.org_id == user.org_id, m.Demand.created_by_id == user.id))
            elif user:
                q = q.filter(or_(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES), m.Demand.created_by_id == user.id))
            else:
                q = q.filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES))
        for d in q.all():
            x = demand_to_dict(db, d)
            st = x["stats"]
            rows.append([
                x["code"], x["title"], x["event_title"], x["org_name"], x["region"], label_status(x["status"]),
                x["urgency"], st["required_qty"], st["received_qty"], st["in_transit_qty"], st["waybill_people"],
                st["unshipped_people"], f'{st["fulfillment_rate"]}%', x["deadline"], x["cost_bearer"],
            ])
        headers = ["需求编号", "需求名称", "所属事件", "需求方", "地区", "状态", "紧急度", "批复量(基准件)", "累计签收", "在途中", "已填运单人数", "待发货认领人数", "实物到位率", "需要到位时间", "成本承担方式"]
        return headers, rows

    if t == "logistics":
        q = db.query(m.Shipment).order_by(m.Shipment.created_at.desc())
        if event_id:
            q = q.filter_by(event_id=int(event_id))
        if user and "demand" in (user.roles or []) and not has_role(user, "warehouse", "reviewer") and user.org_id:
            org_dids = [row[0] for row in db.query(m.Demand.id).filter_by(org_id=user.org_id).all()]
            q = q.filter(m.Shipment.demand_id.in_(org_dids or [0]))
        rows = []
        for s in q.all():
            d = db.get(m.Demand, s.demand_id) if s.demand_id else None
            is_anon = bool(s.claim_id and db.query(m.Claim).filter_by(id=s.claim_id, anonymous=True).first())
            can_full = bool(user and (has_role(user, "warehouse", "reviewer") or s.donor_id == user.id or ("demand" in (user.roles or []) and d and d.org_id == user.org_id)))
            tracking_disp = s.tracking_no if can_full else mask_tracking(s.tracking_no)
            if can_full:
                donor_disp = "匿名捐赠人" if (is_anon and s.donor_id != user.id and not has_role(user, "admin")) else (s.donor_name or "")
            elif not s.donor_id and s.donor_name:
                donor_disp = s.donor_name
            else:
                donor_disp = "匿名捐赠人" if is_anon else mask_name(s.donor_name)
            rows.append([
                tracking_disp, s.carrier, donor_disp, label_status(s.status), d.title if d else "统筹调拨",
                s.origin, s.destination, s.total_qty, s.received_qty, s.current_location, label_status("EXCEPTION") if s.has_exception else "正常",
                fmt_dt(s.signed_at),
            ])
        headers = ["运单号", "承运方", "发货方", "状态", "关联需求", "始发地", "目的地", "发运数量", "签收数量", "当前位置", "异常标记", "签收时间"]
        return headers, rows

    if t == "inventory":
        rows = []
        for r in stock_rows(db):
            rows.append([r["warehouse_name"], r["location_code"], r["sku"], r["item_name"], r["batch_no"], r["expiry_date"], label_status(r["quality_status"]), r["designation"], r["quantity"], r["reserved_qty"], r["available_qty"], r["unit"]])
        headers = ["仓库", "库位", "SKU", "物资名称", "批次号", "有效期至", "质量状态", "定向约束", "库存结存", "已预占", "可用库存", "单位"]
        return headers, rows

    if t == "inbound":
        names = {w.id: w.name for w in db.query(m.Warehouse).all()}
        q = db.query(m.InboundOrder)
        if event_id:
            q = q.filter(m.InboundOrder.shipment_id.in_(select(m.Shipment.id).where(m.Shipment.event_id == int(event_id))))
        rows = []
        for o in q.order_by(m.InboundOrder.created_at.desc()).all():
            item_txt = "；".join(f"{i.get('item_name')} {i.get('qty')}{i.get('unit', '件')}" for i in (o.items or []) if not i.get("__meta__"))
            rows.append([o.code, names.get(o.warehouse_id, ""), o.tracking_no, label_status(o.status), item_txt, o.created_by_name, o.confirmed_by, o.cost_bearer, fmt_dt(o.created_at), fmt_dt(o.confirmed_at)])
        headers = ["入库单号", "仓库", "来源运单", "状态", "入库明细", "制单/清点人", "最终确认责任人", "成本承担方式", "制单时间", "过账时间"]
        return headers, rows

    if t == "outbound":
        names = {w.id: w.name for w in db.query(m.Warehouse).all()}
        q = db.query(m.OutboundOrder)
        if event_id:
            q = q.filter(or_(
                m.OutboundOrder.demand_id.in_(select(m.Demand.id).where(m.Demand.event_id == int(event_id))),
                m.OutboundOrder.shipment_id.in_(select(m.Shipment.id).where(m.Shipment.event_id == int(event_id))),
            ))
        rows = []
        for o in q.order_by(m.OutboundOrder.created_at.desc()).all():
            item_txt = "；".join(f"{i.get('item_name')} {i.get('qty')}{i.get('unit', '件')}" for i in (o.items or []) if not i.get("__meta__"))
            rows.append([o.code, names.get(o.warehouse_id, ""), o.destination, OUTBOUND_STATUS_LABELS.get(o.status, label_status(o.status)), item_txt, o.created_by_name, o.confirmed_by, o.cost_bearer, fmt_dt(o.signed_at or o.shipped_at)])
        headers = ["出库单号", "仓库", "送达目的地", "状态", "出库明细", "制单人", "确认责任人", "成本承担方式", "出库/送达时间"]
        return headers, rows

    if t == "volunteers":
        q = db.query(m.VolunteerProfile)
        if event_id:
            q = q.filter(m.VolunteerProfile.user_id.in_(select(m.VolunteerAssignment.user_id).where(m.VolunteerAssignment.event_id == int(event_id))))
        rows = []
        for v in q.all():
            u = db.get(m.User, v.user_id)
            rows.append([u.name if u else v.real_name, v.home_region, v.service_regions, v.official_org, v.auth_no, label_status(v.official_status), v.auth_valid_until, v.hours, v.tasks_done, v.cost_bearer if hasattr(v, "cost_bearer") else "志愿服务不计费"])
        headers = ["志愿者", "常住地区", "服务范围", "线下授权机构", "授权函编号", "核验状态", "授权有效期", "核验工时", "完成任务数", "成本承担方式"]
        return headers, rows

    raise HTTPException(status_code=400, detail="不支持的报表类型")

def write_xlsx_sheets(wb: Workbook, title: str, headers: list, rows: list, first=True):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title[:28]
    ws.append([f"驰援云桥 · {title}", f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}", "口径：认领意向不计入已筹到；库存以责任人过账为准"])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(1, len(headers)))
    ws.cell(1, 1).font = Font(name="微软雅黑", size=14, bold=True, color="FFFFFF")
    ws.cell(1, 1).fill = PatternFill("solid", fgColor="144C48")
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="DCEEEA")
    thin = Side(style="thin", color="D8E2E0")
    for cell in ws[2]:
        cell.font = Font(name="微软雅黑", bold=True, color="144C48")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(bottom=thin)
    for r in rows:
        ws.append([v if v is None or isinstance(v, (int, float)) else _clean_ctrl(str(v)) for v in r])
        for c in ws[ws.max_row]:
            if c.data_type == "f":
                # XLSX 中以 = 开头的字符串强制按纯文本单元格写入，既不触发公式也不带可见单引号。
                c.data_type = "s"
    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:{get_column_letter(len(headers))}{max(2, len(rows) + 2)}"
    for col in range(1, len(headers) + 1):
        max_len = len(str(headers[col - 1])) + 4
        for r in range(3, min(len(rows) + 3, 200)):
            max_len = max(max_len, min(len(str(ws.cell(r, col).value or "")), 42))
        ws.column_dimensions[get_column_letter(col)].width = min(max(max_len * 1.5, 12), 50)
    for row in ws.iter_rows(min_row=3):
        for c in row:
            c.alignment = Alignment(vertical="center", wrap_text=True)
            c.font = Font(name="微软雅黑", size=10)

def _action_rank_rows(b):
    rows = []
    for idx, r in enumerate(b.get("rankings") or [], 1):
        rows.append([
            idx, r["code"], r["title"], r["event_title"], r["org_name"], r["urgency"], r["status_label"],
            r["required_qty"], r["received_qty"], r["in_transit_qty"], r["remaining_gap_qty"],
            f'{r["fulfillment_rate"]}%', r["focus_label"], r["focus_value"],
        ])
    headers = ["排名", "需求编号", "需求名称", "所属事件", "需求方", "紧急度", "状态", "批复量", "已签收", "在途中", "剩余缺口", "实物到位率", "当前侧重维度", "侧重数值"]
    return headers, rows


def export_action_board(b, fmt, stamp):
    board_label = f'{b["scope_label"]} · {b["board_title"]}'
    focus_label = next((o["label"] for o in b.get("focus_options") or [] if o["value"] == b.get("active_focus")), b.get("active_focus"))
    rank_headers, rank_rows = _action_rank_rows(b)

    if fmt == "csv":
        f = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
        f.write(b"\xef\xbb\xbf")
        f.close()
        with open(f.name, "w", encoding="utf-8-sig", newline="") as out:
            w = csv.writer(out)
            w.writerow(["行动视角", "行动名称", "当前侧重", "统计口径：认领意向不计入实物到位，在途不计入已签收"])
            w.writerow([b["scope_label"], b["board_title"], focus_label, "；".join(b.get("caliber_notes") or [])])
            w.writerow([])
            w.writerow(rank_headers)
            for r in rank_rows:
                w.writerow([safe_cell(v) for v in r])
        return _file_response_cleanup(f.name, "text/csv; charset=utf-8", f"action_board_{b['scope']}_{stamp}.csv")

    if fmt == "xlsx":
        wb = Workbook()
        write_xlsx_sheets(wb, "行动需求排行", rank_headers, rank_rows)
        kpi_rows = [
            ["行动看板", b["board_title"]], ["行动视角", b["scope_label"]], ["当前侧重", focus_label],
            ["侧重说明", b["emphasis_desc"]], ["统计口径", "；".join(b.get("caliber_notes") or [])], ["生成时间", b["updated_at"]],
        ] + [[k["label"], f'{k["value"]}{k["unit"]}', k["hint"]] for k in b.get("kpis") or []]
        write_xlsx_sheets(wb, "行动KPI与口径", ["项目/指标", "数值/内容", "口径与提示"], kpi_rows, first=False)
        cat_rows = [
            [c["category"], c["required_qty"], c["received_qty"], c.get("in_transit_qty") or 0, c["remaining_gap_qty"], f'{c["fulfillment_rate"]}%', c["demand_count"], c.get("urgent_demand_count", 0)]
            for c in (b.get("category_table") or [])
        ]
        if cat_rows:
            write_xlsx_sheets(wb, "分类透视", ["物资分类", "批复量", "已签收", "在途中", "剩余缺口", "到位率", "需求数", "紧急需求数"], cat_rows, first=False)
        org_rows = [[o["org_name"], o["region"], o["demand_count"], o["urgent_count"], o["required_qty"], o["received_qty"], o["in_transit_qty"], o["remaining_gap_qty"], f'{o["fulfillment_rate"]}%'] for o in (b.get("org_rankings") or [])]
        if org_rows:
            write_xlsx_sheets(wb, "需求方机构协同", ["需求机构", "地区", "需求数", "紧急需求数", "批复量", "已签收", "在途中", "剩余缺口", "到位率"], org_rows, first=False)
        if b.get("warehouse_mode") == "warehouse_summary" and b.get("warehouse_rows"):
            wrows = [[w["warehouse_name"], w["region"], w["batch_count"], w["quantity"], w["available_qty"], w["reserved_qty"], f'{w["capacity_rate"]}%', w["pending_inbound"], w["open_outbound"]] for w in b["warehouse_rows"]]
            write_xlsx_sheets(wb, "仓库周转汇总", ["仓库", "地区", "批次数", "账面结存", "可用库存", "已预占", "库容占用", "待确认入库单", "未完结出库单"], wrows, first=False)
        elif b.get("warehouse_mode") == "category_stock" and b.get("warehouse_rows"):
            wrows = [[w["warehouse_name"], w["item_name"], w["batch_no"], w["quantity"], w["reserved_qty"], w["available_qty"], w["unit"], w["quality_status"], w["expiry_date"]] for w in b["warehouse_rows"]]
            write_xlsx_sheets(wb, "品类库存批次", ["仓库", "物资名称", "批次号", "结存", "已预占", "可用库存", "单位", "质量状态", "有效期至"], wrows, first=False)
        path = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx").name
        wb.save(path)
        return _file_response_cleanup(path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"action_board_{b['scope']}_{stamp}.xlsx")

    if fmt == "pdf":
        path = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf").name
        pagesize = landscape(A4)
        doc = SimpleDocTemplate(path, pagesize=pagesize, leftMargin=26, rightMargin=26, topMargin=32, bottomMargin=34)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("ABTitle", parent=styles["Title"], fontName=FONT_NAME, fontSize=19, leading=25, textColor=colors.HexColor("#144C48"), alignment=1)
        sub_style = ParagraphStyle("ABSub", parent=styles["Normal"], fontName=FONT_NAME, fontSize=9, leading=14, textColor=colors.HexColor("#556864"))
        body_style = ParagraphStyle("ABBody", parent=styles["Normal"], fontName=FONT_NAME, fontSize=8.5, leading=12)
        head_style = ParagraphStyle("ABHead", parent=body_style, textColor=colors.white, alignment=1)
        kpi_val = ParagraphStyle("ABKpiVal", parent=title_style, fontSize=16, alignment=1)

        avail_w = pagesize[0] - 52
        story = [
            Paragraph("驰援云桥 · " + _pdf_text(b["board_title"]), title_style),
            Spacer(1, 6),
            Paragraph(f"行动视角：{_pdf_text(b['scope_label'])}　|　当前侧重：{_pdf_text(focus_label)}　|　导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}　|　生成时间：{_pdf_text(b['updated_at'])}", sub_style),
            Spacer(1, 4),
            Paragraph(f"行动范围说明：{_pdf_text(b['board_subtitle'])}", sub_style),
            Spacer(1, 10),
        ]
        kpis = b.get("kpis") or []
        kpi_cells = []
        for i in range(0, min(len(kpis), 6), 3):
            group = kpis[i:i + 3]
            while len(group) < 3:
                group.append({"label": "", "value": "", "unit": "", "hint": ""})
            kpi_cells.append([
                Table([[Paragraph(_pdf_text(k["label"]), sub_style)], [Paragraph(f'{_pdf_text(k["value"])}{_pdf_text(k["unit"])}', kpi_val)], [Paragraph(_pdf_text(k["hint"]), sub_style)]], colWidths=[avail_w / 3 - 8])
                for k in group
            ])
        for row in kpi_cells:
            kt = Table([row], colWidths=[avail_w / 3] * 3)
            kt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F7F5")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#CFE3DE")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCEBE7")),
                ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            story += [kt, Spacer(1, 8)]

        story += [
            Paragraph("一、当前行动侧重与统计口径", ParagraphStyle("ABH2", parent=body_style, fontName=FONT_NAME, fontSize=11, textColor=colors.HexColor("#144C48"))),
            Spacer(1, 4),
            Paragraph(f"<b>{_pdf_text(b.get('emphasis_title'))}</b>：{_pdf_text(b['emphasis_desc'])}", body_style),
            Spacer(1, 4),
        ]
        for note in (b.get("caliber_notes") or [])[:4]:
            story.append(Paragraph("· " + _pdf_text(note), sub_style))
        story += [Spacer(1, 10), Paragraph(f"二、{_pdf_text(b.get('ranking_title', '行动执行排行'))}（{_pdf_text(b.get('ranking_sort_label', ''))}）", body_style), Spacer(1, 5)]

        p_headers = ["需求名称", "所属事件", "紧急度", "批复量", "已签收", "在途中", "剩余缺口", "到位率", "当前侧重值"]
        p_rows = [
            [r["title"], r["event_title"][:14], r["urgency"], r["required_qty"], r["received_qty"], r["in_transit_qty"], r["remaining_gap_qty"], f'{r["fulfillment_rate"]}%', f'{r["focus_label"]} {r["focus_value"]}']
            for r in (b.get("rankings") or [])[:18]
        ]
        if not p_rows:
            p_rows = [["当前行动范围内暂无公开需求明细", "-", "-", 0, 0, 0, 0, "0%", "-"]]
        col_w = [avail_w * 0.22, avail_w * 0.15, avail_w * 0.06, avail_w * 0.08, avail_w * 0.08, avail_w * 0.08, avail_w * 0.08, avail_w * 0.08, avail_w * 0.17]
        data = [[Paragraph(_pdf_text(h), head_style) for h in p_headers]] + [[Paragraph(_pdf_text(v), body_style) for v in r] for r in p_rows]
        tbl = Table(data, colWidths=col_w, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#144C48")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F9F8")]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E3E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story += [tbl, Spacer(1, 14)]
        qr_img = io.BytesIO()
        qrcode.make(f"RELIEFLINK:ACTION:{b['scope']}:{b.get('active_focus')}:{stamp}").save(qr_img, format="PNG")
        qr_img.seek(0)
        footer = Table([[Image(qr_img, width=62, height=62), Paragraph(f"报表校验码：RL-AB-{stamp}<br/>本文件按公众选择的行动视角与侧重指标实时生成；认领意向不计入实物到位，在途不计入已签收。<br/><br/>经办人：____________　复核人：____________　日期：____________", body_style)]], colWidths=[80, avail_w - 80])
        footer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(footer)

        def on_page(canvas, doc_obj):
            canvas.saveState()
            canvas.setFont(FONT_NAME, 8)
            canvas.setFillColor(colors.HexColor("#6B7B78"))
            canvas.drawString(26, 18, "驰援云桥 · 行动视角透明公示报告")
            canvas.drawRightString(pagesize[0] - 26, 18, f"第 {doc_obj.page} 页")
            canvas.restoreState()

        doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
        return _file_response_cleanup(path, "application/pdf", f"action_board_{b['scope']}_{stamp}.pdf")

    raise HTTPException(status_code=400, detail="不支持的导出格式")


def export_response(db: Session, t: str, fmt: str, event_id=None, cert_no=None, user=None, board_params=None):
    fmt = (fmt or "xlsx").lower()
    if fmt == "cvs":
        fmt = "csv"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if t == "action_board":
        bp = board_params or {}
        b = action_board(db, scope=bp.get("scope") or "platform", event_id=event_id, category=bp.get("category") or "", focus=bp.get("focus") or "")
        return export_action_board(b, fmt, stamp)

    if t == "certificate":
        if cert_no:
            cert = db.query(m.Certificate).filter_by(cert_no=cert_no).first()
        else:
            cert = db.query(m.Certificate).filter_by(user_id=user.id).first() if user else None
        if not cert:
            raise HTTPException(status_code=404, detail="证书不存在")
        if not user or (cert.user_id != user.id and not has_role(user, "admin")):
            raise HTTPException(status_code=403, detail="仅证书持有人本人或平台管理员可下载该证书文件")
        owner = db.get(m.User, cert.user_id)
        headers = ["证书编号", "持证人", "证书标题", "颁发日期", "关联需求", "核验摘要", "查验码"]
        rows = [[cert.cert_no, owner.name if owner else "", cert.title, fmt_dt(cert.issued_at), cert.demand_title, cert.summary, cert.verify_code]]
    else:
        headers, rows = collect_table(db, t, event_id, user=user)

    if fmt == "csv":
        f = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
        f.write(b"\xef\xbb\xbf")
        f.close()
        with open(f.name, "w", encoding="utf-8-sig", newline="") as out:
            w = csv.writer(out)
            w.writerow(headers)
            for r in rows:
                w.writerow([safe_cell(v) for v in r])
        return _file_response_cleanup(f.name, "text/csv; charset=utf-8", f"relieflink_{t}_{stamp}.csv")

    if fmt == "xlsx":
        wb = Workbook()
        write_xlsx_sheets(wb, "物资协同主数据", headers, rows)
        if t == "report":
            ov = overview_stats(db, event_id)
            c = ov["cards"]
            summary_rows = [
                ["在履约需求数", c["active_demands"], "个"], ["累计批复需求基准量", c["required_qty"], "件"],
                ["累计到货签收", c["received_qty"], "件"], ["当前在途", c["in_transit_qty"], "件"],
                ["累计验收入库", c["inbound_qty"], "件"], [c.get("current_stock_label", "当前仓库结存"), c["current_stock"], "件"],
                ["累计终端分发签收", c["distributed_qty"], "件"], ["实物到位率", f"{c['fulfillment_rate']}%", ""],
                ["认领总人数", ov["funnel"]["total_claim_people"], "人"], ["已填运单人数", ov["funnel"]["waybill_people"], "人"],
                ["超时释放认领", c["expired_claims"], "笔"],
            ]
            write_xlsx_sheets(wb, "全链路汇总指标", ["指标", "数值", "单位/说明"], summary_rows, first=False)
            h2, r2 = collect_table(db, "logistics", event_id, user=user)
            write_xlsx_sheets(wb, "物流运单明细", h2, r2, first=False)
            if has_role(user, "warehouse", "demand", "reviewer"):
                h3, r3 = collect_table(db, "inventory", event_id, user=user)
                write_xlsx_sheets(wb, "当前库存台账", h3, r3, first=False)
                h4, r4 = collect_table(db, "inbound", event_id, user=user)
                write_xlsx_sheets(wb, "入库流水", h4, r4, first=False)
                h5, r5 = collect_table(db, "outbound", event_id, user=user)
                write_xlsx_sheets(wb, "出库分发流水", h5, r5, first=False)
        path = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx").name
        wb.save(path)
        return _file_response_cleanup(path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"relieflink_{t}_{stamp}.xlsx")

    if fmt == "pdf":
        if t == "certificate":
            return build_certificate_pdf(cert, db.get(m.User, cert.user_id), stamp)
        path = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf").name
        is_report = t == "report"
        pagesize = landscape(A4) if len(headers) > 8 or is_report else A4
        doc = SimpleDocTemplate(path, pagesize=pagesize, leftMargin=26, rightMargin=26, topMargin=36, bottomMargin=34)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("CNTitle", parent=styles["Title"], fontName=FONT_NAME, fontSize=18, leading=24, textColor=colors.HexColor("#144C48"), alignment=1)
        sub_style = ParagraphStyle("CNSub", parent=styles["Normal"], fontName=FONT_NAME, fontSize=9, leading=14, textColor=colors.HexColor("#556864"))
        body_style = ParagraphStyle("CNBody", parent=styles["Normal"], fontName=FONT_NAME, fontSize=8, leading=11)
        head_style = ParagraphStyle("CNHead", parent=body_style, textColor=colors.white, alignment=1)

        story = [
            Paragraph("驰援云桥 · " + ("救灾物资透明公示与协同报告" if is_report else f"{t} 专项报表"), title_style),
            Spacer(1, 6),
            Paragraph(f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}　|　统计口径：认领意向不计入已筹到；在途以已发运未签收计；库存以责任人确认过账为准", sub_style),
            Spacer(1, 10),
        ]
        if is_report:
            ov = overview_stats(db, event_id)
            c = ov["cards"]
            kpi_data = [
                [Paragraph("需求实物到位率", body_style), Paragraph("累计到货签收", body_style), Paragraph("当前在途中", body_style), Paragraph(_pdf_text(c.get("current_stock_label", "当前仓库结存")), body_style), Paragraph("累计终端送达", body_style)],
                [Paragraph(f"{c['fulfillment_rate']}%", title_style), Paragraph(f"{c['received_qty']}", title_style), Paragraph(f"{c['in_transit_qty']}", title_style), Paragraph(f"{c['current_stock']}", title_style), Paragraph(f"{c['distributed_qty']}", title_style)],
                [Paragraph("认领≠已捐：认领人数仅作社会响应参考", sub_style), Paragraph("以接收点完成签收为准", sub_style), Paragraph("已发运但尚未签收", sub_style), Paragraph("事件需求入库-分发口径" if event_id else "含期初储备/预占，明细见Excel", sub_style), Paragraph("需求点终端签收确认", sub_style)],
            ]
            kt = Table(kpi_data, colWidths=[(pagesize[0] - 60) / 5] * 5)
            kt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F7F5")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#CFE3DE")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCEBE7")),
                ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]))
            story += [kt, Spacer(1, 12), Paragraph("一、重点需求执行进度", sub_style), Spacer(1, 6)]
            headers = ["需求名称", "状态", "批复量", "已签收", "在途", "认领人数", "已填运单人数", "到位率"]
            compact_rows = []
            pdf_dq = db.query(m.Demand).filter(m.Demand.status.in_(PUBLIC_DEMAND_STATUSES))
            if event_id:
                pdf_dq = pdf_dq.filter(m.Demand.event_id == int(event_id))
            for d in pdf_dq.limit(18).all():
                x = demand_to_dict(db, d)
                s = x["stats"]
                compact_rows.append([x["title"], label_status(x["status"]), s["required_qty"], s["received_qty"], s["in_transit_qty"], s["total_claim_people"], s["waybill_people"], f'{s["fulfillment_rate"]}%'])
            rows = compact_rows
        data = [[Paragraph(_pdf_text(h), head_style) for h in headers]] + [[Paragraph(_pdf_text(v), body_style) for v in r] for r in rows[:120]]
        avail_w = pagesize[0] - 52
        col_w = [avail_w / len(headers)] * len(headers)
        tbl = Table(data, colWidths=col_w, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#144C48")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F9F8")]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E3E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 14))
        qr_img = io.BytesIO()
        qr = qrcode.make(f"RELIEFLINK:{t}:{stamp}:rows={len(rows)}")
        qr.save(qr_img, format="PNG")
        qr_img.seek(0)
        footer = Table([[Image(qr_img, width=62, height=62), Paragraph(f"报表校验码：RL-{stamp}-RLINK<br/>本文件由驰援云桥生成，仅用于协同与公示核对；纸质存档请由经办人、复核人签字。<br/><br/>经办人：____________　复核人：____________　日期：____________", body_style)]], colWidths=[80, avail_w - 80])
        footer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(footer)

        def on_page(canvas, doc_obj):
            canvas.saveState()
            canvas.setFont(FONT_NAME, 8)
            canvas.setFillColor(colors.HexColor("#6B7B78"))
            canvas.drawString(26, 18, "驰援云桥 · 免费救灾物资协同工具（演示数据环境）")
            canvas.drawRightString(pagesize[0] - 26, 18, f"第 {doc_obj.page} 页")
            canvas.restoreState()

        doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
        return _file_response_cleanup(path, "application/pdf", f"relieflink_{t}_{stamp}.pdf")

    raise HTTPException(status_code=400, detail="不支持的导出格式，请选择 xlsx、csv 或 pdf")

def build_certificate_pdf(cert, owner, stamp):
    path = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf").name
    page = landscape(A4)
    doc = SimpleDocTemplate(path, pagesize=page, leftMargin=52, rightMargin=52, topMargin=46, bottomMargin=40)
    title_style = ParagraphStyle("CertTitle", fontName=FONT_NAME, fontSize=28, leading=38, textColor=colors.HexColor("#123C3A"), alignment=1)
    sub_style = ParagraphStyle("CertSub", fontName=FONT_NAME, fontSize=10, leading=16, textColor=colors.HexColor("#687B82"), alignment=1)
    body_style = ParagraphStyle("CertBody", fontName=FONT_NAME, fontSize=14, leading=24, textColor=colors.HexColor("#29444D"), alignment=1)
    holder_style = ParagraphStyle("CertHolder", fontName=FONT_NAME, fontSize=20, leading=30, textColor=colors.HexColor("#176B63"), alignment=1)
    small_style = ParagraphStyle("CertSmall", fontName=FONT_NAME, fontSize=9, leading=15, textColor=colors.HexColor("#4C626A"))

    qr_buf = io.BytesIO()
    qrcode.make(f"RELIEFLINK-CERT:{cert.cert_no}:{cert.verify_code}").save(qr_buf, format="PNG")
    qr_buf.seek(0)
    summary_box = Table([[Paragraph(f"<b>{_pdf_text(cert.demand_title)}</b><br/>{_pdf_text(cert.summary)}", body_style)]], colWidths=[620])
    summary_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F6F3EB")),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#D8C7A3")),
        ("TOPPADDING", (0, 0), (-1, -1), 18), ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
    ]))
    story = [
        Spacer(1, 18),
        Paragraph("驰援云桥 · 救灾物资协同与透明履约平台", sub_style),
        Spacer(1, 22),
        Paragraph(_pdf_text(cert.title or "救灾物资捐赠荣誉证书"), title_style),
        Spacer(1, 10),
        Paragraph("CERTIFICATE OF APPRECIATION &amp; VERIFIED RELIEF", sub_style),
        Spacer(1, 22),
        Paragraph(f"致 <b>{_pdf_text(owner.name if owner else '爱心人士')}</b>", holder_style),
        Spacer(1, 10),
        Paragraph("感谢您以实际行动回应社会急需，每一份善意都经由真实运单与接收方签收抵达。", body_style),
        Spacer(1, 20),
        summary_box,
        Spacer(1, 22),
    ]
    bottom = Table([[Paragraph(f"证书编号：{_pdf_text(cert.cert_no)}<br/>查验编码：{_pdf_text(cert.verify_code)}<br/>签发日期：{fmt_dt(cert.issued_at)[:10]}", small_style), Image(qr_buf, width=72, height=72), Paragraph("驰援云桥 · 公益存证<br/>线上输入证书编号或查验编码即可核验真伪与签收摘要", small_style)]], colWidths=[260, 110, 250])
    bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "CENTER")]))
    story.append(bottom)

    def draw_frame(canvas, doc_obj):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#B58D4C"))
        canvas.setLineWidth(2.2)
        canvas.roundRect(26, 24, page[0] - 52, page[1] - 48, 16, stroke=1, fill=0)
        canvas.setStrokeColor(colors.HexColor("#D8C7A3"))
        canvas.setLineWidth(0.7)
        canvas.roundRect(34, 32, page[0] - 68, page[1] - 64, 12, stroke=1, fill=0)
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_frame, onLaterPages=draw_frame)
    return _file_response_cleanup(path, "application/pdf", f"certificate_{cert.cert_no}_{stamp}.pdf")
