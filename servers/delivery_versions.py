"""R31 · Verify supplied bytes against independent delivery and review records; no CDE I/O."""
from base64 import b64decode, b64encode
from binascii import Error as Base64Error
from collections import Counter, defaultdict, deque
from datetime import date
from hashlib import sha256
import re

from servers.storage import check, valid_id


_TABLES = {"packages", "team_plans", "files", "receipts", "reviews", "dependencies", "sheet_links"}
_IDENTITY = ("package", "milestone", "file_id", "name", "revision", "version")
_ROLES = ("owner", "reviewer", "approver")
_NODE = ("package", "version", "file_id", "review_id", "sha256")
_OWNER = "Quản lý BIM, kiểm soát tài liệu và PM"
_MAX_BYTES = 2 * 1024 * 1024


def _text(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isprintable() and value == value.strip()


def _digest(value):
    return _text(value) and bool(re.fullmatch("[a-f0-9]{64}", value))


def _day(value):
    try:
        return _text(value) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _has(row, fields):
    return all(_text(row.get(k)) for k in fields)


def _same(row, expected, fields):
    return _has(row, fields) and all(row[k] == expected.get(k) for k in fields)


def _pick(row, fields):
    return {k: row.get(k) for k in fields}


def _key(row, fields):
    return tuple(row.get(k) if _text(row.get(k)) else "" for k in fields)


def _one(rows):
    return rows[0] if len(rows) == 1 else {}


def _note(key, rule, sources, errors, message, **fields):
    links = list(dict.fromkeys((r["_table"], r["id"]) for r in sources))
    check(0 < len(links) <= 500, "SPLIT_DELIVERY_EVIDENCE")
    return dict(subject=key, rule=rule, detail=" ".join(dict.fromkeys(errors)) if errors else message,
                outcome="unknown" if errors else "pass", recipient=_OWNER, links=[list(p) for p in links], **fields)


def _tables(header, data):
    check(_TABLES - {"files"} <= data.keys() <= _TABLES and data["packages"] and _day(header.get("as_of")),
          "DELIVERY_VERSION_TABLES")
    records = {}
    for table in sorted(_TABLES):
        rows = data.get(table, [])
        check(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), "DELIVERY_VERSION_ROWS")
        for row in rows:
            valid_id(row.get("id"))
            check(not any(k.startswith("_") for k in row), "DELIVERY_VERSION_RESERVED")
        check(len({r["id"] for r in rows}) == len(rows), "DELIVERY_VERSION_DUPLICATE_ID")
        records[table] = [dict(r, _table=table, _scope=all(r.get(k, header[k]) == header[k]
                                                          for k in ("project", "scope"))) for r in rows]
    return records


def _content(file):
    # The only input stream is the literal Base64 field. Never resolve a path or an external link.
    if (not file.get("_scope") or file.get("authorized") is not True
            or any(field in file for field in ("path", "url", "uri", "href"))):
        return None
    raw = file.get("content_base64")
    if type(raw) is not str or not 0 < len(raw) <= 4 * ((_MAX_BYTES+2)//3):
        return None
    try:
        body = b64decode(raw, validate=True)
    except (Base64Error, ValueError):
        return None
    return body if 0 < len(body) <= _MAX_BYTES and b64encode(body).decode("ascii") == raw else None


def _sample_locations(body, filename):
    """Strictly bounded reader for the synthetic five-entity fixture only, not general IFC."""
    try:
        lines = body.decode("ascii").splitlines()
    except UnicodeError:
        return None
    if (len(lines) < 14 or len(lines) > 5009 or (len(lines)-9) % 5
            or not lines[3].startswith(f"FILE_NAME('{filename}',")
            or lines[:3] != ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('Synthetic field exchange'),'2;1');"]
            or lines[4:7] != ["FILE_SCHEMA(('IFC4'));", "ENDSEC;", "DATA;"]
            or lines[-2:] != ["ENDSEC;", "END-ISO-10303-21;"]):
        return None
    found, entity_ids, guids = {}, set(), set()
    for i in range(7, len(lines)-2, 5):
        items = []
        for line in lines[i:i+5]:
            match = re.fullmatch(r"#([1-9]\d{0,8})=(IFC[A-Z]+)\('([0-3][0-9A-Za-z_$]{21})',\$(.{1,256})\);", line)
            if not match or match[1] in entity_ids or match[3] in guids:
                return None
            entity_ids.add(match[1])
            guids.add(match[3])
            items.append((match[1], match[2], match[4]))
        if [r[1] for r in items] != ["IFCBUILDINGSTOREY", "IFCSPACE", "IFCBUILDINGELEMENTPROXY",
                                      "IFCRELAGGREGATES", "IFCRELCONTAINEDINSPATIALSTRUCTURE"]:
            return None
        level, space, asset, aggregate, contains = items
        if aggregate[2] != f",$,$,#{level[0]},(#{space[0]})" or contains[2] != f",$,$,(#{asset[0]}),#{space[0]}":
            return None
        label = r",'([0-9A-Za-z_.-]{1,64})',\$(?:,\$){4},"
        floor = re.fullmatch(label + r"\.ELEMENT\.,\$", level[2])
        room = re.fullmatch(label + r"\.ELEMENT\.,\.INTERNAL\.,\$", space[2])
        equipment = re.fullmatch(label + r"\.NOTDEFINED\.", asset[2])
        if not (floor and room and equipment) or equipment[1] in found:
            return None
        found[equipment[1]] = dict(asset_id=equipment[1], level=floor[1], room=room[1], entity="#" + asset[0])
    return found


