"""L05 and L06. Compare independent, synthetic registers through the Hub."""
from base64 import b64decode
from copy import deepcopy
from hashlib import sha256

from examples.workbench import delivery_versions, permit_operations, proof, replay
from servers.storage import check


def _source(key, content):
    return dict(id=key, sha256=proof.digest(content))


def _verified_file(delivery, source, version):
    # Recompute over the copy received, independently of the version label and sender's digest.
    item = replay.one(source["files"], package="P01", version=version)
    raw = b64decode(item["content_base64"], validate=True)
    digest = sha256(raw).hexdigest()
    match = replay.one(delivery["data"]["files"], package="P01")
    check(match["verified"] is True and match["verification"] == "content"
          and (match["file_id"], match["name"], match["revision"], match["version"]) ==
          ("IFC-01", "P01.ifc", "R2", version)
          and digest == item["sha256"] == match["sha256"] == match["checked_sha256"] == match["received_sha256"],
          "L05_UNVERIFIED_FILE")
    return match, dict(id=item["id"], sha256=digest)


def _facility_tables(delivery, source, version, recipient):
    file, fingerprint = _verified_file(delivery, source, version)
    # The STEP example contains neither serial numbers nor system codes. Keep the FM identifiers separate.
    identity = {r["asset_id"]: (r["serial"], r["system"]) for r in permit_operations.facility()["register"]}
    locations = [r for r in delivery["data"]["assets"] if r["package"] == "P01"]
    check(len(locations) == len(identity) and {r["asset_id"] for r in locations} == set(identity), "L05_ASSET_IDS")
    tables = deepcopy(recipient)
    tables["assets"] = []
    for item in sorted(locations, key=lambda r: r["asset_id"]):
        check(all(item[k] == file[k] for k in ("file_id", "version", "revision", "name", "milestone",
                                               "sha256", "review_id", "receipt_id")), "L05_WRONG_ASSET_SOURCE")
        key = item["asset_id"]
        serial, system = identity[key]
        tables["assets"].append(dict(id="IFC-"+key, asset_id=key, level=item["level"], room=item["room"],
                                     serial=serial, system=system, source=fingerprint["id"], entity=item["entity"],
                                     package_id=item["package"], package_revision=item["revision"],
                                     file_version=item["version"], sha256=item["sha256"], confirmed=True))
    return tables, fingerprint


