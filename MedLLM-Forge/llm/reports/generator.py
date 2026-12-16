import csv
import hashlib
from html import escape
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess


def metric_rows(value, prefix="", depth=0):
    rows = []
    if not isinstance(value, dict):
        return rows
    for key, item in value.items():
        name = prefix + "." + key if prefix else key
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            rows.append((name, item))
        elif item is None:
            rows.append((name, "미측정"))
        elif isinstance(item, dict) and depth < 3:
            rows.extend(metric_rows(item, name, depth + 1))
    return rows


def sections(manifest, environment, metrics):
    status = metrics.get("status", manifest.get("status", "미실행"))
    return [
        (
            "1. 실험 목적",
            f"{manifest['operation']} 실험의 관찰값과 재현 조건을 기록한다. 실행 상태는 {status}이다.",
        ),
        (
            "2. 기술적 배경",
            "자체 Mini Transformer는 교육용 decoder 구조이다. 생성 성능과 업무 품질을 별도로 평가하며, 측정되지 않은 GPU 수치는 표시하지 않는다.",
        ),
        (
            "3. 문제 정의",
            "실행 환경이나 입력이 다른 결과를 직접 비교하면 잘못된 성능 회귀 판단을 내릴 수 있다. 동일 조건 여부와 원시 반복값을 함께 보존한다.",
        ),
        (
            "4. 실험 가설",
            "기록된 모델·입력·생성 설정에서 실행 결과와 자원 정리 동작을 재현할 수 있는지 확인한다. 관찰값을 넘어서는 품질 향상이나 속도 향상은 가정하지 않는다.",
        ),
        (
            "5. 시스템 아키텍처",
            "허용된 실험 dispatcher가 기존 모델·추론·평가 모듈을 실행하고, manifest와 metrics를 분리해 저장한다. 임의 shell 명령은 실행하지 않는다.",
        ),
        (
            "6. 실험 환경",
            f"Python {environment.get('python', '미측정')}; PyTorch {environment.get('packages', {}).get('torch') or '미설치'}; CPU threads {environment.get('hardware', {}).get('cpu_threads', '미측정')}. GPU 장치 수: {len(environment.get('hardware', {}).get('gpus', []))}. 환경변수 전체와 인증정보는 저장하지 않았다.",
        ),
        (
            "7. 모델 및 데이터셋",
            f"모델 revision: {manifest.get('model_revision') or '해당 없음 또는 미측정'}. Tokenizer: {manifest.get('tokenizer_revision') or '해당 없음'}. 데이터 식별값: {manifest.get('dataset_hash', '미측정')}. 식별 방식: {manifest.get('dataset_hash_kind', '미측정')}.",
        ),
        (
            "8. 실험 방법",
            "설정은 config.yaml, 반복 결과는 metrics.json과 results.csv에 보존한다. warmup 여부와 반복 횟수는 원시 지표를 따른다. 실험 비교 시 source·hardware·모델·입력·생성 설정·표본 수를 확인한다.",
        ),
        (
            "9. 정량적 결과",
            "아래 표는 저장된 실험 데이터의 숫자만 사용한다. null은 미측정이며 0으로 바꾸지 않는다. 지연시간은 s, 메모리는 bytes 등 원래 metric 이름의 단위를 따른다.",
        ),
        (
            "10. 그래프",
            "저장된 반복 지연 또는 압축 결과가 있을 때만 도표를 생성한다. 데이터가 없거나 자원 보호로 중단된 실행에는 가상의 곡선을 그리지 않는다.",
        ),
        (
            "11. 오류 사례",
            str(
                metrics.get("reason")
                or metrics.get("error_type")
                or "최상위 실행 오류가 기록되지 않았다. 개별 trial의 BLOCKED·SKIPPED·FAILED 상태는 metrics.json에서 확인한다."
            ),
        ),
        (
            "12. 개선 과정",
            "이 보고서는 저장된 실행 결과를 정리한다. 별도의 before/after 실험이 없으면 개선 효과를 결론 내리지 않는다.",
        ),
        (
            "13. 한계점",
            "소형 합성 데이터 실험은 의료·규제 업무 정확도를 입증하지 않는다. CPU RSS는 모델 단독 peak 메모리가 아니다. GPU·외부 백엔드의 미실행 항목은 검증 완료로 처리하지 않는다.",
        ),
        (
            "14. 재현 방법",
            f"실험 ID: {manifest['experiment_id']}. Git commit: {manifest.get('git_commit') or '미기록'}. Source SHA256: {manifest.get('source_tree_sha256', '미기록')}. medllm experiment reproduce manifest.json을 해당 실험 폴더에서 실행한다. 환경이 다르면 직접 회귀 판정에서 제외한다.",
        ),
        (
            "15. 결론",
            f"이번 실행의 관찰 상태는 {status}이다. 보고서는 실제 저장값과 지원 범위를 기록하며, 자동 운영 배포를 수행하지 않는다.",
        ),
    ]


