"""Print checked BBS centrelines as native Excel XY charts."""
import math
from textwrap import wrap

from examples.trades.export_xlsx import _cell


_VIEW_WIDTH, _VIEW_HEIGHT = 480, 240
_FONT = "Arial"
_TEAL = "116963"
_SHEET = "Sơ đồ thanh"


def _arc(start, end, radius, large, sweep):
    """Sample an unrotated circular SVG arc in SVG coordinates."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    chord = math.hypot(dx, dy)
    if not chord or not radius:
        return [end]
    ux, uy = dx / chord, dy / chord
    mid_x, mid_y = start[0] + dx / 2, start[1] + dy / 2
    # SVG increases a rounded-down radius to half of the chord.
    radius = max(radius, chord / 2)
    half_angle = math.asin((chord / 2) / radius)
    if large:
        half_angle = math.pi - half_angle
    steps = 2 * math.ceil(math.degrees(half_angle) / 5)
    sign = -1 if sweep else 1
    points = []
    for i in range(1, steps):
        angle = half_angle * (2 * i / steps - 1)
        along = radius * math.sin(angle)
        # Equivalent to cos(angle) - cos(half_angle), without cancellation
        # when the checked arc is shallow and the radius is large.
        normal = (sign * 2 * (radius * math.sin((half_angle + angle) / 2))
                  * math.sin((half_angle - angle) / 2))
        points.append((mid_x + ux * along - uy * normal, mid_y + uy * along + ux * normal))
    return [*points, end]


def _paths(path):
    """Read the space-separated, absolute path emitted by bbs_profile.project."""
    tokens = iter(path.split())
    paths = []
    for command in tokens:
        if command not in ("M", "L", "A") or (command != "M" and not paths):
            raise ValueError("BBS_DIAGRAM_PATH")
        args = [next(tokens, "") for _ in range(7 if command == "A" else 2)]
        end = tuple(map(float, args[-2:]))
        if not all(math.isfinite(value) for value in end):
            raise ValueError("BBS_DIAGRAM_PATH")
        if command == "M":
            paths.append([end])
        elif command == "L":
            paths[-1].append(end)
        else:
            rx, ry, rotation = map(float, args[:3])
            large, sweep = args[3:5]
            if (not math.isfinite(rx) or rx < 0 or rx != ry or rotation != 0
                    or large not in ("0", "1") or sweep not in ("0", "1")):
                raise ValueError("BBS_DIAGRAM_ARC")
            paths[-1].extend(_arc(paths[-1][-1], end, rx, large == "1", sweep == "1"))
    if not paths or any(len(points) < 2 for points in paths):
        raise ValueError("BBS_DIAGRAM_PATH")
    return paths


def _series(points):
    from openpyxl.chart.data_source import AxDataSource, NumData, NumDataSource, NumVal
    from openpyxl.chart.series import XYSeries

    def numbers(values):
        data = [NumVal(idx=i, v=value) for i, value in enumerate(values)]
        return NumData(ptCount=len(data), pt=data)

    x, y = zip(*points)
    # Literal points keep the chart self-contained. Excel's Y axis runs up.
    series = XYSeries(xVal=AxDataSource(numLit=numbers(x)),
                      yVal=NumDataSource(numLit=numbers(_VIEW_HEIGHT - v for v in y)),
                      smooth=False)
    series.marker.symbol = "none"
    return series


def _chart(diagram):
    from openpyxl.chart import ScatterChart
    from openpyxl.chart.label import DataLabelList
    from openpyxl.chart.layout import Layout, ManualLayout
    from openpyxl.chart.series import SeriesLabel
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.chart.text import RichText
    from openpyxl.drawing.text import CharacterProperties, Font, Paragraph, ParagraphProperties

    chart = ScatterChart(scatterStyle="line")
    chart.width, chart.height = 12.7, 6.35
    chart.legend = None
    chart.layout = Layout(manualLayout=ManualLayout(layoutTarget="inner", xMode="edge", yMode="edge",
                                                    x=.02, y=.02, w=.96, h=.96))
    chart.graphical_properties = GraphicalProperties(noFill=True)
    chart.graphical_properties.line.noFill = True
    for axis, limit, position in ((chart.x_axis, _VIEW_WIDTH, "b"), (chart.y_axis, _VIEW_HEIGHT, "l")):
        axis.axPos = position
        axis.delete = True
        axis.majorGridlines = axis.minorGridlines = None
        axis.majorTickMark = axis.minorTickMark = axis.tickLblPos = "none"
        axis.scaling.min, axis.scaling.max = 0, limit

    for points in _paths(diagram["path"]):
        line = _series(points)
        line.graphicalProperties.line.solidFill = _TEAL
        line.graphicalProperties.line.width = 25400  # 2 points in EMU.
        chart.series.append(line)

    font = CharacterProperties(latin=Font(typeface=_FONT), sz=900, solidFill="1A3846")
    for item in diagram["labels"]:
        label = _series([(item["x"], item["y"])])
        label.graphicalProperties.line.noFill = True
        label.title = SeriesLabel(v=item["text"])
        label.dLbls = DataLabelList(dLblPos="ctr", showSerName=True, showVal=False,
                                    showCatName=False, showLegendKey=False,
                                    txPr=RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=font))]))
        chart.series.append(label)
    return chart


def append_diagrams(book, result, diagrams):
    """Add a printable centreline diagram and its checked dimensions for each Mark."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.page import PageMargins
    from openpyxl.worksheet.pagebreak import Break

    rows = result["rows"]
    marks = {row["mark"] for row in rows}
    if not rows or len(marks) != len(rows) or marks != diagrams.keys():
        raise ValueError("BBS_DIAGRAM_MARK")
    # Prepare the charts before adding the sheet so a bad path cannot leave a partial tab.
    charts = [_chart(diagrams[row["mark"]]) for row in rows]
    sheet = book.create_sheet(_SHEET)
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "B5"
    for col, width in (("A", 2), ("B", 71), ("C", 3), ("D", 65), ("E", 2)):
        sheet.column_dimensions[col].width = width

    def write(row, col, value, *, bold=False, size=10, color="1A3846", fill=None):
        cell = _cell(sheet, row, col, value)
        cell.font = Font(name=_FONT, size=size, color=color, bold=bold)
        cell.alignment = Alignment(vertical="top", wrap_text=True, indent=1)
        if fill:
            cell.fill = PatternFill("solid", fgColor=fill)

    for index, title, height in (
        (1, "Sơ đồ cốt thép theo Mark", 27),
        (2, f"Tài liệu {result['document']} · Lần sửa {result['revision']} · Bản rà soát", 19),
        (3, "L là chiều dài đoạn thẳng (mm), A là góc uốn (°), R là bán kính tim (mm). "
            "Mỗi sơ đồ co theo kích thước của thanh.", 22),
    ):
        sheet.merge_cells(start_row=index, start_column=2, end_row=index, end_column=4)
        write(index, 2, title, bold=index == 1, size=16 if index == 1 else 10)
        sheet.row_dimensions[index].height = height
    sheet.row_dimensions[4].height = 8
    header_height = 76

    top, page_height = 5, header_height
    for row, chart in zip(rows, charts, strict=True):
        profile_height = min(409, max(118, 12 + 14 * len(wrap(row["profile"], width=58))))
        block_height = 25 + 50 + 18 + profile_height + 11
        if top > 5 and page_height + block_height > 525:
            sheet.row_breaks.append(Break(id=top - 1))
            page_height = header_height
        sheet.merge_cells(start_row=top, start_column=2, end_row=top, end_column=4)
        write(top, 2, f"Mark {row['mark']}   ·   Mã hình {row['shape']}   ·   Ø {row['diameter_mm']} mm",
              bold=True, size=12, color="FFFFFF", fill=_TEAL)
        write(top + 1, 4, f"Khai triển mỗi thanh  {row['unit_mm']} mm\n"
              f"Cắt mỗi thanh  {row['cut_mm']} mm\nSố lượng  {row['quantity']} thanh")
        write(top + 2, 4, "Kích thước theo đường tim", bold=True, color=_TEAL)
        write(top + 3, 4, row["profile"])
        for i, height in enumerate((25, 50, 18, profile_height, 11), top):
            sheet.row_dimensions[i].height = height
        sheet.add_chart(chart, f"B{top + 1}")
        top += 5
        page_height += block_height

    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.scale = 95
    sheet.page_margins = PageMargins(left=.3, right=.3, top=.35, bottom=.35, header=.15, footer=.15)
    sheet.print_title_rows = "1:4"
    sheet.print_area = f"A1:E{top - 1}"
