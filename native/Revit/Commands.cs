using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using static ConstructionSkills.Request;
using Rows = System.Collections.Generic.List<System.Collections.Generic.Dictionary<string, object>>;
using Record = System.Collections.Generic.Dictionary<string, object>;

namespace ConstructionSkills.Rvt
{
    internal static partial class Commands
    {
        internal static Rows Run(UIDocument ui, Request req)
        {
            var doc = ui.Document;
            if (req.Stage == "query")
            {
                switch (req.Action)
                {
                    case "view":
                        req.Only();
                        var view = ui.ActiveView;
                        return One(Row("version", "2024", "view_id", view.Id.Value, "view", Short(view.Name),
                            "kind", view.ViewType.ToString(), "scale", view.Scale,
                            "level_id", view.GenLevel?.Id.Value, "workshared", doc.IsWorkshared,
                            "family", doc.IsFamilyDocument, "read_only", doc.IsReadOnly));
                    case "selection":
                        req.Only();
                        return Page(ui.Selection.GetElementIds().Select(id => doc.GetElement(id))
                            .Where(e => e != null).Select(Describe), 199);
                    case "category":
                    case "types":
                        return Query(doc, req);
                    case "shared":
                        return Shared(doc, req);
                    case "links":
                        req.Only();
                        using (var list = new FilteredElementCollector(doc))
                            return Page(list.OfClass(typeof(RevitLinkInstance)).Cast<RevitLinkInstance>().Select(Link), 199);
                    default: throw new InvalidOperationException("UNSUPPORTED_ACTION");
                }
            }
            Check(req.Stage == "preview" || req.Stage == "execute", "BAD_STAGE");
            Check(!doc.IsFamilyDocument && !doc.IsLinked && !doc.IsReadOnly && !doc.IsModifiable,
                "PROJECT_NOT_EDITABLE");
            switch (req.Action)
            {
                case "wall": return MakeWall(doc, req);
                case "parameter": return ChangeText(doc, req);
                case "sheet": return MakeSheet(doc, req);
                case "export": return Export(doc, req);
                default: throw new InvalidOperationException("UNSUPPORTED_ACTION");
            }
        }

        private static void Check(bool condition, string code)
        {
            if (!condition) throw new InvalidOperationException(code);
        }

        private static Rows One(Record result) => new Rows { result };
        private static Rows Page(IEnumerable<Record> items, int limit)
        {
            var result = items.Take(limit + 1).ToList();
            if (result.Count > limit) result[limit] = Row("truncated", true, "returned", limit);
            return result;
        }

        private static string Short(string text)
        {
            if (string.IsNullOrEmpty(text)) return "";
            var clean = new string(text.Where(c => !char.IsControl(c)).Take(65).ToArray());
            if (clean.Length <= 64) return clean;
            return clean.Substring(0, char.IsHighSurrogate(clean[63]) ? 63 : 64) + "…";
        }

        private static T Lookup<T>(Document doc, Request req, string key) where T : Element
        {
            int id = req.Integer(key);
            Check(id > 0, "INVALID_ELEMENT_ID");
            return doc.GetElement(new ElementId((long)id)) as T
                ?? throw new InvalidOperationException("ELEMENT_MISSING_OR_WRONG_TYPE");
        }

        private static double Units(double mm)
        {
            Check(!double.IsNaN(mm) && !double.IsInfinity(mm), "INVALID_LENGTH");
            return UnitUtils.ConvertToInternalUnits(mm, UnitTypeId.Millimeters);
        }

        private static double Mm(double length) =>
            Math.Round(UnitUtils.ConvertFromInternalUnits(length, UnitTypeId.Millimeters), 3);

        private static Rows Query(Document doc, Request req)
        {
            req.Only("category", "limit");
            var category = req.Text("category");
            int limit = req.Integer("limit");
            Check(limit >= 1 && limit <= 199, "BAD_LIMIT");
            BuiltInCategory id;
            if (!category.StartsWith("OST_", StringComparison.Ordinal)
                || !Enum.TryParse(category, false, out id) || id.ToString() != category)
                throw new InvalidOperationException("BAD_CATEGORY");
            using (var result = new FilteredElementCollector(doc))
            {
                result.OfCategory(id);
                if (req.Action == "types") result.WhereElementIsElementType();
                else result.WhereElementIsNotElementType();
                return Page(result.Select(Describe), limit);
            }
        }

        private static Record Describe(Element e)
        {
            var row = Row("id", e.Id.Value, "uid", e.UniqueId, "name", Short(e.Name),
                "category", e.Category?.BuiltInCategory.ToString(), "type_id", e.GetTypeId().Value,
                "level_id", e.LevelId.Value, "host_id", (e as FamilyInstance)?.Host?.Id.Value);
            if (e is Level level) row.Add("elevation_mm", Mm(level.ProjectElevation));
            if (e is WallType wall) row.Add("kind", wall.Kind.ToString());
            if (e is FamilySymbol symbol) row.Add("family", Short(symbol.FamilyName));
            if (e is View view)
            {
                row.Add("kind", view.ViewType.ToString());
                row.Add("template", view.IsTemplate);
                if (view is ViewSheet sheet) row.Add("number", Short(sheet.SheetNumber));
            }
            return row;
        }

        private static Record Link(RevitLinkInstance link)
        {
            var t = link.GetTotalTransform();
            return Row("id", link.Id.Value, "type_id", link.GetTypeId().Value, "loaded", link.GetLinkDocument() != null,
                "x_mm", Mm(t.Origin.X), "y_mm", Mm(t.Origin.Y), "z_mm", Mm(t.Origin.Z),
                "xx", t.BasisX.X, "xy", t.BasisX.Y, "xz", t.BasisX.Z,
                "yx", t.BasisY.X, "yy", t.BasisY.Y, "yz", t.BasisY.Z,
                "zx", t.BasisZ.X, "zy", t.BasisZ.Y, "zz", t.BasisZ.Z);
        }

        private static bool SharedText(Parameter p) =>
            p != null && p.IsShared && p.StorageType == StorageType.String &&
            p.Definition.GetDataType() == SpecTypeId.String.Text;

        private static Rows Shared(Document doc, Request req)
        {
            req.Only("element_id");
            var e = Lookup<Element>(doc, req, "element_id");
            return Page(e.Parameters.Cast<Parameter>().Where(SharedText)
                .Select(p => Row("element_id", e.Id.Value, "guid", p.GUID.ToString("D"),
                    "name", Short(p.Definition.Name), "value", Short(p.AsString()),
                    "read_only", p.IsReadOnly, "type_parameter", e is ElementType)), 199);
        }
    }
}
