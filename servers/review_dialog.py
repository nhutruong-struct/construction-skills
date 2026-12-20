"""Optional local operator review for servers.local. No action is executed here."""
from datetime import datetime
import json
import sys
import time

from servers import plans
from servers.storage import check


_ACTIONS = {
    "wall": "Tạo tường", "sheet": "Tạo tờ và đặt khung nhìn",
    "parameter": "Sửa tham số", "export": "Xuất hồ sơ",
    "layer": "Tạo lớp", "line": "Vẽ đoạn thẳng", "rerun": "Chạy lại kiểm tra va chạm",
    "create": "Tạo bản sao trong kho", "withdraw": "Thu hồi bản sao trong kho",
}


def _display(data):
    # Render control and direction-changing characters as data, never as formatting.
    raw = json.dumps(data, indent=2, ensure_ascii=False)
    return "".join(c if c.isprintable() or c == "\n" else json.dumps(c)[1:-1] for c in raw)


def _review_text(plan_id, info):
    scope = info["scope"]
    native = scope.get("native")
    action = native["action"] if native else scope["action"]
    title = _ACTIONS.get(action, "Xem kế hoạch")
    if native:
        title += " · " + native["host"] + " · PID " + scope["target"].split("_")[1]
    items = [
        "Mã kế hoạch  " + plan_id,
        "Dự án  " + _display(scope["project"]),
        "Nguồn  " + _display(scope["source"] or (scope["target"] if native else "Không có tệp nguồn")),
        "Đích  " + _display(scope["target"]),
        "Công cụ  " + scope["review"]["tool"],
    ]
    if native:
        items.extend(["", "THÔNG SỐ THAO TÁC", _display(native["args"])])
    items.extend(["", "BÁO CÁO XEM TRƯỚC", _display(info["preview"]),
                  "", "PHẠM VI ĐẦY ĐỦ", _display(scope), "", "SHA-256", info["plan_hash"]])
    return title, "\n".join(items)


def _show(plan_id, info):
    try:
        import tkinter as tk
        from tkinter import ttk
        from tkinter.scrolledtext import ScrolledText
    except ImportError as exc:
        raise ValueError("DIALOG_UNAVAILABLE") from exc

    class ReviewWindow(tk.Tk):
        # Tk otherwise sources optional Python and Tcl profile files from HOME or cwd.
        def readprofile(self, baseName, className):
            pass

    try:
        root = ReviewWindow()
    except (tk.TclError, RuntimeError) as exc:
        raise ValueError("DIALOG_UNAVAILABLE") from exc

    accepted = False
    try:
        title, body = _review_text(plan_id, info)
        expires = info["scope"]["expires"]
        deadline = datetime.fromtimestamp(expires).astimezone().strftime("%H:%M:%S %d/%m/%Y %z")
        root.title("Construction Skills · Kiểm tra một kế hoạch")
        root.geometry(f"{min(840, root.winfo_screenwidth()-60)}x{min(720, root.winfo_screenheight()-100)}")
        panel = ttk.Frame(root, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=title, font=("Segoe UI", 15, "bold")).pack(anchor="w")
        ttk.Label(panel, text="Hết hạn lúc " + deadline).pack(anchor="w", pady=(2, 10))
        footer = ttk.Frame(panel)
        footer.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Label(footer, text="Chỉ duyệt kế hoạch này. Lệnh thực thi là bước riêng.",
                  wraplength=320).pack(side="left", fill="x", expand=True)
        view = ScrolledText(panel, wrap="char", padx=12, pady=10, font=("Consolas", 11),
                            relief="solid", borderwidth=1, background="white", foreground="#172b39")
        view.insert("1.0", body)
        view.configure(state="disabled")
        view.pack(expand=True, fill="both")

        def accept():
            nonlocal accepted
            accepted = time.time() < expires
            root.quit()

        def cancel(event=None):
            root.quit()
            return "break"

        def watch_expiry():
            if time.time() >= expires:
                cancel()
            else:
                root.after(500, watch_expiry)

        allow = ttk.Button(footer, text="Duyệt kế hoạch này", command=accept, takefocus=False)
        allow.pack(side="right", padx=(8, 0))
        reject = ttk.Button(footer, text="Từ chối", command=cancel)
        reject.pack(side="right")
        root.protocol("WM_DELETE_WINDOW", cancel)
        for key in ("<Escape>", "<Return>", "<KP_Enter>"):
            # Widget bindings precede class bindings that can invoke the focused button.
            allow.bind(key, cancel)
            root.bind(key, cancel)
        reject.focus_set()
        root.after(100, watch_expiry)
        root.mainloop()
    finally:
        root.destroy()
    return accepted


def approve_one(ctx, plan_id):
    """Only an explicit operator decision can approve the digest inspected before display."""
    check(sys.stdin and sys.stdout and sys.stdin.isatty() and sys.stdout.isatty(), "INTERACTIVE_REVIEW_REQUIRED")
    info = plans.inspect_plan(ctx, plan_id)
    check(not info["preview_truncated"], "REVIEW_TRUNCATED")
    digest, expires = info["plan_hash"], info["scope"]["expires"]
    check(time.time() < expires, "PLAN_EXPIRED")
    accepted = _show(plan_id, info)
    check(time.time() < expires, "PLAN_EXPIRED")
    check(accepted is True, "OPERATOR_DECLINED")
    # Revalidate the immutable digest, evidence, proposal and freshness under the original lock.
    return plans.approve(ctx, plan_id, digest)
