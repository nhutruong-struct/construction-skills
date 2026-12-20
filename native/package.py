"""Package four fresh Release builds on Windows. Read version resources without loading any adapter."""
import ctypes
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.4.0"
FILENAME = f"construction-skills-addins-v{VERSION}.zip"
BUNDLES = (
    # Archive folder, source project, bundle suffix, API series, relative DLL.
    ("AutoCAD2024", "AutoCAD", "AutoCAD2024", "R24.3", "Contents/ConstructionSkills.AutoCAD.dll"),
    ("AutoCAD2025", "AutoCAD", "AutoCAD2025", "R25.0", "Contents/ConstructionSkills.AutoCAD.dll"),
    ("Navisworks2026", "Navisworks", "Navisworks", "Nw23", "Contents/v23/ConstructionSkills.Navisworks.dll"),
)
README = rf"""Construction Skills · v{VERSION} · Add-in cho Windows x64 · Giao thức 2

Mở index.html trong bộ mã nguồn cùng phiên bản để xem cách cấu hình Hub, thử đọc và duyệt kế hoạch.
Gói này chỉ chứa các add-in. Kiểm tra nguồn, đối chiếu SHA256SUMS.txt rồi đóng ứng dụng trước khi cài.
Dùng đúng năm và phiên bản đã kiểm tra, giữ nguyên cấu hình bảo mật và tránh ghi đè bản đang dùng.

Revit 2024
Chép hai tệp trong Revit2024 vào %APPDATA%\Autodesk\Revit\Addins\2024.
Trên thẻ Add-Ins, chọn Connect Skills. Để ngắt, chọn Disconnect Skills.

AutoCAD 2024 hoặc 2025
Chọn đúng thư mục theo năm. Chép nguyên thư mục .bundle bên trong vào %APPDATA%\Autodesk\ApplicationPlugins.
Nhập CSBRIDGE trên bản vẽ cần kiểm tra. Dùng CSBRIDGEOFF để ngắt.

Navisworks Manage 2026
Chép nguyên thư mục .bundle trong Navisworks2026 vào %APPDATA%\Autodesk\ApplicationPlugins.
Tại Add-Ins, nhấn Construction Skills để bật hoặc tắt kết nối.

Hãy kiểm thử trên bản sao. Dùng python -m servers.local targets để xem PID, bắt đầu với read_only.
Chỉ duyệt khi đã kiểm tra tài liệu và thông số. Nếu mất kết nối khi ghi, kiểm tra ứng dụng trước khi xử lý tiếp.
"""


def project_path(relative):
    path = ROOT / relative
    if path.resolve() != path or not path.is_relative_to(ROOT):
        raise ValueError(f"Unexpected path or link: {relative}")
    return path


def file_version(path):
    """Read the numeric FileVersion from the PE version resource, never execute the DLL."""
    if os.name != "nt":
        raise ValueError("Verify Release DLLs on Windows")
    api = ctypes.WinDLL("version")
    size = api.GetFileVersionInfoSizeW(str(path), None)
    if not 0 < size <= 1024 * 1024:
        raise ValueError(f"Missing version resource: {path.name}")
    raw = ctypes.create_string_buffer(size)
    value = ctypes.POINTER(ctypes.c_uint32)()
    length = ctypes.c_uint()
    if (not api.GetFileVersionInfoW(str(path), 0, size, raw)
            or not api.VerQueryValueW(raw, "\\", ctypes.byref(value), ctypes.byref(length))
            or length.value < 52 or not value or value[0] != 0xFEEF04BD):
        raise ValueError(f"Invalid version resource: {path.name}")
    return value[2] >> 16, value[2] & 0xffff, value[3] >> 16, value[3] & 0xffff


def verify_version(path, version):
    if version != tuple(map(int, VERSION.split("."))) + (0,):
        raise ValueError(f"Wrong DLL version: {path.name}")


def verify_build(path, data):
    project = path.relative_to(ROOT / "native").parts[0]
    expected = "ConstructionSkills." + project
    target = b".NETCoreApp,Version=v8.0" if "ConstructionSkills.AutoCAD2025.bundle" in path.parts else (
        b".NETFramework,Version=v4.8")
    if (path.stem != expected or data[:2] != b"MZ" or expected.encode("ascii") not in data
            or target not in data):
        raise ValueError(f"Unexpected DLL: {path.name}")
    verify_version(path, file_version(path))
    # Deterministic .NET builds do not encode a wall-clock PE timestamp.
    # Require a local build at least as recent as its project and compiled sources.
    inputs = [project_path(f"native/{project}/{expected}.csproj")]
    for folder in (project, "Shared"):
        inputs.extend(project_path(p.relative_to(ROOT)) for p in project_path(f"native/{folder}").glob("*.cs"))
    if path.stat().st_mtime_ns < max(p.stat().st_mtime_ns for p in inputs):
        raise ValueError(f"Stale Release DLL, rebuild {project}")


def read(relative):
    path = project_path(relative)
    if not path.is_file() or not 0 < path.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError(f"Missing or invalid Release input: {relative}")
    data = path.read_bytes()
    if path.suffix == ".dll":
        verify_build(path, data)
        if path.read_bytes() != data:
            raise ValueError(f"DLL changed during verification: {relative}")
    return data


def collect():
    # Enumerate files explicitly. Never glob build folders containing third-party references.
    manifest = read("native/Revit/ConstructionSkills.addin")
    dll = "ConstructionSkills.Revit.dll"
    if ElementTree.fromstring(manifest).findtext("AddIn/Assembly") != dll:
        raise ValueError("Wrong Revit assembly name")
    payload = {
        "LICENSE": read("LICENSE"),
        "README.txt": README.encode("utf-8-sig"),
        "Revit2024/ConstructionSkills.addin": manifest,
        f"Revit2024/{dll}": read("native/Revit/bin/Release/net48/" + dll),
    }
    for host, project, bundle_id, series, module in BUNDLES:
        bundle = f"ConstructionSkills.{bundle_id}.bundle"
        folder = f"native/{project}/bin/Release/{bundle}"
        contents = read(folder + "/PackageContents.xml")
        root = ElementTree.fromstring(contents)
        runtime = root.find("Components/RuntimeRequirements")
        component = root.find("Components/ComponentEntry")
        if (root.get("AppVersion") != VERSION or runtime is None or component is None
                or runtime.get("SeriesMin") != series or runtime.get("SeriesMax") != series
                or component.get("ModuleName") != "./" + module):
            raise ValueError(f"Wrong version or file in {host} manifest")
        payload[f"{host}/{bundle}/PackageContents.xml"] = contents
        payload[f"{host}/{bundle}/{module}"] = read(f"{folder}/{module}")
    payload["SHA256SUMS.txt"] = "".join(
        f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(payload.items())
    ).encode("utf-8")
    return payload


def build():
    files = collect()
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, raw in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(stream) as check:
        if check.namelist() != sorted(files) or check.testzip() is not None:
            raise ValueError("Archive members or CRC differ")
        for name, raw in files.items():
            if check.read(name) != raw:
                raise ValueError(f"Archive content differs: {name}")
    return stream.getvalue()


def main():
    blob = build()
    dist = project_path("dist")
    dist.mkdir(exist_ok=True)
    output = project_path("dist/" + FILENAME)
    with NamedTemporaryFile(dir=dist, delete=False) as temp:
        temp.write(blob)
    Path(temp.name).replace(output)
    print(f"{sha256(blob).hexdigest()}  {FILENAME}")


if __name__ == "__main__":
    main()