def _version(plan, evidence, version, prior, as_of, sample):
    def get(table):
        return _one([r for r in evidence[table] if r.get("version") == version])

    file, receipt, review = get("files"), get("receipts"), get("reviews")
    expected = dict(_pick(plan, _IDENTITY), version=version)
    problems = []
    raw = _content(file)
    actual = sha256(raw).hexdigest() if raw is not None else None
    if raw is None:
        problems.append("Chỉ so được danh mục. Thiếu một bản sao hợp lệ, được phép đọc và có nội dung Base64.")
    elif not _same(file, expected, _IDENTITY) or file.get("sha256") != actual:
        problems.append("Mã tệp, lần sửa, phiên bản hoặc SHA-256 khai báo khác tệp nhận.")
    if (not receipt.get("_scope") or not _same(receipt, expected, _IDENTITY)
            or receipt.get("confirmed") is not True or not _text(receipt.get("receiver"))
            or not _day(receipt.get("date")) or receipt["date"] > as_of
            or not _digest(receipt.get("sha256")) or receipt["sha256"] != actual):
        problems.append("Đối chiếu định danh, ngày nhận và SHA-256 tại biên nhận.")
    if (not review.get("_scope") or not _same(review, expected, _IDENTITY)
            or not receipt or review.get("receipt_id") != receipt["id"] or review["id"] == receipt["id"]
            or review.get("reviewer") != plan.get("reviewer") or review.get("outcome") != "pass"
            or not _day(review.get("date")) or not _day(receipt.get("date"))
            or not receipt["date"] <= review["date"] <= as_of
            or not _digest(review.get("sha256")) or review["sha256"] != actual):
        problems.append("Thiếu biên bản kiểm đúng người, ngày, biên nhận, phiên bản và dấu tệp.")
    if prior is not None:
        if (not prior["verified"] or not _text(review.get("authority")) or review.get("replaces") != prior["review_id"]
                or not _day(receipt.get("date")) or receipt["date"] < prior["review_date"]):
            problems.append("Kiểm biên bản cũ và căn cứ thay bằng bản kiểm mới.")
        if prior.get("sha256") and actual and prior["sha256"] != actual and not review:
            problems.append("Nội dung nhận khác bản đã kiểm dù tên và lần sửa giống nhau.")
    elif review.get("replaces"):
        problems.append("Thiếu lịch sử kiểm được viện dẫn.")
    locations = _sample_locations(raw, expected["name"]) if sample and raw is not None else None
    if sample and raw is not None and locations is None:
        problems.append("Tệp mẫu không khớp cấu trúc STEP IFC4 giả định.")
    info = dict(expected, verified=not problems, verification="content" if actual else "metadata_only",
                sha256=actual, received_sha256=receipt.get("sha256"), checked_sha256=review.get("sha256"),
                receipt_id=receipt.get("id"), review_id=review.get("id"), reviewer=review.get("reviewer"),
                received_on=receipt.get("date"), review_date=review.get("date"),
                previous_review_id=prior["review_id"] if prior else None,
                previous_sha256=prior["sha256"] if prior else None)
    return info, problems, locations or {}


