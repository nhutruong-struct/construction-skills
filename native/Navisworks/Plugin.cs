using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading;
using System.Windows.Forms;
using Autodesk.Navisworks.Api;
using Autodesk.Navisworks.Api.Clash;
using Autodesk.Navisworks.Api.Plugins;
using Host = Autodesk.Navisworks.Api.Application;
using Rows = System.Collections.Generic.List<System.Collections.Generic.Dictionary<string, object>>;

namespace ConstructionSkills
{
    // The operator enables the bridge for exactly one document from the ribbon.
    [Plugin("ConstructionSkills.Navisworks", "CSVN", DisplayName = "Construction Skills",
        ToolTip = "Bật hoặc tắt kết nối cho tài liệu Navisworks Manage hiện hành.")]
    [AddInPlugin(AddInLocation.AddIn)]
    public sealed class NavisPlugin : AddInPlugin
    {
        private Session current;

        public override int Execute(params string[] parameters)
        {
            if (current != null)
            {
                Stop();
                MessageBox.Show("Đã ngắt kết nối.", "Construction Skills");
                return 0;
            }

            var document = Host.ActiveDocument;
            if (Host.Version.ApiMajor != 23 || Host.IsAutomated || document == null ||
                document.IsDisposed || document.IsClear || document.Models.Count == 0)
            {
                MessageBox.Show("Hãy mở mô hình trong Navisworks Manage 2026.", "Construction Skills");
                return 1;
            }

            try
            {
                current = new Session(document);
                current.Start();
            }
            catch
            {
                Stop();
                MessageBox.Show("Không thể kết nối. Kiểm tra phiên bản Manage 2026 và Clash Detective.",
                    "Construction Skills");
                return 1;
            }
            MessageBox.Show("Đã bật kết nối cho hồ sơ hiện hành. Nhấn lại để tắt.\nPID " +
                System.Diagnostics.Process.GetCurrentProcess().Id, "Construction Skills");
            return 0;
        }

        private void Stop()
        {
            var previous = current;
            current = null;
            previous?.Dispose();
        }

        protected override void OnUnloading()
        {
            Stop();
            base.OnUnloading();
        }
    }

    internal sealed class Session : IDisposable
    {
        private readonly Document document;
        private readonly DocumentClashTests tests;
        private readonly Control ui = new Control();
        private readonly BridgeServer server;
        private readonly string identity = Guid.NewGuid().ToString("N");
        private long revision;
        private volatile bool invalid;
        private bool subscribed;
        private const int MaxRows = 200;

        internal Session(Document doc)
        {
            document = doc;
            tests = doc.GetClash()?.TestsData ?? throw new InvalidOperationException("MANAGE_REQUIRED");
            // The control is created on Navisworks' UI thread, not the listener thread.
            var handle = ui.Handle;
            // BridgeServer keeps its processing gate through callback completion, even if
            // Navisworks pumps BeginInvoke during a clash run after the client times out.
            server = new BridgeServer("navisworks", a => ui.BeginInvoke(a), Fingerprint, Handle);
        }

        internal void Start()
        {
            subscribed = true;
            Host.ActiveDocumentChanging += Invalidate;
            document.FileNameChanged += Invalidate;
            document.Models.SceneLoaded += Invalidate;
            document.Models.CollectionChanged += Changed;
            document.Models.ModelTransformChanged += Changed;
            document.Models.ModelItemPropertiesChanged += Changed;
            document.FilesUpdated += Changed;
            document.FileSaved += Changed;
            document.UnitsChanged += Changed;
            document.ActiveSheetChanged += Changed;
            document.TransactionEnded += Changed;
            document.CurrentSelection.Changed += Changed;
            document.SelectionSets.Changed += Changed;
            tests.Changed += Changed;
            server.Start();
        }

        private void Changed(object sender, EventArgs args) => Interlocked.Increment(ref revision);
        private void Invalidate(object sender, EventArgs args) => invalid = true;

