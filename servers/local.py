"""Administrator-side import/export and local tool invocation. No paths in tool arguments."""
import argparse
import json
from pathlib import Path
import sys

from servers import plans, runtime
from servers.hub import Hub, arguments
from servers.storage import Project, MAX_FILE, check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("targets", help="List enabled native bridges on this Windows desktop")
    for cmd in ("add", "export"):
        sub = commands.add_parser(cmd)
        sub.add_argument("id")
        sub.add_argument("file", type=Path)
    commands.add_parser("list-drafts", help="List active pasted draft IDs and hashes for this project")
    sub = commands.add_parser("release-draft", help="Free one paste slot while preserving the original draft")
    sub.add_argument("source_id")
    sub.add_argument("--sha256", required=True, help="Exact normalized draft hash from the receipt")
    sub = commands.add_parser("call")
    sub.add_argument("name")
    sub.add_argument("args", help="JSON object, or @file.json")
    sub = commands.add_parser("show-preview", help="Read a local non-executable preview as JSON")
    sub.add_argument("proposal_id")
    for cmd in ("review", "approve"):
        sub = commands.add_parser(cmd)
        sub.add_argument("plan_id")
        if cmd == "approve":
            sub.add_argument("--dialog", action="store_true",
                             help="Xem và duyệt một kế hoạch trong hộp thoại cục bộ.")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.command == "targets":
            from servers.native_pipe import targets
            print(json.dumps({"targets": targets()}))
            return
        ctx = Project(args.root, args.project, args.mode, native=args.native)
        if args.command == "list-drafts":
            result = ctx.pasted_drafts()
        elif args.command == "release-draft":
            result = ctx.release_pasted(args.source_id, args.sha256)
        elif args.command == "add":
            check(ctx.mode != "mock_mode" and args.file.is_file() and not args.file.is_symlink(),
                  "IMPORT_DENIED")
            with args.file.open("rb") as f:
                raw = f.read(MAX_FILE + 1)
            ctx.put(args.file.suffix.lower()[1:], raw, args.id)
            result = {"asset_id": args.id, **ctx.inspect(args.id)}
        elif args.command == "export":
            check(ctx.mode != "mock_mode", "EXPORT_DENIED")
            check(args.file.suffix.lower() == "." + ctx.kind(args.id), "EXTENSION_MISMATCH")
            data = ctx.read(args.id)
            with args.file.open("xb") as f:
                f.write(data)
            result = ctx.inspect(args.id)
        elif args.command == "show-preview":
            check(ctx.mode == "plan_and_approve", "PLAN_MODE_REQUIRED")
            result = ctx.get("advisory", args.proposal_id)
            check(result["tool"] in runtime.ADVISORY and result["project"] == ctx.project
                  and result["executable"] is False and result["write_allowed"] is False
                  and result["sent"] is False, "INVALID_LOCAL_PREVIEW")
        elif args.command == "call":
            params = args.args
            if params.startswith("@"):
                params = Path(params[1:]).read_text(encoding="utf-8-sig")
            check(not args.name.startswith("submit_"), "USE_STDIO_FOR_BACKGROUND_JOBS")
            values = json.loads(params)
            if args.name.startswith(("result_", "job_")):
                check(args.name in runtime.registry(ctx.mode), "TOOL_NOT_ENABLED")
                msg = Hub(ctx).call({"name": args.name, "arguments": values})
                check(not msg["isError"], msg["content"][0]["text"])
                result = msg["structuredContent"]
            else:
                result = runtime.run(ctx, args.name, values)
        elif args.command == "approve" and args.dialog:
            from servers.review_dialog import approve_one
            result = approve_one(ctx, args.plan_id)
        else:
            result = plans.inspect_plan(ctx, args.plan_id)
            if args.command == "approve":
                check(sys.stdin.isatty(), "INTERACTIVE_REVIEW_REQUIRED")
                print(json.dumps(result, ensure_ascii=False, indent=2))
                if result["preview_truncated"]:
                    print("Chỉ hiển thị một phần. Xem toàn bộ report_id qua read_report trước khi duyệt.")
                print("\nSau khi soát toàn bộ kế hoạch, đối chiếu mã SHA-256 của kế hoạch này")
                print(result["plan_hash"])
                confirm = input("Đã kiểm tra nguồn và đích. Nhập đủ plan_hash để duyệt, Enter để từ chối > ")
                result = plans.approve(ctx, args.plan_id, confirm.strip())
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(runtime.safe_error(exc))


if __name__ == "__main__":
    main()
