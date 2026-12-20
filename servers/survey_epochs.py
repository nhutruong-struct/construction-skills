"""R21/R22 · Two survey products sharing the same benchmark and instrument checks."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import re

from servers.storage import check, valid_id


_SYSTEM = ("horizontal", "vertical")
_STATION = ("epoch", "date", "station", "zone", "instrument", "benchmark", "benchmark_id",
            "benchmark_revision", *_SYSTEM)
_TABLES = {"R21": {"routes", "readings"}, "R22": {"design", "observations"}}
_CONTACT = {"R21": "Chủ nhiệm khảo sát, nhóm san nền và BIM",
            "R22": "Tổ trưởng trắc đạc và kỹ sư thi công"}


class _Pending(Exception):
    """A local evidence gap. Do not discard other stations."""


def _need(condition, reason):
    if not condition:
        raise _Pending(reason)


def _text(value):
    return type(value) is str and 0 < len(value) <= 128 and value == value.strip() and value.isprintable()


def _has(r, *fields):
    return all(_text(r.get(k)) for k in fields)


def _match(a, b, fields):
    return _has(a, *fields) and all(a[k] == b.get(k) for k in fields)


def _time(value):
    if _text(value) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+07:00", value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    return None


def _d(value):
    _need(type(value) in (int, float) and -10**10 <= value <= 10**10
          and Decimal(str(value)).as_tuple().exponent >= -9, "Thiếu hoặc sai trị số trong bảng đo.")
    return Decimal(str(value))


def _n(value):
    return int(value) if value == int(value) else float(value)


def _key(r, keys):
    return tuple(r[k] if _text(r.get(k)) else "" for k in keys)


def _index(records, *keys):
    data = defaultdict(list)
    for r in records:
        data[_key(r, keys)].append(r)
    return data


def _listed(keys):
    return isinstance(keys, list) and all(_text(k) for k in keys) and len(set(keys)) == len(keys)


class _Survey:
    def __init__(self, code, header, tables):
        check(code in _TABLES and set(tables) == _TABLES[code] | {"epochs", "benchmarks", "stations", "logs", "dossiers"},
              "SURVEY_EPOCH_TABLES")
        self.code, self.header, self.tables = code, header, {}
        self.impact = {k: set() for k in ("stations", "points", "routes", "dossiers")}
        for name, rows in tables.items():
            check(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "SURVEY_TABLE_ROWS")
            for r in rows:
                valid_id(r.get("id"))
                check(not any(k.startswith("_") for k in r), "SURVEY_RESERVED_COLUMN")
            check(len({r["id"] for r in rows}) == len(rows), "SURVEY_DUPLICATE_ID")
            self.tables[name] = [dict(r, _table=name) for r in rows]
        self.epochs = _index(self.tables["epochs"], "id")
        self.marks = _index(self.tables["benchmarks"], "epoch", "benchmark")
        self.stations = _index(self.tables["stations"], "epoch", "station")
        self.logs = _index(self.tables["logs"], "epoch", "station")
        self.documents = _index(self.tables["dossiers"], "epoch", "subject")
        self.entries = _index(self.tables["readings" if code == "R21" else "observations"], "epoch", "subject")
        self.source_lines = _index(self.tables["readings" if code == "R21" else "observations"], "epoch", "ref")
        self.bad_logs = self._overlaps()
        self.mark_cache = {}
        self.history = {}
        for bm in self.tables["benchmarks"]:
            self.history.setdefault(_key(bm, ("benchmark",)), []).append(bm)
        for group in self.history.values():
            group.sort(key=lambda r: str(r.get("date")))
        self.dependencies = {}
        for group in self.history.values():
            for index, mark in enumerate(group):
                self.dependencies[mark["id"]] = group[index-1] if index else None

    def _overlaps(self):
        conflicts = set()
        for records in _index(self.tables["logs"], "instrument").values():
            last = None
            for r in sorted(records, key=lambda x: str(x.get("start"))):
                if not _time(r.get("start")) or not _time(r.get("end")):
                    continue
                if last and r["start"] < last["end"]:
                    conflicts.update((r["id"], last["id"]))
                if last is None or r["end"] > last["end"]:
                    last = r
        return conflicts

    def _include(self, refs, row):
        refs.append((row["_table"], row["id"]))
        _need(_has(row, "ref") and all(row.get(k, self.header[k]) == self.header[k] for k in ("project", "scope")),
              "Thiếu dòng nguồn hoặc khác dự án, khu vực.")

    def _one(self, refs, items, reason):
        for row in items:
            self._include(refs, row)
        _need(len(items) == 1, reason)
        return items[0]

    def _epoch(self, refs, epoch):
        _need(_text(epoch), "Thiếu mã đợt.")
        window = self._one(refs, self.epochs.get((epoch,), []), "Thiếu đợt đo.")
        _need(window.get("confirmed") is True and _has(window, *_SYSTEM, "date")
              and _time(window.get("start")) and _time(window.get("end"))
              and window["start"][:10] == window["date"] == window["end"][:10] <= self.header["as_of"]
              and window["start"] < window["end"], "Kiểm hệ quy chiếu, xác nhận và thời gian đợt đo.")
        return window

    def _mark(self, refs, epoch, name):
        _need(_text(name), "Thiếu mã mốc.")
        _need(_text(epoch), "Thiếu mã đợt của mốc.")
        mark = self._one(refs, self.marks.get((epoch, name), []), "Thiếu hoặc trùng mốc trong đợt.")
        window = self._epoch(refs, epoch)
        _need(_match(mark, window, (*_SYSTEM, "date")) and _has(mark, "revision")
              and mark.get("confirmed") is True and mark.get("unit") == "m",
              "Cần mốc đã xác nhận đúng hệ ngang, hệ cao độ, ngày và đơn vị m.")
        height = _d(mark.get("height_m"))
        before = self.dependencies[mark["id"]]
        delta = Decimal(0)
        if before:
            self._include(refs, before)
            _need(mark.get("previous_id") == before["id"] and before["id"] in self.mark_cache
                  and before["date"] < mark["date"] and _match(before, mark, _SYSTEM),
                  "Chưa nối được bản mốc trước trong cùng hệ quy chiếu.")
            delta = height - _d(before["height_m"])
            if delta or mark["revision"] != before["revision"]:
                _need(mark["revision"] != before["revision"] and _has(mark, "change_ref")
                      and _time(mark.get("confirmed_at"))
                      and before["date"] < mark["confirmed_at"][:10] and mark["confirmed_at"] <= window["start"],
                      "Cần lần sửa và căn cứ đổi mốc có hiệu lực trước đợt đo.")
        else:
            _need(mark.get("previous_id") is None, "Chưa có bản mốc được viện dẫn.")
        self.mark_cache[mark["id"]] = dict({k: v for k, v in mark.items() if k != "_table"},
                                           change_mm=_n(delta * 1000))
        return mark, height, delta

    def _observation(self, refs, row, window):
        self._include(refs, row)
        _need(len(self.source_lines[_key(row, ("epoch", "ref"))]) == 1, "Dòng nguồn được dùng cho nhiều số đo.")
        _need(_has(row, "station", "revision", "subject") and row.get("unit") == "m"
              and _match(row, window, (*_SYSTEM, "date")) and row.get("epoch") == window["id"],
              "Sai trạm, đợt, ngày, hệ hoặc đơn vị của dòng đo.")
        if row.get("replaces") is not None:
            _need(_has(row, "replaces", "authorization") and row["revision"] != row["replaces"],
                  "Thiếu căn cứ dùng dòng đo thay thế.")
        key = row["epoch"], row["station"]
        site = self._one(refs, self.stations.get(key, []), "Trạm thiếu hoặc trùng trong danh mục đợt đo.")
        log = self._one(refs, self.logs.get(key, []), "Thiếu hoặc trùng nhật ký thiết bị của trạm.")
        _need(site.get("confirmed") is True and log.get("confirmed") is True and log["id"] == row.get("log_id")
              and _match(row, site, _STATION) and _match(row, log, _STATION), "Trạm, mốc, vị trí hoặc thiết bị chưa khớp sổ.")
        _need(log["id"] not in self.bad_logs and _time(row.get("at")) and _time(log.get("start"))
              and _time(log.get("end")) and window["start"] <= log["start"] <= row["at"] < log["end"] <= window["end"],
              "Giờ đo ngoài đợt, ngoài nhật ký hoặc máy được ghi tại hai trạm cùng lúc.")
        _need(isinstance(log.get("entries"), list) and all(isinstance(r, dict) for r in log["entries"]),
              "Thiếu bảng đối chiếu trong nhật ký.")
        entries = [r for r in log["entries"] if r.get("row_id") == row["id"] or r.get("ref") == row["ref"]]
        _need(len(entries) == 1 and entries[0].get("row_id") == row["id"]
              and _match(row, entries[0], ("subject", "at", "ref")), "Sai mã dòng, đối tượng hoặc giờ so với sổ trạm.")
        mark, height, delta = self._mark(refs, row["epoch"], row["benchmark"])
        _need(site["benchmark_id"] == mark["id"] and site["benchmark_revision"] == mark["revision"]
              and (not delta or all(r.get("change_ref") == mark["change_ref"] for r in (site, log, row))),
              "Thiếu xác nhận liên kết trạm với đúng lần sửa mốc.")
        return height, delta

    def _dossiers(self, refs, item):
        docs = self.documents.get(_key(item, ("epoch", "id")), [])
        for row in docs:
            self._include(refs, row)
            _need(_has(row, "document", "revision"), "Thiếu mã hoặc lần sửa biên bản.")
        names = [r["document"] for r in docs]
        _need(names and len(set(names)) == len(names), "Thiếu hoặc trùng hồ sơ liên quan.")
        return sorted(names)

    def _route(self, refs, route, result):
        epoch = route.get("epoch")
        window = self._epoch(refs, epoch)
        _need(_match(route, window, (*_SYSTEM, "date")) and route.get("confirmed") is True
              and _has(route, "tolerance_ref", "start_benchmark", "end_benchmark", "check_point")
              and route.get("tolerance_unit") == "mm", "Thiếu căn cứ tuyến, đợt, hệ quy chiếu hoặc dung sai mm.")
        limit = _d(route.get("tolerance"))
        stations = route.get("stations")
        _need(limit >= 0 and _listed(stations) and 0 < len(stations) <= 100
              and _listed(route.get("fit_points")) and route["check_point"] not in route["fit_points"],
              "Kiểm lại danh sách trạm, dung sai và tính độc lập của điểm kiểm.")
        start, end = route["start_benchmark"], route["end_benchmark"]
        _, h0, change0 = self._mark(refs, epoch, start)
        _, h1, change1 = self._mark(refs, epoch, end)
        readings = self.entries.get((epoch, route["id"]), [])
        for r in readings:
            self._include(refs, r)
        _need(all(type(r.get("order")) is int for r in readings), "Cần số thứ tự trạm dạng số nguyên.")
        seen = set()
        point = start
        total = Decimal(0)
        prior_time = ""
        for pos, station in enumerate(stations, 1):
            result["break_at"] = station
            records = [r for r in readings if r["order"] == pos]
            _need(len(records) == 1 and records[0].get("station") == station,
                  "Thiếu, trùng hoặc sai trạm tại thứ tự " + str(pos) + ".")
            r = records[0]
            self._observation(refs, r, window)
            _need(_has(r, "start_point", "end_point") and r["start_point"] == point and r["end_point"] != point
                  and prior_time < r["at"] and point not in seen, "Đứt chuỗi điểm, lặp vị trí hoặc ngược thời gian đo.")
            if pos == 1:
                _need(r["benchmark"] == start, "Trạm đầu liên hệ sai mốc xuất phát.")
            if pos == len(stations) and len(stations) > 1:
                _need(r["benchmark"] == end, "Trạm cuối liên hệ sai mốc kết thúc.")
            seen.add(point)
            prior_time, point = r["at"], r["end_point"]
            back, fore = _d(r.get("back")), _d(r.get("fore"))
            _need(min(back, fore) >= 0, "Kiểm lại số đọc mia sau hoặc mia trước.")
            total += back - fore
            result["station_rows"].append(dict(station=station, ref=r["ref"], order=pos, at=r["at"],
                                               start_point=r["start_point"], end_point=point,
                                               back_m=r["back"], fore_m=r["fore"], difference_m=_n(back-fore),
                                               cumulative_m=_n(total)))
        _need(len(readings) == len(stations) and point == end and route["check_point"] in seen - {start},
              "Thiếu điểm kiểm, thừa trạm hoặc tuyến chưa khép đúng mốc.")
        docs = self._dossiers(refs, route)
        expected = h1 - h0
        error = (total - expected) * 1000
        result.update(measured_m=_n(total), expected_m=_n(expected), closure_mm=_n(error),
                      prior_datum_closure_mm=_n(error + (change1-change0)*1000), limit_mm=_n(limit),
                      dossiers=docs, break_at=None)
        if abs(error) > limit:
            return "fail", f"Sai số khép {_n(error):+} mm vượt dung sai được cấp {_n(limit)} mm. Chuyển rà tuyến."
        return "pass", f"Sai số khép {_n(error):+} mm trong dung sai được cấp {_n(limit)} mm."

    def _measure(self, refs, design, epoch):
        window = self._epoch(refs, epoch)
        obs = self._one(refs, self.entries.get((epoch, design["id"]), []), "Thiếu hoặc trùng điểm đo trong đợt.")
        height, delta = self._observation(refs, obs, window)
        _need(_match(design, obs, ("drawing", "zone", "axes", *_SYSTEM))
              and design["revision"] == obs.get("design_revision") and design["axes"] == "XYZ",
              "Điểm và thiết kế khác vị trí, trục, hệ, tờ hoặc lần sửa.")
        x, y = _d(obs.get("x")), _d(obs.get("y"))
        z = height + _d(obs.get("height_difference"))
        return dict(epoch=epoch, station=obs["station"], benchmark=obs["benchmark"], at=obs["at"],
                    revision=obs["revision"], ref=obs["ref"], authorization=obs.get("authorization"),
                    x_m=_n(x), y_m=_n(y), z_m=_n(z), prior_datum_z_m=_n(z-delta),
                    dx_mm=_n((x-_d(design.get("x")))*1000), dy_mm=_n((y-_d(design.get("y")))*1000),
                    dz_mm=_n((z-_d(design.get("z")))*1000), datum_change_mm=_n(delta*1000))

    def _point(self, refs, design, result):
        _need(design.get("confirmed") is True and _has(design, "revision", "epoch", "drawing")
              and design.get("unit") == "m", "Thiếu bản thiết kế đối chứng đúng đơn vị m.")
        docs = self._dossiers(refs, design)
        result.update(dossiers=docs, drawing=design["drawing"])
        if design.get("previous_epoch") is not None:
            earlier = self._epoch(refs, design["previous_epoch"])
            current = self._epoch(refs, design["epoch"])
            _need(earlier["end"] < current["start"] and _match(earlier, current, _SYSTEM),
                  "Hai đợt không đúng thứ tự hoặc khác hệ quy chiếu.")
            if self.entries.get((design["previous_epoch"], design["id"])):
                result["previous"] = self._measure(refs, design, design["previous_epoch"])
        now = self._measure(refs, design, design["epoch"])
        result.update(now)
        return "pass", f'Đo trừ thiết kế theo X, Y, Z là {now["dx_mm"]:+}, {now["dy_mm"]:+}, {now["dz_mm"]:+} mm.'

    def _affected(self):
        # A stale link requires review even if the new value cannot be applied yet.
        changed = {(r["epoch"], r["benchmark"]) for r in self.mark_cache.values() if r["change_mm"]}
        stations = {_key(r, ("epoch", "station")) for r in self.tables["stations"]
                    if _key(r, ("epoch", "benchmark")) in changed and _text(r.get("station"))}
        self.impact["stations"].update(s for _, s in stations)
        affected = set()
        for key, entries in self.entries.items():
            if any(_key(r, ("epoch", "station")) in stations or
                   _key(r, ("epoch", "benchmark")) in changed for r in entries):
                affected.add(key)
        for r in self.tables.get("routes", []):
            if any(_key(r, ("epoch", mark)) in changed for mark in ("start_benchmark", "end_benchmark")):
                affected.add(_key(r, ("epoch", "id")))
        for epoch, key in affected:
            if key:
                self.impact["routes" if self.code == "R21" else "points"].add(key)
                self.impact["dossiers"].update(r["document"] for r in self.documents.get((epoch, key), [])
                                               if _text(r.get("document")))

    def run(self):
        route = self.code == "R21"
        main, rule = ("routes", "level_closure") if route else ("design", "as_built")
        worker = self._route if route else self._point
        rows, detail = [], []
        for group in self.history.values():
            for r in group:
                try:
                    self._mark([], r.get("epoch"), r.get("benchmark"))
                except _Pending:
                    # Referenced, unverified marks are diagnosed in the corresponding object.
                    continue
        expected = set()
        for item in self.tables[main]:
            key, epoch = item["id"], item.get("epoch")
            expected.add(_key(item, ("epoch", "id")))
            if not route and _text(item.get("previous_epoch")):
                expected.add((item["previous_epoch"], key))
            fields = dict(epoch=epoch, dossiers=[])
            if route:
                fields.update(route=key, measured_m=None, expected_m=None, closure_mm=None, station_rows=[], break_at=None)
            else:
                fields.update(point=key, dx_mm=None, dy_mm=None, dz_mm=None, previous=None)
            refs = []
            try:
                self._include(refs, item)
                outcome, message = worker(refs, item, fields)
            except _Pending as exc:
                outcome, message = "unknown", str(exc)
            links = [list(k) for k in dict.fromkeys(refs)]
            check(0 < len(links) <= 500, "SPLIT_SURVEY_EVIDENCE")
            rows.append(dict(subject=key, rule=rule, links=links, outcome=outcome, detail=message,
                             recipient=_CONTACT[self.code], **fields))
            detail.append(dict(fields, status=outcome))
        for key, entries in self.entries.items():
            if key not in expected:
                for r in entries:
                    rows.append(dict(subject=r["id"], rule="unlisted_reading", links=[[r["_table"], r["id"]]],
                                     outcome="unknown", detail="Chưa có tuyến hoặc điểm đối chứng cho dòng và đợt này.",
                                     recipient=_CONTACT[self.code]))
        check(rows, "SURVEY_EMPTY_REVIEW")
        self._affected()
        summary = dict(pending=sum(r["outcome"] != "pass" for r in rows),
                       incomplete=sum(r["outcome"] == "unknown" for r in rows),
                       compared=sum(r["outcome"] in ("pass", "fail") for r in rows),
                       changed_marks=sum(bool(r["change_mm"]) for r in self.mark_cache.values()))
        if route:
            summary.update(within=sum(r["outcome"] == "pass" for r in rows),
                           outside=sum(r["outcome"] == "fail" for r in rows))
        data = dict(status="draft", benchmarks=list(self.mark_cache.values()),
                    impact={k: sorted(s) for k, s in self.impact.items()})
        data["routes" if route else "points"] = detail
        return dict(rows=rows, summary=summary, data=data)


def review(code, header, tables):
    return _Survey(code, header, tables).run()