        public void Dispose()
        {
            invalid = true;
            server.Dispose();
            ui.Dispose();
            if (!subscribed) return;
            subscribed = false;
            Host.ActiveDocumentChanging -= Invalidate;
            if (document.IsDisposed) return;
            document.FileNameChanged -= Invalidate;
            document.Models.SceneLoaded -= Invalidate;
            document.Models.CollectionChanged -= Changed;
            document.Models.ModelTransformChanged -= Changed;
            document.Models.ModelItemPropertiesChanged -= Changed;
            document.FilesUpdated -= Changed;
            document.FileSaved -= Changed;
            document.UnitsChanged -= Changed;
            document.ActiveSheetChanged -= Changed;
            document.TransactionEnded -= Changed;
            document.CurrentSelection.Changed -= Changed;
            document.SelectionSets.Changed -= Changed;
            tests.Changed -= Changed;
        }

        private string Fingerprint()
        {
            // Host events count changes including edits with no change of item count.
            // Session identity rotates on reconnect even if a document name is reused.
            if (invalid || document.IsDisposed || !ReferenceEquals(document, Host.ActiveDocument) ||
                document.IsClear || document.Models.Count == 0)
                throw new InvalidOperationException("RECONNECT_DOCUMENT");
            if (document.IsActiveTransaction) throw new InvalidOperationException("DOCUMENT_BUSY");
            return string.Join("|", identity, Interlocked.Read(ref revision), document.Units,
                document.Models.Count, tests.Tests.Count, document.CurrentSelection.SelectedItems.Count);
        }

        private Rows Handle(Request request)
        {
            if (request.Action == "rerun")
            {
                request.Only("test_id");
                return Rerun(request);
            }
            if (request.Stage != "query") throw Request.Bad();
            switch (request.Action)
            {
                case "models":
                    request.Only();
                    return Models();
                case "selection":
                    request.Only();
                    return Selection();
                case "tests":
                    request.Only();
                    return Tests();
                case "results":
                    request.Only("test_id", "limit");
                    var limit = request.Integer("limit");
                    if (limit < 1 || limit >= MaxRows) throw Request.Bad();
                    return Results(Find(request.Text("test_id")), limit);
                default:
                    throw Request.Bad();
            }
        }

        // Report no file paths. Bound untrusted host labels before serializing rows.
        private static string Label(string value)
        {
            if (string.IsNullOrEmpty(value)) return "";
            int separator = Math.Max(value.LastIndexOf('\\'), value.LastIndexOf('/'));
            return new string(value.Skip(separator + 1).Where(c =>
                !char.IsControl(c) && !char.IsSurrogate(c) &&
                char.GetUnicodeCategory(c) != UnicodeCategory.Format).Take(48).ToArray());
        }

        private Rows Models()
        {
            var rows = new Rows();
            int count = document.Models.Count;
            for (int i = 0; i < Math.Min(MaxRows, count); ++i)
            {
                var model = document.Models[i];
                rows.Add(Request.Row("model_id", model.Guid.ToString("D"), "source_id",
                    model.SourceGuid.ToString("D"), "name", Label(model.RootItem.DisplayName),
                    "units", model.Units.ToString(), "total", count, "truncated", count > MaxRows));
            }
            return rows;
        }

        private Rows Selection()
        {
            var rows = new Rows();
            var items = document.CurrentSelection.SelectedItems;
            int count = items.Count;
            for (int i = 0; i < Math.Min(MaxRows, count); ++i)
            {
                var item = items[i];
                rows.Add(Request.Row("instance_id", item.InstanceGuid.ToString("D"),
                    "name", Label(item.DisplayName), "class", Label(item.ClassDisplayName),
                    "total", count, "truncated", count > MaxRows));
            }
            return rows;
        }

        private static string LastRun(ClashTest test) =>
            test.LastRun?.ToString("O", CultureInfo.InvariantCulture) ?? "";

        private Dictionary<string, object> TestInfo(ClashTest test, string origin)
        {
            return Request.Row("test_id", test.Guid.ToString("D"), "name", Label(test.DisplayName),
                "type", test.TestType.ToString(), "status", test.Status.ToString(),
                "last_run", LastRun(test), "top_level_items", test.Children.Count,
                "tolerance_raw", test.Tolerance, "document_units", document.Units.ToString(),
                "origin", origin);
        }