def chart_series(metrics):
    rows = metrics.get("results", [])
    if rows and all("ratio" in row and "disk_bytes" in row for row in rows):
        return (
            [(row["ratio"] * 100, row["disk_bytes"] / 1024) for row in rows],
            "Pruning ratio (%)",
            "Stored weights (KiB)",
        )
    samples = metrics.get("samples", [])
    latency = []
    for row in samples:
        value = row.get("latency_s")
        if isinstance(value, list):
            latency.extend(value)
        elif isinstance(value, (int, float)):
            latency.append(value)
    return (
        ([(i + 1, value * 1000) for i, value in enumerate(latency)], "Observed request", "Latency (ms)")
        if latency
        else ([], "", "")
    )


def make_chart(metrics, directory):
    points, x_label, y_label = chart_series(metrics)
    if not points or importlib.util.find_spec("reportlab") is None:
        return None
    from reportlab.graphics.shapes import Drawing, String
    from reportlab.graphics.charts.lineplots import LinePlot
    from reportlab.graphics import renderSVG, renderPDF
    from reportlab.lib.colors import HexColor

    drawing = Drawing(460, 205)
    plot = LinePlot()
    plot.x, plot.y, plot.width, plot.height = 55, 40, 380, 135
    plot.data = [points]
    plot.lines[0].strokeColor = HexColor("#334e68")
    plot.lines[0].strokeWidth = 1.5
    plot.xValueAxis.valueMin = 0
    plot.yValueAxis.valueMin = 0
    drawing.add(plot)
    drawing.add(String(170, 10, x_label, fontName="Helvetica", fontSize=9))
    drawing.add(String(55, 190, y_label, fontName="Helvetica", fontSize=10))
    renderSVG.drawToFile(drawing, str(directory / "observed-metrics.svg"))
    renderPDF.drawToFile(drawing, str(directory / "observed-metrics.pdf"))
    executable = shutil.which("pdftoppm")
    if executable:
        subprocess.run(
            [
                executable,
                "-png",
                "-singlefile",
                "-r",
                "120",
                str(directory / "observed-metrics.pdf"),
                str(directory / "observed-metrics"),
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
    return drawing


def export_docx(path, content, rows, chart_png=None):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml.ns import qn

    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Caption"):
        style = document.styles[name]
        style.font.name = "Times New Roman"
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "맑은 고딕")
        style.font.size = Pt(12 if name == "Normal" else 18 if name == "Title" else 15)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.1
        style.paragraph_format.space_before = Pt(12 if name.startswith("Heading") else 0)
        style.paragraph_format.keep_with_next = name.startswith("Heading")
    for border in document.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")
    document.add_heading("MedLLM-Forge 실험 기술보고서", 0)
    for heading, text in content:
        document.add_heading(heading, 1)
        document.add_paragraph(text)
        if heading.startswith("9.") and rows:
            table = document.add_table(rows=1, cols=2)
            table.style = "Table Grid"
            table.rows[0].cells[0].text, table.rows[0].cells[1].text = "측정 항목", "관찰값"
            for name, value in rows[:24]:
                cells = table.add_row().cells
                cells[0].text = name
                cells[1].text = f"{value:.6g}" if isinstance(value, float) else str(value)
        if heading.startswith("10.") and chart_png and chart_png.exists():
            document.add_picture(str(chart_png), width=Inches(6.2))
        elif heading.startswith("10.") and chart_png and chart_png.with_suffix(".svg").exists():
            document.add_paragraph("실측 도표는 동봉된 observed-metrics.svg와 observed-metrics.pdf에서 확인할 수 있다.")
    document.core_properties.author = "MedLLM-Forge"
    document.core_properties.title = "MedLLM-Forge 실험 기술보고서"
    document.save(path)


def export_pdf(path, content, rows, drawing=None, font_path=None):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors

    candidates = (
        [Path(font_path)]
        if font_path
        else [Path("C:/Windows/Fonts/malgun.ttf"), Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf")]
    )
    font = next((candidate for candidate in candidates if candidate.is_file()), None)
    if font is None:
        raise RuntimeError("Install/configure a Korean TrueType font for PDF export")
    pdfmetrics.registerFont(TTFont("ForgeKorean", str(font)))
    body = ParagraphStyle(
        "ForgeBody",
        fontName="ForgeKorean",
        fontSize=10,
        leading=15,
        spaceAfter=7,
        alignment=TA_LEFT,
        wordWrap="CJK",
    )
    heading = ParagraphStyle(
        "ForgeHeading", parent=body, fontSize=13, leading=19, spaceBefore=12, spaceAfter=5, keepWithNext=True
    )
    title = ParagraphStyle("ForgeTitle", parent=heading, fontSize=18, leading=25, spaceAfter=15)
    flow = [Paragraph("MedLLM-Forge 실험 기술보고서", title)]
    for name, text in content:
        flow.extend([Paragraph(escape(name), heading), Paragraph(escape(text), body)])
        if name.startswith("9.") and rows:
            table_data = [[Paragraph("측정 항목", body), Paragraph("관찰값", body)]]
            for metric, value in rows[:24]:
                formatted = f"{value:.6g}" if isinstance(value, float) else str(value)
                table_data.append([Paragraph(escape(metric), body), Paragraph(escape(formatted), body)])
            table = Table(table_data, colWidths=[310, 130], repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9d9d9")),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            flow.extend([table, Spacer(1, 10)])
        if name.startswith("10.") and drawing is not None:
            flow.append(drawing)

    def footer(canvas, doc):
        canvas.setFont("ForgeKorean", 8)
        canvas.drawRightString(540, 36, str(doc.page))

    SimpleDocTemplate(
        str(path),
        pagesize=(612, 792),
        leftMargin=72,
        rightMargin=72,
        topMargin=54,
        bottomMargin=54,
        title="MedLLM-Forge 실험 기술보고서",
        author="MedLLM-Forge",
    ).build(flow, onFirstPage=footer, onLaterPages=footer)


def generate_report(experiment_directory, format="markdown", output_directory=None, font_path=None):
    if format not in {"markdown", "json", "csv", "pdf", "docx"}:
        raise ValueError("Supported report formats: markdown/json/csv/pdf/docx")
    source = Path(experiment_directory)
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    environment = json.loads((source / "environment.json").read_text(encoding="utf-8"))
    metrics = json.loads((source / "metrics.json").read_text(encoding="utf-8"))
    output = Path(output_directory) if output_directory else source / "reports"
    provenance = {"experiment_id": manifest["experiment_id"],
                  "metrics_sha256": hashlib.sha256((source / "metrics.json").read_bytes()).hexdigest()}
    if output.exists() and any(output.iterdir()):
        recorded = output / "report-provenance.json"
        if not recorded.is_file() or json.loads(recorded.read_text(encoding="utf-8")) != provenance:
            raise ValueError("Use a new report directory; existing files belong to different or unverified data")
    output.mkdir(parents=True, exist_ok=True)
    (output / "report-provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    content, rows = sections(manifest, environment, metrics), metric_rows(metrics)
    drawing = make_chart(metrics, output)
    suffix = "md" if format == "markdown" else format
    path = output / ("technical-report." + suffix)
    if format == "markdown":
        text = "# MedLLM-Forge 실험 기술보고서\n\n"
        for heading, paragraph in content:
            text += "## " + heading + "\n\n" + paragraph + "\n\n"
            if heading.startswith("9.") and rows:
                text += (
                    "| 측정 항목 | 관찰값 |\n|---|---:|\n"
                    + "".join(f"| {name} | {value} |\n" for name, value in rows[:24])
                    + "\n"
                )
            if heading.startswith("10.") and drawing is not None:
                text += "![실측 결과](observed-metrics.svg)\n\n"
        path.write_text(text, encoding="utf-8")
    elif format == "json":
        path.write_text(
            json.dumps(
                {"manifest": manifest, "sections": content, "metrics": metrics}, indent=2, ensure_ascii=False
            ),
            encoding="utf-8",
        )
    elif format == "csv":
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(["metric", "value"])
            writer.writerows(rows)
    elif format == "docx":
        export_docx(path, content, rows, output / "observed-metrics.png")
    else:
        export_pdf(path, content, rows, drawing, font_path)
    return {
        "status": "VERIFIED",
        "format": format,
        "path": str(path),
        "experiment_id": manifest["experiment_id"],
        "measured_metrics_only": True,
        "render_review": "required before delivering PDF/DOCX to a reader"
        if format in {"pdf", "docx"}
        else "not applicable",
    }
