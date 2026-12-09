"""Motor multi-reporte empresarial en PDF (ReportLab) y CSV para UNIFRANZ Observabilidad TI."""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ReportType = Literal["executive_sla", "incidents", "capacity_health"]

REPORT_TITLES: dict[str, str] = {
    "executive_sla": "Reporte Ejecutivo de Disponibilidad y SLA",
    "incidents": "Reporte Operativo de Incidentes, MTTR y Causa Raíz",
    "capacity_health": "Reporte de Salud de Infraestructura, Latencias y Seguridad SSL",
}

SEVERITY_LABELS = {
    0: "No clasificada",
    1: "Información",
    2: "Advertencia",
    3: "Promedio",
    4: "Alta",
    5: "Desastre",
}

LOGO_PATH = Path(__file__).resolve().parents[1] / "assets" / "unifranz-logo.png"

BLACK = colors.HexColor("#111111")
ORANGE = colors.HexColor("#F37021")
SLATE = colors.HexColor("#3F3F46")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")


def format_seconds(seconds: int) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {mins}m"
    if hours > 0:
        return f"{hours}h {mins}m {secs}s"
    if mins > 0:
        return f"{mins}m {secs}s"
    return f"{secs}s"


def _std_table_style(right_cols: tuple[int, ...] = ()) -> TableStyle:
    cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), BLACK),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("LINEBELOW", (0, 0), (-1, 0), 2, ORANGE),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    for col in right_cols:
        cmds.append(("ALIGN", (col, 1), (col, -1), "RIGHT"))
    return TableStyle(cmds)