        private Rows Tests()
        {
            var rows = new Rows();
            int count = tests.Tests.Count;
            for (int i = 0; i < Math.Min(MaxRows, count); ++i)
            {
                var test = tests.Tests[i] as ClashTest;
                if (test == null) throw new InvalidOperationException("UNSUPPORTED_TEST_ITEM");
                var row = TestInfo(test, "saved");
                row.Add("total", count);
                row.Add("truncated", count > MaxRows);
                rows.Add(row);
            }
            return rows;
        }

        private ClashTest Find(string key)
        {
            if (!Guid.TryParseExact(key, "D", out Guid guid) || guid == Guid.Empty)
                throw new InvalidOperationException("INVALID_TEST_GUID");
            var test = tests.ResolveGuid(guid) as ClashTest;
            if (test == null || test.Guid != guid) throw new InvalidOperationException("TEST_NOT_FOUND");
            return test;
        }

        private static IEnumerable<ClashResult> Leaves(GroupItem parent, int depth = 0)
        {
            if (depth > 16) throw new InvalidOperationException("GROUP_DEPTH_LIMIT");
            foreach (SavedItem item in parent.Children)
            {
                if (item is ClashResult leaf) yield return leaf;
                else if (item is ClashResultGroup group)
                {
                    foreach (var child in Leaves(group, depth + 1)) yield return child;
                }
                else throw new InvalidOperationException("UNSUPPORTED_RESULT_ITEM");
            }
        }

        private Rows Results(ClashTest test, int limit)
        {
            var rows = new Rows();
            // Always reserve row 1 for context. Stored hits can be old or incomplete.
            var leaves = Leaves(test).Take(limit + 1).ToList();
            var summary = TestInfo(test, "saved");
            summary.Add("returned", Math.Min(leaves.Count, limit));
            summary.Add("truncated", leaves.Count > limit);
            rows.Add(summary);
            foreach (var leaf in leaves.Take(limit))
            {
                rows.Add(Request.Row("result_id", leaf.Guid.ToString("D"), "name", Label(leaf.DisplayName),
                    "status", leaf.Status.ToString(), "test_status", test.Status.ToString(),
                    "item_a", leaf.Item1?.InstanceGuid.ToString("D") ?? "",
                    "item_b", leaf.Item2?.InstanceGuid.ToString("D") ?? "",
                    "distance_raw", leaf.Distance, "document_units", document.Units.ToString(),
                    "origin", "saved", "truncated", leaves.Count > limit));
            }
            return rows;
        }

        private Rows Rerun(Request request)
        {
            if (request.Stage != "preview" && request.Stage != "execute") throw Request.Bad();
            if (!string.Equals(Path.GetExtension(document.FileName), ".nwf", StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("NWF_REQUIRED");

            var key = request.Text("test_id");
            string expected = Fingerprint();
            var test = Find(key);
            var countA = test.SelectionA.Selection.GetSelectedItems(document).Count;
            var countB = test.SelectionB.Selection.GetSelectedItems(document).Count;
            if (countA == 0 || countB == 0) throw new InvalidOperationException("EMPTY_CLASH_SELECTION");
            if (expected != Fingerprint()) throw new InvalidOperationException("STALE_DOCUMENT");
            if (request.Stage == "preview")
            {
                var row = TestInfo(test, "preview");
                row.Add("selected_a", countA);
                row.Add("selected_b", countB);
                row.Add("merge_composites", test.MergeComposites);
                row.Add("ignore_rules", test.IgnoreRules.Count);
                return new Rows { row };
            }

            // The shared bridge verifies the permit and checks revision again after
            // the operator confirms. Re-resolve the GUID after Navisworks updates it.
            var before = test.LastRun;
            tests.TestsRunTest(test);
            Interlocked.Increment(ref revision);
            var after = Find(key);
            if (!after.LastRun.HasValue || after.LastRun == before || after.Status != ClashTestStatus.Complete)
                throw new InvalidOperationException("CHECK_RERUN_OUTCOME");
            return new Rows { TestInfo(after, "rerun") };
        }
    }
}
