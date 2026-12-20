using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Autodesk.Revit.DB;
using static ConstructionSkills.Request;
using Rows = System.Collections.Generic.List<System.Collections.Generic.Dictionary<string, object>>;
using FilePath = System.IO.Path;

namespace ConstructionSkills.Rvt
{
    internal static partial class Commands
    {
        private static string NewFolder(string receipt)
        {
            string root = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            Check(!string.IsNullOrEmpty(root) && FilePath.IsPathRooted(root) && !root.StartsWith(@"\\"),
                "LOCAL_FOLDER_REQUIRED");
            foreach (var name in new[] { "ConstructionSkills", "Exports", receipt })
            {
                root = FilePath.Combine(root, name);
                if (name == receipt) Check(!Directory.Exists(root), "OUTPUT_EXISTS");
                var dir = Directory.CreateDirectory(root);
                Check((dir.Attributes & FileAttributes.ReparsePoint) == 0, "REPARSE_POINT_BLOCKED");
            }
            return root;
        }

        private static bool WriteFile(Document doc, View view, string format, string dir)
        {
            const string name = "export";
            var ids = new List<ElementId> { view.Id };
            if (format == "pdf")
            {
                using (var options = new PDFExportOptions { Combine = true, FileName = name })
                    return doc.Export(dir, ids, options);
            }
            if (format == "dwg")
            {
                using (var options = new DWGExportOptions { MergedViews = true })
                    return doc.Export(dir, name, ids, options);
            }
            // The IFC exporter requires an open transaction. Keep the file only.
            using (var options = new IFCExportOptions { FilterViewId = view.Id })
            using (var tx = new Transaction(doc, "Construction Skills · IFC"))
            {
                Start(tx);
                try { return doc.Export(dir, name + ".ifc", options); }
                finally
                {
                    Check(tx.GetStatus() == TransactionStatus.Started &&
                          tx.RollBack() == TransactionStatus.RolledBack, "CHECK_IFC_TRANSACTION");
                }
            }
        }

        private static Rows Export(Document doc, Request req)
        {
            req.Only("view_id", "format");
            var view = Lookup<View>(doc, req, "view_id");
            string format = req.Text("format");
            Check(format == "pdf" || format == "dwg" || format == "ifc", "BAD_EXPORT_FORMAT");
            Check(!view.IsTemplate && view.CanBePrinted && !view.IsTemporaryHideIsolateActive()
                  && !view.IsTemporaryViewPropertiesModeEnabled(), "PRINTABLE_PERMANENT_VIEW_REQUIRED");
            if (format == "ifc")
                Check(view is View3D && !((View3D)view).IsPerspective &&
                    OptionalFunctionalityUtils.IsIFCAvailable(), "IFC_REQUIRES_ORTHOGRAPHIC_3D_AND_EXPORTER");
            if (format == "dwg") Check(OptionalFunctionalityUtils.IsDWGExportAvailable(), "DWG_EXPORT_UNAVAILABLE");
            if (req.Stage == "preview")
                return One(Row("view_id", view.Id.Value, "view", Short(view.Name), "format", format,
                    "profile", "host_default", "scope", format == "ifc" ? "filter_by_view" : "one_view",
                    "staging", "new_local_folder"));

            string receipt = Guid.NewGuid().ToString("N");
            string dir = NewFolder(receipt);
            Check(WriteFile(doc, view, format, dir), "CHECK_PARTIAL_EXPORT");
            var files = new DirectoryInfo(dir).GetFiles();
            var targets = files.Where(f => string.Equals(f.Extension, "." + format,
                StringComparison.OrdinalIgnoreCase)).ToList();
            Check(targets.Count == 1 && targets[0].Length > 0 &&
                (targets[0].Attributes & FileAttributes.ReparsePoint) == 0, "CHECK_PARTIAL_EXPORT");
            using (var file = targets[0].OpenRead())
            using (var sha = SHA256.Create())
            {
                string digest = BitConverter.ToString(sha.ComputeHash(file)).Replace("-", "").ToLowerInvariant();
                return One(Row("receipt", receipt, "format", format, "bytes", file.Length,
                    "sha256", digest, "sidecars", files.Length - 1, "view_id", view.Id.Value));
            }
        }
    }
}
