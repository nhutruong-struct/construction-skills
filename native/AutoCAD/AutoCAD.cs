using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;
using System.Threading;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using Autodesk.AutoCAD.Runtime;
using Acad = Autodesk.AutoCAD.ApplicationServices.Core.Application;
using Rows = System.Collections.Generic.List<System.Collections.Generic.Dictionary<string, object>>;

[assembly: ExtensionApplication(typeof(ConstructionSkills.AutoCAD.Plugin))]
[assembly: CommandClass(typeof(ConstructionSkills.AutoCAD.Plugin))]

namespace ConstructionSkills.AutoCAD
{
    // Neither loading the DLL nor opening another document implicitly pairs a drawing.
    public sealed class Plugin : IExtensionApplication
    {
        private static Session active;
        public void Initialize() { }
        public void Terminate() => Disconnect();

        [CommandMethod("CSBRIDGE", CommandFlags.Modal)]
        public static void Connect()
        {
            Document doc = Acad.DocumentManager.MdiActiveDocument;
            if (doc == null) return;
            if (active != null)
            {
                doc.Editor.WriteMessage("\nConstruction Skills: run CSBRIDGEOFF before binding a drawing again.");
                return;
            }
            try
            {
                active = new Session(doc);
                active.Start();
                doc.Editor.WriteMessage("\nConstruction Skills: bound to this drawing. Run CSBRIDGEOFF to disconnect.");
            }
            catch (System.Exception)
            {
                Disconnect();
                doc.Editor.WriteMessage("\nConstruction Skills: start failed. Check local bridge configuration.");
            }
        }

        [CommandMethod("CSBRIDGEOFF", CommandFlags.Modal)]
        public static void Disconnect()
        {
            var session = active;
            active = null;
            if (session != null) session.Dispose();
        }
    }

    internal sealed class Session : IDisposable
    {
        private readonly Document doc;
        private readonly Database db;
        private readonly string lifetime = Guid.NewGuid().ToString("N");
        private readonly ConcurrentQueue<Action> pending = new ConcurrentQueue<Action>();
        private readonly BridgeServer server;
        private long changes;
        private volatile bool stopped;
        private bool processing;

        internal Session(Document drawing)
        {
            doc = drawing;
            db = drawing.Database;
            server = new BridgeServer("autocad", Enqueue, Fingerprint, Handle);
        }

        internal void Start()
        {
            db.ObjectModified += Changed;
            db.ObjectAppended += Changed;
            db.ObjectErased += Erased;
            db.ObjectReappended += Changed;
            db.ObjectUnappended += Changed;
            Acad.DocumentManager.DocumentToBeDestroyed += Closing;
            Acad.Idle += Idle;
            server.Start();
        }

        private void Changed(object sender, ObjectEventArgs e) => Interlocked.Increment(ref changes);
        private void Erased(object sender, ObjectErasedEventArgs e) => Interlocked.Increment(ref changes);
        private void Closing(object sender, DocumentCollectionEventArgs e)
        {
            if (ReferenceEquals(e.Document, doc)) Plugin.Disconnect();
        }

        public void Dispose()
        {
            stopped = true;
            Acad.Idle -= Idle;
            Acad.DocumentManager.DocumentToBeDestroyed -= Closing;
            db.ObjectModified -= Changed;
            db.ObjectAppended -= Changed;
            db.ObjectErased -= Erased;
            db.ObjectReappended -= Changed;
            db.ObjectUnappended -= Changed;
            server.Dispose();
        }

        // The pipe worker never dereferences a Document, Database or ObjectId.
        private void Enqueue(Action action)
        {
            if (stopped || pending.Count >= 8) throw Error("AUTOCAD_BUSY");
            pending.Enqueue(action);
        }

        private void Idle(object sender, EventArgs e)
        {
            // MessageBox runs a nested message loop. Do not service a second request in it.
            if (stopped || processing || !pending.TryDequeue(out Action action)) return;
            processing = true;
            try { action(); }
            finally { processing = false; }
        }

        private static InvalidOperationException Error(string code) => new InvalidOperationException(code);

        private string Fingerprint()
        {
            if (stopped || !ReferenceEquals(Acad.DocumentManager.MdiActiveDocument, doc))
                throw Error("DRAWING_NOT_ACTIVE");
            if (!doc.Editor.IsQuiescent || !string.IsNullOrEmpty(doc.CommandInProgress))
                throw Error("AUTOCAD_BUSY");
            // The shared transport hashes this locally. A different drawing session or
            // a Save As changes the digest even when the geometry is unchanged.
            return string.Join("|", lifetime, doc.Name, db.TileMode, (int)db.Insunits,
                doc.IsReadOnly, Interlocked.Read(ref changes));
        }