def _dependencies(edges, known, superseded, anchors):
    """Traverse only exact file-version-review nodes. Dangling or cyclic records are unresolved."""
    graph, notes, forwarded = defaultdict(list), [], []
    targets = Counter()
    for edge in edges:
        dst = edge.get("target")
        if isinstance(dst, dict):
            targets[_key(dst, _NODE)] += 1
    for edge in edges:
        src, dst = edge.get("source"), edge.get("target")
        if (not edge["_scope"] or edge.get("confirmed") is not True or not _has(edge, ("ref", "milestone"))
                or not all(isinstance(r, dict) and _has(r, _NODE) and _digest(r["sha256"]) for r in (src, dst))
                or src["package"] == dst["package"] or dst["package"] in anchors or targets[_key(dst, _NODE)] != 1):
            notes.append(_note(edge["id"], "forward_record", [edge],
                               ["Quan hệ chuyển tiếp thiếu nguồn, lặp đích hoặc tạo vòng về gói gốc."], ""))
        else:
            graph[_key(src, _NODE)].append(edge)
    queue = deque((node, node, milestone) for node, milestone in known.items())
    visited = set()
    reopen = set()
    while queue:
        origin, source, milestone = queue.popleft()
        for edge in graph.get(source, []):
            if edge["id"] in visited or edge["milestone"] != milestone:
                continue
            visited.add(edge["id"])
            target = _key(edge["target"], _NODE)
            changed = origin in superseded
            if changed:
                reopen.add(target[0])
            forwarded.append(dict(id=edge["id"], ref=edge["ref"], from_package=source[0], to_package=target[0],
                                  root=origin[0], source_version=source[1], source_review=source[3],
                                  target_version=target[1], target_review=target[3], reopen=changed))
            queue.append((origin, target, milestone))
    for values in graph.values():
        for edge in values:
            if edge["id"] not in visited:
                notes.append(_note(edge["id"], "forward_record", [edge],
                                   ["Chưa nối được đúng mã tệp, phiên bản, SHA-256, mốc hoặc biên bản nguồn."], ""))
    return notes, sorted(reopen), forwarded


def _sheets(items, matched, package_ids):
    accepted, pending, notes = [], [], []
    counts = Counter(_key(r, ("sheet", "sheet_revision", "package")) for r in items)
    for r in items:
        key = _key(r, ("sheet", "sheet_revision", "package"))
        source = matched.get(key[2])
        if source is None:
            pending.append(r["id"])
            if key[2] not in package_ids:
                notes.append(_note(r["id"], "sheet_source", [r], ["Thiếu gói được viện dẫn trên bảng nối tờ."], ""))
            continue
        info, evidence = source
        fields = (*_IDENTITY, "sha256", "receipt_id")
        if (not r["_scope"] or not all(key) or counts[key] != 1 or r.get("confirmed") is not True
                or not _same(r, info, fields) or not _text(r.get("ref"))
                or r["ref"] in (info["receipt_id"], info["review_id"])):
            pending.append(r["id"])
            notes.append(_note(r["id"], "sheet_source", [r, *evidence],
                               ["Kiểm căn cứ liên hệ tờ với phiên bản, biên nhận và dấu tệp BIM."], ""))
        else:
            accepted.append(_pick(r, ("id", "sheet", "sheet_revision", "ref", *fields)))
    return accepted, pending, notes