def _draw_footer(canvas: Any, doc: Any) -> None:
    canvas.saveState()
    canvas.setStrokeColor(ORANGE)
    canvas.setLineWidth(1)
    canvas.line(doc.leftMargin, 1.15 * cm, doc.pagesize[0] - doc.rightMargin, 1.15 * cm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(SLATE)
    canvas.drawString(
        doc.leftMargin,
        0.75 * cm,
        "UNIFRANZ TI · Plataforma de Monitoreo y Observabilidad · Basado en Zabbix 7.0 LTS + TimescaleDB",
    )
    canvas.drawRightString(
        doc.pagesize[0] - doc.rightMargin,
        0.75 * cm,
        f"Página {canvas.getPageNumber()}",
    )
    canvas.restoreState()


def build_report_csv(
    data: dict[str, Any],
    report_type: ReportType = "executive_sla",
) -> bytes:
    """Genera exportacion CSV UTF-8 con BOM segun el tipo de reporte seleccionado."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    if report_type == "incidents":
        writer.writerow(
            [
                "ID Evento",
                "Incidente",
                "Severidad",
                "Host",
                "Sede",
                "Area",
                "Servicio",
                "Inicio",
                "Recuperacion",
                "Duracion",
                "Estado",
            ]
        )
        for row in data.get("incidents_history", []):
            writer.writerow(
                [
                    row.get("event_id", ""),
                    row.get("name", ""),
                    SEVERITY_LABELS.get(int(row.get("severity", 0)), "Desconocida"),
                    row.get("host", ""),
                    row.get("sede", ""),
                    row.get("area", ""),
                    row.get("servicio", ""),
                    row.get("started_at", ""),
                    row.get("recovered_at", ""),
                    format_seconds(int(row.get("duration_seconds", 0))),
                    row.get("status", ""),
                ]
            )
    elif report_type == "capacity_health":
        writer.writerow(["Categoria", "Host / Sitio", "Sede / Emisor", "Metrica / Detalle", "Valor / Expiracion"])
        cap = data.get("capacity", {})
        for h in cap.get("hosts", []):
            writer.writerow(
                [
                    "Capacidad Host",
                    h.get("host", ""),
                    h.get("sede", ""),
                    "CPU / RAM / Disco (%)",
                    f"CPU={h.get('cpu_pct')}% | RAM={h.get('mem_pct')}% | Disco={h.get('disk_pct')}%",
                ]
            )
        for lat in cap.get("latencies", []):
            writer.writerow(
                [
                    "Latencia Web/DNS/ISP",
                    lat.get("host", ""),
                    lat.get("sede", ""),
                    lat.get("check", ""),
                    f"{lat.get('latency_ms')} ms",
                ]
            )
        for cert in cap.get("ssl_certs", []):
            writer.writerow(
                [
                    "Certificado SSL/TLS",
                    cert.get("subject", ""),
                    cert.get("issuer", ""),
                    cert.get("validation", ""),
                    f"{cert.get('expires_at')} ({cert.get('days_left')} dias)",
                ]
            )
    else:
        writer.writerow(
            [
                "Institucion",
                "Acuerdo SLA",
                "Periodo",
                "Servicio",
                "Estado Actual",
                "Disponibilidad SLI (%)",
                "Objetivo SLO (%)",
                "Incidentes en Periodo",
                "Uptime",
                "Downtime",
                "Error Budget Restante",
                "Cumplimiento",
            ]
        )
        sla_name = data.get("sla_name", "SLA UNIFRANZ")
        period_label = data.get("period_label", data.get("period", "30d"))
        for svc in data.get("services", []):
            sli = float(svc.get("sli_percent", 100.0))
            slo = float(svc.get("slo_target", 99.5))
            compliance = "CUMPLE" if sli >= slo else "BAJO OBJETIVO"
            writer.writerow(
                [
                    "UNIFRANZ",
                    sla_name,
                    period_label,
                    svc.get("name", ""),
                    svc.get("status", ""),
                    f"{sli:.3f}",
                    f"{slo:.2f}",
                    int(svc.get("outage_count", 0)),
                    format_seconds(int(svc.get("uptime_seconds", 0))),
                    format_seconds(int(svc.get("downtime_seconds", 0))),
                    format_seconds(int(svc.get("error_budget_seconds", 0))),
                    compliance,
                ]
            )

    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def build_report_pdf(
    data: dict[str, Any],
    report_type: ReportType = "executive_sla",
    tz_name: str = "America/La_Paz",
) -> bytes:
    """Genera PDF corporativo UNIFRANZ para cualquiera de los 3 reportes empresariales."""
    buf = io.BytesIO()
    title_text = REPORT_TITLES.get(report_type, REPORT_TITLES["executive_sla"])
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.3 * cm,
        bottomMargin=1.7 * cm,
        title=f"{title_text} - UNIFRANZ TI",
    )

    styles = getSampleStyleSheet()
    h1_style = ParagraphStyle(
        "UnifranzH1",
        parent=styles["Heading1"],
        fontSize=14.5,
        leading=18,
        textColor=BLACK,
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "UnifranzSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=ORANGE,
        fontName="Helvetica-Bold",
        spaceAfter=2,
    )
    sec_style = ParagraphStyle(
        "UnifranzSec",
        parent=styles["Heading2"],
        fontSize=10.5,
        textColor=BLACK,
        fontName="Helvetica-Bold",
        spaceBefore=8,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "UnifranzMeta",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=SLATE,
        spaceAfter=10,
    )
    cell_style = ParagraphStyle(
        "UnifranzCell",
        parent=styles["Normal"],
        fontSize=7.8,
        leading=10,
        textColor=BLACK,
    )

    generated_at = datetime.now(ZoneInfo(tz_name)).strftime("%Y-%m-%d %H:%M:%S %Z")
    period_label = data.get("period_label", "Últimos 30 días")
    filters = data.get("filters", {})
    sede_f = filters.get("sede", "all").upper()
    area_f = filters.get("area", "all").upper()

    # Encabezado con Logo institucional UNIFRANZ si existe
    title_block = [
        Paragraph("OBSERVABILIDAD TI · UNIVERSIDAD PRIVADA FRANZ TAMAYO", sub_style),
        Paragraph(title_text, h1_style),
        Paragraph(
            f"<b>Ventana:</b> {period_label} &nbsp;|&nbsp; "
            f"<b>Filtros:</b> Sede={sede_f}, Área={area_f} &nbsp;|&nbsp; "
            f"<b>Generado:</b> {generated_at}",
            meta_style,
        ),
    ]
    if LOGO_PATH.exists():
        logo = RLImage(str(LOGO_PATH), width=3.5 * cm, height=1.5 * cm, kind="proportional")
        header_tbl = Table([[title_block, logo]], colWidths=[14.5 * cm, 4.0 * cm])
        header_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                    ("LINEBELOW", (0, 0), (-1, 0), 2, ORANGE),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements: list[Any] = [header_tbl, Spacer(1, 10)]
    else:
        elements = [*title_block, Spacer(1, 6)]

    kpis = data.get("kpis", {})
    services = data.get("services", [])
    avg_sli = (
        sum(float(s.get("sli_percent", 100.0)) for s in services) / len(services)
        if services
        else 100.0
    )

    # Cuadro KPI Ejecutivo transversal
    kpi_rows = [
        ["Disponibilidad Prom.", "Incidentes (Periodo)", "Resueltos / Activos", "MTTR Promedio", "MTBF Estimado"],
        [
            f"{avg_sli:.3f}%",
            str(kpis.get("total_incidents", 0)),
            f"{kpis.get('resolved_incidents', 0)} / {kpis.get('open_incidents', 0)}",
            format_seconds(int(kpis.get("mttr_seconds", 0))),
            format_seconds(int(kpis.get("mtbf_seconds", 0))),
        ],
    ]
    kpi_tbl = Table(kpi_rows, colWidths=[3.7 * cm] * 5)
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), SLATE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7.8),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 11),
                ("TEXTCOLOR", (0, 1), (-1, 1), BLACK),
                ("LINEABOVE", (0, 0), (-1, 0), 2, BLACK),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.extend([kpi_tbl, Spacer(1, 10)])

    if report_type == "executive_sla":
        elements.append(Paragraph("1. Cumplimiento SLA y Presupuesto de Error por Servicio", sec_style))
        rows: list[list[Any]] = [
            ["Servicio Académico", "Estado", "SLI Real", "SLO", "Incidentes", "Downtime", "Resultado"]
        ]
        state_map = {"operational": "Operativo", "degraded": "Degradado", "major_outage": "Interrupción"}
        for svc in services:
            sli = float(svc.get("sli_percent", 100.0))
            slo = float(svc.get("slo_target", 99.5))
            rows.append(
                [
                    Paragraph(str(svc.get("name", "")), cell_style),
                    state_map.get(svc.get("status", ""), svc.get("status", "")),
                    f"{sli:.3f}%",
                    f"{slo:.2f}%",
                    str(int(svc.get("outage_count", 0))),
                    format_seconds(int(svc.get("downtime_seconds", 0))),
                    "CUMPLE" if sli >= slo else "BAJO OBJETIVO",
                ]
            )
        tbl = Table(rows, repeatRows=1, colWidths=[5.4 * cm, 2.2 * cm, 2.0 * cm, 1.7 * cm, 1.9 * cm, 2.3 * cm, 3.0 * cm])
        tbl.setStyle(_std_table_style(right_cols=(2, 3, 4)))
        elements.append(tbl)

        # Resumen rapido de distribucion por sede/area
        br = data.get("breakdowns", {})
        sede_str = ", ".join(f"{k.upper()}: {v}" for k, v in br.get("by_sede", [])) or "Sin eventos"
        area_str = ", ".join(f"{k.title()}: {v}" for k, v in br.get("by_area", [])) or "Sin eventos"
        elements.extend(
            [
                Spacer(1, 10),
                Paragraph("2. Distribución Territorial y Operativa", sec_style),
                Paragraph(f"<b>Por Sede:</b> {sede_str}<br/><b>Por Área:</b> {area_str}", meta_style),
            ]
        )

    elif report_type == "incidents":
        br = data.get("breakdowns", {})
        elements.append(Paragraph("1. Equipos con Mayor Recurrencia (Top Offenders) y Distribución", sec_style))
        top_rows: list[list[Any]] = [["Host / Nodo", "Eventos", "Distribución por Área", "Distribución por Sede"]]
        offenders = br.get("top_offenders", [])
        areas_txt = ", ".join(f"{k}: {v}" for k, v in br.get("by_area", [])) or "-"
        sedes_txt = ", ".join(f"{k.upper()}: {v}" for k, v in br.get("by_sede", [])) or "-"
        if offenders:
            for idx, (hname, cnt) in enumerate(offenders[:6]):
                top_rows.append(
                    [
                        Paragraph(hname, cell_style),
                        str(cnt),
                        Paragraph(areas_txt if idx == 0 else "", cell_style),
                        Paragraph(sedes_txt if idx == 0 else "", cell_style),
                    ]
                )
        else:
            top_rows.append(["Sin incidentes en el periodo", "0", areas_txt, sedes_txt])
        top_tbl = Table(top_rows, repeatRows=1, colWidths=[5.5 * cm, 2.0 * cm, 5.5 * cm, 5.5 * cm])
        top_tbl.setStyle(_std_table_style(right_cols=(1,)))
        elements.extend([top_tbl, Spacer(1, 10)])

        elements.append(Paragraph("2. Bitácora Cronológica de Incidentes (Últimos 25)", sec_style))
        inc_rows: list[list[Any]] = [["Inicio", "Host", "Incidente", "Sede/Área", "Duración", "Estado"]]
        history = data.get("incidents_history", [])[:25]
        if history:
            for item in history:
                inc_rows.append(
                    [
                        item.get("started_at", "")[:16],
                        Paragraph(str(item.get("host", "")), cell_style),
                        Paragraph(str(item.get("name", "")), cell_style),
                        f"{item.get('sede', '').upper()}/{item.get('area', '')}",
                        format_seconds(int(item.get("duration_seconds", 0))),
                        item.get("status", ""),
                    ]
                )
        else:
            inc_rows.append(["-", "-", "No se registraron incidentes en la ventana seleccionada", "-", "-", "OK"])
        inc_tbl = Table(inc_rows, repeatRows=1, colWidths=[2.7 * cm, 3.3 * cm, 6.2 * cm, 2.5 * cm, 2.0 * cm, 1.8 * cm])
        inc_tbl.setStyle(_std_table_style())
        elements.append(inc_tbl)

    else:  # capacity_health
        cap = data.get("capacity", {})
        elements.append(Paragraph("1. Salud de Recursos por Servidor / VM", sec_style))
        host_rows: list[list[Any]] = [["Servidor / Host", "Sede", "CPU (%)", "Memoria RAM (%)", "Disco Raíz (%)"]]
        for h in cap.get("hosts", []):
            host_rows.append(
                [
                    Paragraph(str(h.get("host", "")), cell_style),
                    str(h.get("sede", "")).upper(),
                    f"{h['cpu_pct']}%" if h.get("cpu_pct") is not None else "-",
                    f"{h['mem_pct']}%" if h.get("mem_pct") is not None else "-",
                    f"{h['disk_pct']}%" if h.get("disk_pct") is not None else "-",
                ]
            )
        if len(host_rows) == 1:
            host_rows.append(["Sin métricas de agente en el filtro actual", "-", "-", "-", "-"])
        h_tbl = Table(host_rows, repeatRows=1, colWidths=[7.5 * cm, 2.5 * cm, 2.8 * cm, 2.8 * cm, 2.9 * cm])
        h_tbl.setStyle(_std_table_style(right_cols=(2, 3, 4)))
        elements.extend([h_tbl, Spacer(1, 10)])

        elements.append(Paragraph("2. Latencias Web, DNS y Enlace ISP", sec_style))
        lat_rows: list[list[Any]] = [["Plataforma / Nodo", "Sensor / Verificación", "Sede", "Latencia Actual"]]
        for lat in cap.get("latencies", []):
            lat_rows.append(
                [
                    Paragraph(str(lat.get("host", "")), cell_style),
                    Paragraph(str(lat.get("check", "")), cell_style),
                    str(lat.get("sede", "")).upper(),
                    f"{lat.get('latency_ms')} ms",
                ]
            )
        if len(lat_rows) == 1:
            lat_rows.append(["Sin mediciones de latencia", "-", "-", "-"])
        l_tbl = Table(lat_rows, repeatRows=1, colWidths=[5.5 * cm, 7.5 * cm, 2.5 * cm, 3.0 * cm])
        l_tbl.setStyle(_std_table_style(right_cols=(3,)))
        elements.extend([l_tbl, Spacer(1, 10)])

        elements.append(Paragraph("3. Seguridad y Vigencia de Certificados SSL/TLS", sec_style))
        ssl_rows: list[list[Any]] = [["Dominio (Subject)", "Emisor (CA)", "Validación", "Expira", "Días Restantes"]]
        for cert in cap.get("ssl_certs", []):
            ssl_rows.append(
                [
                    Paragraph(str(cert.get("subject", "")), cell_style),
                    Paragraph(str(cert.get("issuer", "")), cell_style),
                    str(cert.get("validation", "-")),
                    str(cert.get("expires_at", "-")),
                    str(cert.get("days_left")) if cert.get("days_left") is not None else "-",
                ]
            )
        if len(ssl_rows) == 1:
            ssl_rows.append(["Certificado pendiente de primera recolección (ciclo 15m)", "-", "-", "-", "-"])
        s_tbl = Table(ssl_rows, repeatRows=1, colWidths=[4.2 * cm, 5.5 * cm, 3.8 * cm, 2.5 * cm, 2.5 * cm])
        s_tbl.setStyle(_std_table_style(right_cols=(4,)))
        elements.append(s_tbl)

    doc.build(elements, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()


# Compatibilidad con firmas previas usadas en tests unitarios
def build_sla_csv(snapshot: dict[str, Any]) -> bytes:
    return build_report_csv(snapshot, report_type="executive_sla")


def build_sla_pdf(snapshot: dict[str, Any], tz_name: str = "America/La_Paz") -> bytes:
    return build_report_pdf(snapshot, report_type="executive_sla", tz_name=tz_name)