        private Rows Handle(Request req)
        {
            string before = Fingerprint();
            bool commit = req.Stage == "execute";
            bool write = req.Action == "layer" || req.Action == "line";
            if (write ? (!commit && req.Stage != "preview") : req.Stage != "query")
                throw Error("BAD_STAGE");
            if (write && doc.IsReadOnly) throw Error("DRAWING_READ_ONLY");
            using (var guard = commit ? doc.LockDocument() : null)
            {
                if (before != Fingerprint()) throw Error("DRAWING_CHANGED");
                using (Transaction tx = db.TransactionManager.StartTransaction())
                {
                    Rows rows;
                    switch (req.Action)
                    {
                        case "drawing":
                            req.Only();
                            rows = new Rows { Request.Row("name", Short(Path.GetFileName(doc.Name) ?? ""),
                                "units", db.Insunits.ToString(), "insunits", (int)db.Insunits,
                                "model_tab", db.TileMode, "read_only", doc.IsReadOnly,
                                "layer", Short(((LayerTableRecord)tx.GetObject(db.Clayer, OpenMode.ForRead)).Name)) };
                            break;
                        case "layers":
                        case "entities":
                            rows = ReadObjects(req, tx);
                            break;
                        case "layer":
                            rows = AddLayer(req, tx, commit);
                            break;
                        case "line":
                            rows = AddLine(req, tx, commit);
                            break;
                        default: throw Error("UNSUPPORTED_ACTION");
                    }
                    // First mutation only after stage, consent, revision and drawing lock.
                    // A failure before commit disposes the open transaction and rolls it back.
                    if (commit) tx.Commit();
                    return rows;
                }
            }
        }

        private static string Short(string value)
        {
            if (value.Length <= 80) return value;
            int end = char.IsHighSurrogate(value[78]) ? 78 : 79;
            return value.Substring(0, end) + "…";
        }

        private Rows ReadObjects(Request req, Transaction tx)
        {
            bool layers = req.Action == "layers";
            if (layers) req.Only("limit");
            else req.Only("layer", "limit");
            int limit = req.Integer("limit");
            if (limit < 1 || limit > 199) throw Error("BAD_LIMIT");
            var table = (LayerTable)tx.GetObject(db.LayerTableId, OpenMode.ForRead);
            string filter = layers ? "*" : req.Text("layer");
            if (filter != "*" && !table.Has(filter)) throw Error("LAYER_NOT_FOUND");
            ObjectId layerId = filter == "*" ? ObjectId.Null : table[filter];
            var model = (BlockTableRecord)tx.GetObject(SymbolUtilityServices.GetBlockModelSpaceId(db), OpenMode.ForRead);
            var result = new Rows();
            var timer = Stopwatch.StartNew();
            int visited = 0;
            bool truncated = false;
            System.Collections.IEnumerable objects = layers ? (System.Collections.IEnumerable)table : model;
            foreach (ObjectId id in objects)
            {
                // Bound both the number opened and elapsed time for sparse filters.
                if (visited >= 10000 || timer.ElapsedMilliseconds > 500)
                {
                    truncated = true;
                    break;
                }
                if (id.IsErased) continue;
                ++visited;
                var obj = tx.GetObject(id, OpenMode.ForRead);
                if (!layers && !layerId.IsNull && ((Entity)obj).LayerId != layerId) continue;
                if (result.Count == limit) { truncated = true; break; }
                if (layers)
                {
                    var l = (LayerTableRecord)obj;
                    result.Add(Request.Row("handle", id.Handle.ToString(), "name", Short(l.Name),
                        "color", (int)l.Color.ColorIndex, "locked", l.IsLocked, "off", l.IsOff,
                        "frozen", l.IsFrozen, "xref", l.IsDependent));
                }
                else
                {
                    var ent = (Entity)obj;
                    var row = Request.Row("handle", id.Handle.ToString(), "type", Short(id.ObjectClass.DxfName ?? ent.GetType().Name),
                        "layer", Short(ent.Layer), "color", (int)ent.ColorIndex);
                    if (ent is Line line)
                    {
                        row["x1"] = line.StartPoint.X; row["y1"] = line.StartPoint.Y; row["z1"] = line.StartPoint.Z;
                        row["x2"] = line.EndPoint.X; row["y2"] = line.EndPoint.Y; row["z2"] = line.EndPoint.Z;
                    }
                    result.Add(row);
                }
            }
            result.Insert(0, Request.Row("scope", layers ? "layers" : "top_level_model_space",
                "units", db.Insunits.ToString(), "count", result.Count, "truncated", truncated));
            return result;
        }

