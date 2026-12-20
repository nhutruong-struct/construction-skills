"""Draw the synthetic shop drawing in memory. No desktop CAD dependency."""
from io import StringIO
from threading import Lock

from servers.cad_shopdrawing import run


_export_lock = Lock()


def _detail(model, detail, scale):
    from ezdxf.enums import TextEntityAlignment

    def xy(point):
        # The planner centers each detail to half a micrometre and returns
        # paper coordinates rounded to six decimal places. Restore that grid.
        return tuple(round(point[k] * scale * 2, 3) / 2 for k in ("x", "y"))

    for line in detail["lines"]:
        entity = model.add_line(xy(line["start"]), xy(line["end"]),
                                dxfattribs={"layer": "CS-" + line["kind"].upper()})
        entity.set_xdata("CS_DEMO", [(1000, detail["code"]), (1000, line["id"])])

    for chain in detail["chains"]:
        # With a single span its overall dimension occupies the same band.
        dimensions = list(chain["parts"])
        if len(dimensions) > 1:
            dimensions.append(chain["overall"])
        for dim in dimensions:
            model.add_linear_dim(
                base=xy(dim["base"]), p1=xy(dim["p1"]), p2=xy(dim["p2"]),
                angle=90 if chain["axis"] == "Y" else 0,
                dimstyle="CS-MM", dxfattribs={"layer": "CS-DIM"},
            ).render()

    model.add_text(detail["code"], height=3 * scale, dxfattribs={"layer": "CS-TEXT"}).set_placement(
        xy(detail["title_at"]), align=TextEntityAlignment.MIDDLE_CENTER)


def _title(sheet, plan):
    from ezdxf.enums import TextEntityAlignment

    paper = plan["paper"]
    w, h = paper["width_mm"], paper["height_mm"]
    m, scale = paper["margin_mm"], paper["scale"]
    details = plan["details"]
    right, top = w - m, h - m
    text = {"layer": "CS-TEXT"}
    frame = {"layer": "CS-FRAME"}
    sheet.add_lwpolyline([(m, m), (right, m), (right, top), (m, top)],
                         close=True, dxfattribs=frame)
    # Keep the title block clear of every model detail, even on reflow.
    free = top - max(d["bounds"]["max"]["y"] for d in details)
    band = 19 if free >= 24 else 0
    if band:
        sheet.add_line((m, top - band), (right, top - band), dxfattribs=frame)
    heading = (f"DEMO   /   KHÔNG DÙNG THI CÔNG   /   {plan['source']}   /   "
               f"{plan['revision']}   /   1:{scale}   /   mm")
    height = min(4 if band else m / 2, (right - m) / len(heading))
    if height < 1:
        raise ValueError("No space for the mandatory DEMO label")
    sheet.add_text(heading, height=height, dxfattribs=text).set_placement(
        (w / 2, top - band / 2 if band else h - m / 2), align=TextEntityAlignment.MIDDLE_CENTER)

    left = right - 116
    if left < max(d["bounds"]["max"]["x"] for d in details) + 5 or top - band - m < 70:
        return
    sheet.add_line((left, m), (left, m + 70), dxfattribs=frame)
    for dy in (70, 55, 23):
        sheet.add_line((left, m + dy), (right, m + dy), dxfattribs=frame)
    area = sum(d["area_mm2"] for d in details) / 1e6
    perimeter = sum(d["perimeter_mm"] for d in details) / 1e3
    for dy, size, label in [
        (60, 4, "CHI TIẾT MẶT BẰNG"),
        (46, 3, f"Số chi tiết   /   {len(details)}"),
        (38, 3, f"Tổng diện tích   /   {area:g} m²"),
        (30, 3, f"Tổng chu vi   /   {perimeter:g} m"),
        (14, 3, f"Dung sai đối chiếu   /   {plan['tolerance_mm']:g} mm"),
        (6, 3, "BẢN NHÁP   /   CHỜ KIỂM TRA"),
    ]:
        sheet.add_text(label, height=size, dxfattribs=text).set_placement((left + 5, m + dy))


def _draw(doc, plan):
    from ezdxf.lldxf.const import VSF_LOCK_ZOOM
    from ezdxf.tools.standards import setup_dimstyle

    paper = plan["paper"]
    w, h = paper["width_mm"], paper["height_mm"]
    m, scale = paper["margin_mm"], paper["scale"]
    doc.appids.add("CS_DEMO")
    for name, color, weight in (("OUTLINE", 7, 35), ("FEATURE", 4, 25), ("DIM", 3, 13),
                                ("TEXT", 7, 25), ("FRAME", 7, 35)):
        doc.layers.add("CS-" + name, color=color, lineweight=weight)
    doc.layers.add("VIEWPORTS", plot=False)
    style = setup_dimstyle(doc, f"CS_MM_{scale}_H25_MM", name="CS-MM", style="Standard")
    style.dxf.dimdec = 3
    model = doc.modelspace()
    for detail in plan["details"]:
        _detail(model, detail, scale)

    center = w * scale / 2, h * scale / 2
    doc.set_modelspace_vport(height=max(h, w / 1.5) * scale * 1.1, center=center)
    doc.layouts.rename("Layout1", "DEMO")
    sheet = doc.paperspace("DEMO")
    sheet.page_setup(size=(w, h), units="mm")
    sheet.add_viewport(center=(w / 2, h / 2), size=(w - 2 * m, h - 2 * m),
                       view_center_point=center, view_height=(h - 2 * m) * scale,
                       dxfattribs={"flags": VSF_LOCK_ZOOM})
    _title(sheet, plan)
    doc.header["$TILEMODE"] = 0


def build(case: dict) -> bytes:
    """Build a reproducible, UTF-8 DXF from the demonstration case."""
    import ezdxf

    plan = case["output"]
    if case["tool"] != "cad_shopdrawing" or plan != run(case["input"]):
        raise ValueError("Shop drawing example does not match the input")
    if plan["status"] != "review_required":
        raise ValueError("Cannot export a shop drawing on hold")

    # This switch affects both document creation and export. Keep it local to
    # the offline demo generator and restore the caller's setting on errors.
    with _export_lock:
        previous = ezdxf.options.write_fixed_meta_data_for_testing
        try:
            ezdxf.options.write_fixed_meta_data_for_testing = True
            doc = ezdxf.new("R2013", units=ezdxf.units.MM)
            doc.styles.get("Standard").dxf.font = "arial.ttf"
            _draw(doc, plan)
            # ezdxf discovers used types via a set. Pre-register these in stable order
            # so Python's randomized hash seed cannot reorder the CLASSES section.
            for name in sorted(doc.entitydb.dxf_types_in_use()):
                doc.classes.add_class(name)
            stream = StringIO()
            doc.write(stream)
            return stream.getvalue().encode("utf-8")
        finally:
            ezdxf.options.write_fixed_meta_data_for_testing = previous