def _file_change(review):
    original = delivery_versions.cases()["R31"]["base"][0]
    unreviewed = delivery_versions.changed_file(reviewed=False)
    amended = delivery_versions.changed_file()
    first = review("R31", "base", **original)
    missing = review("R31", "invalid", **unreviewed)
    last = review("R31", "revised", **amended)
    check([d["summary"]["ready"] for d in (first, missing, last)] == [2, 1, 2]
          and not any(r["package"] == "P01" for r in missing["data"]["assets"]), "L05_OLD_REVIEW_REUSED")
    check([(r["summary"]["reopened"], r["summary"]["moved_assets"]) for r in (first, last)] == [(0, 0), (2, 1)]
          and first["data"]["asset_changes"] == [] and first["data"]["reopen"] == []
          and last["data"]["reopen"] == ["P04", "P05"]
          and last["data"]["asset_changes"] == [
              dict(asset_id="EQ-01", package="P01", from_level="L1", to_level="L1", from_room="P101",
                   to_room="P201", from_version="V02", to_version="V03")], "L05_SCOPE_OF_CHANGE")
    for report in (first, missing, last):
        check(replay.one(report["data"]["files"], package="P02")["verified"] is True and
              replay.one(report["data"]["files"], package="P03")["verified"] is False, "L05_OTHER_PACKAGES")

    base, old = _facility_tables(first, original, "V02", permit_operations.facility())
    pending, new = _facility_tables(last, amended, "V03", permit_operations.moved_equipment())
    check(old["sha256"] != new["sha256"], "L05_IDENTICAL_FILE")
    before = review("R33", "base", **base)
    after = review("R33", "invalid", **pending)
    # A second reading with the corrected inventory still has no signed completion of the order.
    updated = deepcopy(pending)
    closure = permit_operations.moved_equipment(closed=True)
    updated["register"] = closure["register"]
    confirmed = review("R33", "revised", **updated)
    closed = review("R33", "revised", **dict(updated, events=closure["events"], evidence=closure["evidence"]))
    for report in (before, after, confirmed, closed):
        totals = report["summary"]
        check((totals["on_time"], totals["due"], totals["on_time_pct"]) == (9, 11, 81.82), "L05_MONTH")
        independent = replay.one(report["data"]["shift_handover"], work_id="WO-11")
        check((independent["asset_id"], independent["serial"], independent["level"], independent["room"],
               independent["state"]) == ("EQ-02", "SN02", "L2", "P102", "overdue"), "L05_WO11")
    states = [replay.one(doc["data"]["register"], work_id="WO-12") for doc in (before, after, confirmed, closed)]
    check(all((r["asset_id"], r["serial"], r["level"], r["due_on"]) == ("EQ-01", "SN01", "L1", "2026-06-25")
              for r in states) and [(r["state"], r["room"]) for r in states] ==
          [("carryover_overdue", "P101"), ("hold", None), ("carryover_overdue", "P201"),
           ("carryover_completed", "P201")] and states[1]["handover_room"] == "P201"
          and states[1]["register_room"] == "P101" and states[3]["history"][-1]["evidence"] == "BB-12",
          "L05_WRONG_ROOM_OR_CLOSURE")
    check([d["summary"]["held_orders"] for d in (before, after, confirmed, closed)] == [0, 1, 0, 0]
          and [d["summary"]["shift_handover"] for d in (before, after, confirmed, closed)] == [2, 2, 2, 1],
          "L05_SHIFT_HANDOVER")
    return dict(sender="R31", recipient="R33", name="Đổi nội dung P01.ifc khi tên và lần sửa vẫn giữ nguyên",
                en="Replace P01.ifc under the same filename and revision",
                changed=dict(moved_assets=[first["summary"]["moved_assets"], last["summary"]["moved_assets"]],
                             reopened_packages=[first["summary"]["reopened"], last["summary"]["reopened"]],
                             held_orders=[before["summary"]["held_orders"], after["summary"]["held_orders"]]),
                unchanged=dict(july_due=before["summary"]["due"], july_on_time=before["summary"]["on_time"],
                               july_on_time_pct=before["summary"]["on_time_pct"],
                               shift_handover=before["summary"]["shift_handover"]),
                checks=dict(distinct_bytes=True, old_review_rejected=True, dependent_packages_only=True,
                            recipient_room_check=True, independent_wo11=True, separate_completion=True),
                sources=[old, new, _source("FM-BEFORE", base), _source("FM-CHECK", pending),
                         _source("BB-12", replay.one(closure["evidence"], ref="BB-12"))])


def _late_reply():
    after = permit_operations.permit()
    after["responses"][0]["sent_on"] = "2026-07-24"
    after["receipts"].pop()
    after["receipts"][0]["received_on"] = "2026-07-25"
    before = deepcopy(after)
    before["responses"].pop(0)
    before["receipts"].clear()
    return before, after


def _recipient_links(delivery, permit):
    """Pass sheet candidates from the permit log. Only the separate BIM log can supply its receipt."""
    independent = replay.one(delivery["sheet_links"], sheet="KT-01", sheet_revision="R04")
    candidates = []
    for row in permit["data"]["rounds"]:
        if not row["response_id"]:
            continue
        keys = dict(sheet=row["sheet"], sheet_revision=row["sheet_revision"], package=row["package_id"],
                    revision=row["package_revision"], version=row["file_version"])
        if all(independent[k] == value for k, value in keys.items()):
            item = dict(independent, **keys)
        else:
            # The current delivery has no corresponding attestation for this historical revision.
            item = dict(keys, id="CHECK-"+row["request_id"], ref=row["response_id"], confirmed=False)
        candidates.append(dict(item, permit_request=row["request_id"], permit_response=row["response_id"]))
    return dict(delivery, sheet_links=candidates)