        private static string LayerName(string value)
        {
            if (string.IsNullOrWhiteSpace(value) || value.Length > 100 || value != value.Trim()
                || value.IndexOf('|') >= 0 || value.Equals("DEFPOINTS", StringComparison.OrdinalIgnoreCase))
                throw Error("INVALID_LAYER_NAME");
            foreach (char ch in value)
            {
                if (char.IsControl(ch) || char.GetUnicodeCategory(ch) == System.Globalization.UnicodeCategory.Format)
                    throw Error("INVALID_LAYER_NAME");
            }
            try { SymbolUtilityServices.ValidateSymbolName(value, false); }
            catch (Autodesk.AutoCAD.Runtime.Exception) { throw Error("INVALID_LAYER_NAME"); }
            return value;
        }

        private Rows AddLayer(Request req, Transaction tx, bool commit)
        {
            req.Only("name", "color");
            string name = LayerName(req.Text("name"));
            int color = req.Integer("color");
            if (color < 1 || color > 255) throw Error("INVALID_ACI");
            var table = (LayerTable)tx.GetObject(db.LayerTableId, commit ? OpenMode.ForWrite : OpenMode.ForRead);
            if (table.Has(name)) throw Error("LAYER_EXISTS");
            if (!commit) return new Rows { Request.Row("create_layer", name, "aci", color) };
            using (var record = new LayerTableRecord())
            {
                record.Name = name;
                record.Color = Autodesk.AutoCAD.Colors.Color.FromColorIndex(
                    Autodesk.AutoCAD.Colors.ColorMethod.ByAci, (short)color);
                ObjectId id = table.Add(record);
                tx.AddNewlyCreatedDBObject(record, true);
                if (record.Name != name || record.Color.ColorIndex != color) throw Error("LAYER_NOT_VERIFIED");
                return new Rows { Request.Row("created_layer", name, "aci", color, "handle", id.Handle.ToString()) };
            }
        }

        private static double Coordinate(double value)
        {
            if (double.IsNaN(value) || Math.Abs(value) > 1e9) throw Error("BAD_COORDINATE");
            return value;
        }

        private Rows AddLine(Request req, Transaction tx, bool commit)
        {
            req.Only("layer", "x1", "y1", "x2", "y2");
            if (!db.TileMode) throw Error("MODEL_TAB_REQUIRED");
            if ((int)db.Insunits == 0) throw Error("DRAWING_UNITS_UNSET");
            string name = LayerName(req.Text("layer"));
            var table = (LayerTable)tx.GetObject(db.LayerTableId, OpenMode.ForRead);
            if (!table.Has(name)) throw Error("LAYER_NOT_FOUND");
            var layer = (LayerTableRecord)tx.GetObject(table[name], OpenMode.ForRead);
            if (layer.IsLocked || layer.IsFrozen || layer.IsOff || layer.IsDependent)
                throw Error("LAYER_UNAVAILABLE");
            var p = new Point3d(Coordinate(req.Number("x1")), Coordinate(req.Number("y1")), 0);
            var q = new Point3d(Coordinate(req.Number("x2")), Coordinate(req.Number("y2")), 0);
            if (p.IsEqualTo(q)) throw Error("ZERO_LENGTH");
            var result = Request.Row("layer", name, "units", db.Insunits.ToString(), "coordinate_system", "WCS",
                "x1", p.X, "y1", p.Y, "x2", q.X, "y2", q.Y, "z", 0);
            if (commit)
            {
                var model = (BlockTableRecord)tx.GetObject(SymbolUtilityServices.GetBlockModelSpaceId(db), OpenMode.ForWrite);
                using (var line = new Line(p, q))
                {
                    line.SetDatabaseDefaults(db);
                    line.LayerId = layer.ObjectId;
                    ObjectId id = model.AppendEntity(line);
                    tx.AddNewlyCreatedDBObject(line, true);
                    if (!line.StartPoint.IsEqualTo(p) || !line.EndPoint.IsEqualTo(q) || line.LayerId != layer.ObjectId)
                        throw Error("LINE_NOT_VERIFIED");
                    result["handle"] = id.Handle.ToString();
                }
            }
            return new Rows { result };
        }
    }
}