def review(code, header, tables):
    check(code == "R31", "DELIVERY_VERSION_PROFILE")
    t = _tables(header, tables)
    records = defaultdict(lambda: defaultdict(list))
    for table in ("files", "receipts", "reviews", "team_plans"):
        for row in t[table]:
            records[_key(row, ("package",))[0]][table].append(row)
    masters = Counter(_key(r, ("package",))[0] for r in t["packages"])
    file_ids = Counter(_key(r, ("file_id",))[0] for r in t["packages"])
    sample = header.get("mode") == "sample"
    notes, files, assets, moves = [], [], [], []
    verified, known, superseded = {}, {}, set()
    unassigned = 0
    for plan in t["packages"]:
        key, = _key(plan, ("package",))
        evidence = records[key]
        refs = [plan] + [r for values in evidence.values() for r in values]
        problems = []
        if (not plan["_scope"] or not _has(plan, (*_IDENTITY, "ref")) or plan["id"] != key
                or masters[key] != 1 or file_ids[plan["file_id"]] != 1 or not _day(plan.get("due"))
                or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*\.ifc", plan["name"], re.I)):
            problems.append("Kiểm mã gói, tên tệp, mã nơi lưu, lần sửa và mốc kế hoạch tổng.")
        team = _one(evidence["team_plans"])
        if (not _has(plan, _ROLES) or len(set(_key(plan, _ROLES))) != len(_ROLES)
                or not team.get("_scope") or not _text(team.get("ref")) or team.get("confirmed") is not True
                or team["ref"] == plan.get("ref") or not _same(team, plan, (*_IDENTITY, *_ROLES))):
            unassigned += 1
            problems.append("Thiếu kế hoạch nhóm độc lập hoặc chưa khớp người lập, kiểm và duyệt.")
        current_version = plan.get("version")
        previous_version = plan.get("previous_version")
        if any(r.get("version") not in (previous_version, current_version) or not _text(r.get("version"))
               for name in ("files", "receipts", "reviews") for r in evidence[name]):
            problems.append("Có bản lưu ngoài lịch sử phiên bản đã khai.")
        prior, old_assets = None, {}
        if previous_version is not None:
            if not _text(previous_version) or previous_version == current_version:
                problems.append("Bản trước thiếu mã hoặc trùng phiên bản hiện tại.")
            else:
                prior, _, old_assets = _version(plan, evidence, previous_version, None, header["as_of"], sample)
                if prior["verified"] and not problems:
                    known[_key(prior, _NODE)] = plan["milestone"]
        info, failure, locations = _version(plan, evidence, current_version, prior, header["as_of"], sample)
        problems.extend(failure)
        if _day(info["review_date"]) and _day(plan.get("due")) and info["review_date"] > plan["due"]:
            problems.append("Biên bản kiểm sau hạn kế hoạch, cần rà mốc giao.")
        info["verified"] = not problems
        if not sample:
            # Hashes and receipts establish file identity, never the room of an asset.
            info["asset_location_check"] = "not_checked"
        files.append(info)
        if not problems:
            verified[key] = info, refs
            known[_key(info, _NODE)] = info["milestone"]
            if prior:
                superseded.add(_key(prior, _NODE))
            for asset_id, item in locations.items():
                assets.append(dict(item, **_pick(info, (*_IDENTITY, "sha256", "receipt_id", "review_id"))))
                before = old_assets.get(asset_id)
                if before and not _same(item, before, ("level", "room")):
                    moves.append(dict(asset_id=asset_id, package=key, from_level=before["level"], from_room=before["room"],
                                      to_level=item["level"], to_room=item["room"], from_version=previous_version,
                                      to_version=current_version))
        note = _note(plan["id"], "version_delivery", refs, problems,
                     "Dấu tệp nhận khớp biên nhận và biên bản kiểm đúng phiên bản.", **info)
        if not sample:
            note["detail"] += " Chưa xác minh tầng, phòng và thay đổi vị trí thiết bị trong IFC."
        notes.append(note)
    for key, unmatched in records.items():
        if key not in masters:
            for table, subset in unmatched.items():
                for r in subset:
                    notes.append(_note(r["id"], "unlisted_" + table, [r], ["Thiếu gói trong kế hoạch tổng."], ""))
    more, reopen, forwarded = _dependencies(t["dependencies"], known, superseded, masters)
    links, missing, sheet_notes = _sheets(t["sheet_links"], verified, masters)
    notes.extend(more)
    notes.extend(sheet_notes)
    violations = sum(r["outcome"] != "pass" for r in notes)
    summary = dict(expected=len(files), ready=len(verified), pending=len(files)-len(verified),
                   violations=violations, unassigned=unassigned, reopened=len(reopen),
                   moved_assets=len(moves) if sample else None,
                   metadata_only=sum(r["verification"] == "metadata_only" for r in files), sheet_links=len(links))
    return dict(rows=notes, summary=summary,
                data=dict(files=files, assets=assets, asset_changes=moves if sample else None,
                          reopen=reopen, forwarded=forwarded,
                          sheet_links=links, pending_sheets=missing, status="draft"))