def _older_round(review):
    before, after = _late_reply()
    first = review("R32", "base", **before)
    last = review("R32", "invalid", **after)
    check([(r["summary"]["received"], r["summary"]["pending"]) for r in (first, last)] == [(0, 2), (1, 1)],
          "L06_SUPPLEMENT_COUNTS")
    earlier = replay.one(last["data"]["rounds"], request_id="YC-01")
    check((earlier["round_no"], earlier["sheet_revision"], earlier["response_id"], earlier["receipt_id"],
           earlier["received_on"]) == (1, "R03", "PH-01", "BN-01", "2026-07-25"), "L06_LOST_FIRST_RECEIPT")
    current = [replay.one(r["data"]["rounds"], request_id="YC-02") for r in (first, last)]
    check(current[0] == current[1] and (current[0]["round_no"], current[0]["sheet_revision"],
          current[0]["response_id"], current[0]["receipt_id"], current[0]["drawing_m2"],
          current[0]["delta_m2"]) == (2, "R04", "PH-02", None, 4820, 0)
          and [r["request_id"] for r in last["data"]["questions"]] == ["YC-02"], "L06_WRONG_ROUND")

    bim = delivery_versions.cases()["R31"]["base"][0]
    initial = _recipient_links(bim, first)
    incoming = _recipient_links(bim, last)
    original = review("R31", "base", **initial)
    checked = review("R31", "revised", **incoming)
    check(original["data"]["pending_sheets"] == [] and checked["data"]["pending_sheets"] == ["CHECK-YC-01"],
          "L06_OLD_SHEET_ACCEPTED")
    check(original["data"]["sheet_links"] == checked["data"]["sheet_links"]
          and len(checked["data"]["sheet_links"]) == 1, "L06_CURRENT_SHEET_CHANGED")
    accepted = replay.one(checked["data"]["sheet_links"], package="P01")
    check((accepted["sheet"], accepted["sheet_revision"], accepted["version"], accepted["receipt_id"]) ==
          ("KT-01", "R04", "V02", "RC-P01-V02") and original["summary"]["ready"] == checked["summary"]["ready"] == 2
          and replay.one(checked["data"]["files"], package="P02")["verified"] is True, "L06_BIM_RECEIPT")

    # Attempt a cross-channel substitution using the real receipt ID from the receiving role.
    wrong = deepcopy(after)
    wrong["receipts"].append(dict(permit_operations.permit()["receipts"][1], channel="bim",
                                  receipt_id=accepted["receipt_id"], source=accepted["ref"]))
    denied = review("R32", "revised", **wrong)
    check(denied["summary"]["pending"] == 1 and
          replay.one(denied["data"]["rounds"], request_id="YC-02")["receipt_id"] is None,
          "L06_WRONG_CHANNEL")
    swapped = deepcopy(bim)
    swapped["sheet_links"][0]["receipt_id"] = earlier["receipt_id"]
    refused = review("R31", "invalid", **swapped)
    check(not refused["data"]["sheet_links"] and refused["data"]["pending_sheets"] == ["KT-P01"],
          "L06_PERMIT_RECEIPT_IN_BIM")
    return dict(sender="R32", recipient="R31", name="Nhận phản hồi vòng một sau khi đã gửi vòng hai",
                en="Receive the first permit response after sending the second",
                changed=dict(permit_receipts=[first["summary"]["received"], last["summary"]["received"]],
                             pending_rounds=[first["summary"]["pending"], last["summary"]["pending"]],
                             unmatched_sheet_links=[len(original["data"]["pending_sheets"]),
                                                    len(checked["data"]["pending_sheets"])]),
                unchanged=dict(drawing_m2=current[0]["drawing_m2"], delta_m2=current[0]["delta_m2"],
                               bim_packages_ready=checked["summary"]["ready"]),
                checks=dict(late_reply_matched=True, second_round_open=True, separate_receipts=True,
                            old_sheet_held=True, independent_p02=True),
                sources=[_source("PERMIT-BEFORE", before), _source("PERMIT-AFTER", after),
                         _source("BIM-LINKS", incoming["sheet_links"]),
                         _source("RC-P01-V02", replay.one(bim["receipts"], id="RC-P01-V02"))])


def run():
    return {"L05": _file_change(replay.run_role), "L06": _older_round(replay.run_role)}
