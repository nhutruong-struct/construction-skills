using System;
using System.Linq;
using Autodesk.Revit.DB;
using static ConstructionSkills.Request;
using Rows = System.Collections.Generic.List<System.Collections.Generic.Dictionary<string, object>>;
using Record = System.Collections.Generic.Dictionary<string, object>;

namespace ConstructionSkills.Rvt
{
    internal static partial class Commands
    {
        // Even warnings are grounds to roll back an automated operation.
        private sealed class StopOnFailure : IFailuresPreprocessor
        {
            public FailureProcessingResult PreprocessFailures(FailuresAccessor failures)
            {
                return failures.GetFailureMessages().Count == 0
                    ? FailureProcessingResult.Continue
                    : FailureProcessingResult.ProceedWithRollBack;
            }
        }

        private static void Start(Transaction tx)
        {
            Check(tx.Start() == TransactionStatus.Started, "TRANSACTION_NOT_STARTED");
            var options = tx.GetFailureHandlingOptions().SetClearAfterRollback(true)
                .SetForcedModalHandling(true).SetFailuresPreprocessor(new StopOnFailure());
            tx.SetFailureHandlingOptions(options);
        }

        private static Rows Edit(Document doc, string action, Func<Record> apply)
        {
            using (var tx = new Transaction(doc, "Construction Skills · " + action))
            {
                Start(tx);
                try
                {
                    var receipt = apply();
                    Check(tx.Commit() == TransactionStatus.Committed, "COMMIT_NOT_CONFIRMED");
                    receipt.Add("committed", true);
                    receipt.Add("saved_by_bridge", false);
                    return One(receipt);
                }
                finally
                {
                    if (tx.GetStatus() == TransactionStatus.Started) tx.RollBack();
                }
            }
        }

        private static Rows MakeWall(Document doc, Request req)
        {
            req.Only("level_id", "type_id", "x1_mm", "y1_mm", "x2_mm", "y2_mm", "height_mm");
            var level = Lookup<Level>(doc, req, "level_id");
            var type = Lookup<WallType>(doc, req, "type_id");
            Check(type.Kind == WallKind.Basic, "BASIC_WALL_REQUIRED");
            Check(DesignOption.GetActiveDesignOptionId(doc) == ElementId.InvalidElementId,
                "EXIT_DESIGN_OPTION");
            var a = new XYZ(Units(req.Number("x1_mm")), Units(req.Number("y1_mm")), level.ProjectElevation);
            var b = new XYZ(Units(req.Number("x2_mm")), Units(req.Number("y2_mm")), level.ProjectElevation);
            double height = Units(req.Number("height_mm"));
            Check(height > doc.Application.ShortCurveTolerance && height <= Units(1000000) &&
                a.DistanceTo(b) > doc.Application.ShortCurveTolerance &&
                XYZ.IsWithinLengthLimits(a) && XYZ.IsWithinLengthLimits(b) &&
                XYZ.IsWithinLengthLimits(a + XYZ.BasisZ * height) &&
                XYZ.IsWithinLengthLimits(b + XYZ.BasisZ * height), "WALL_GEOMETRY_OUT_OF_RANGE");
            if (req.Stage == "preview")
                return One(Row("level", Short(level.Name), "wall_type", Short(type.Name),
                    "length_mm", Mm(a.DistanceTo(b)), "height_mm", Mm(height), "structural", false,
                    "active_workset", doc.GetWorksetTable().GetActiveWorksetId().IntegerValue));
            return Edit(doc, "wall", () =>
            {
                var wall = Wall.Create(doc, Line.CreateBound(a, b), type.Id, level.Id, height, 0, false, false);
                WallUtils.DisallowWallJoinAtEnd(wall, 0);
                WallUtils.DisallowWallJoinAtEnd(wall, 1);
                doc.Regenerate();
                var curve = (wall.Location as LocationCurve)?.Curve;
                Check(curve != null && curve.GetEndPoint(0).IsAlmostEqualTo(a) &&
                    curve.GetEndPoint(1).IsAlmostEqualTo(b) && wall.GetTypeId() == type.Id &&
                    wall.LevelId == level.Id &&
                    Math.Abs(wall.get_Parameter(BuiltInParameter.WALL_USER_HEIGHT_PARAM).AsDouble() - height) < 1e-7,
                    "WALL_READBACK_FAILED");
                return Row("id", wall.Id.Value, "uid", wall.UniqueId, "length_mm", Mm(curve.Length),
                    "type_id", type.Id.Value, "level_id", level.Id.Value);
            });
        }

        private static Rows ChangeText(Document doc, Request req)
        {
            req.Only("element_id", "guid", "value");
            var element = Lookup<Element>(doc, req, "element_id");
            Check(!(element is ElementType) && !element.Pinned &&
                  element.GroupId == ElementId.InvalidElementId && !(element is RevitLinkInstance),
                  "EDITABLE_UNGROUPED_INSTANCE_REQUIRED");
            Check(Guid.TryParseExact(req.Text("guid"), "D", out Guid guid), "BAD_SHARED_PARAMETER_GUID");
            var p = element.get_Parameter(guid);
            Check(SharedText(p) && p.Element.Id == element.Id && !p.IsReadOnly &&
                p.GetAssociatedGlobalParameter() == ElementId.InvalidElementId,
                "WRITABLE_SHARED_INSTANCE_TEXT_REQUIRED");
            if (doc.IsWorkshared)
                Check(WorksharingUtils.GetCheckoutStatus(doc, element.Id) != CheckoutStatus.OwnedByOtherUser,
                    "ELEMENT_OWNED_BY_OTHER_USER");
            var previous = p.AsString() ?? "";
            var next = req.Text("value");
            Check(!string.IsNullOrWhiteSpace(next) && next.Length <= 120 && previous.Length <= 120,
                "TEXT_BLANK_OR_TOO_LONG");
            Check(previous != next, "NO_CHANGE");
            if (req.Stage == "preview")
                return new Rows {
                    Row("id", element.Id.Value, "guid", guid.ToString("D"), "name", Short(p.Definition.Name)),
                    Row("before", previous), Row("after", next)
                };
            return Edit(doc, "parameter", () =>
            {
                Check(p.Set(next), "PARAMETER_SET_FAILED");
                doc.Regenerate();
                Check(element.get_Parameter(guid).AsString() == next, "PARAMETER_READBACK_FAILED");
                return Row("id", element.Id.Value, "guid", guid.ToString("D"), "value", next);
            });
        }

        private static bool Within(BoundingBoxUV sheet, Outline box)
        {
            return box.IsEmpty || (box.MinimumPoint.X >= sheet.Min.U && box.MinimumPoint.Y >= sheet.Min.V &&
                box.MaximumPoint.X <= sheet.Max.U && box.MaximumPoint.Y <= sheet.Max.V);
        }

        private static Rows MakeSheet(Document doc, Request req)
        {
            req.Only("number", "title", "titleblock_id", "view_id", "x_mm", "y_mm");
            string number = req.Text("number"), title = req.Text("title");
            Check(number.Trim() == number && number.Length > 0 && number.Length <= 50 &&
                title.Trim() == title && title.Length > 0 && title.Length <= 100 &&
                NamingUtils.IsValidName(number) && NamingUtils.IsValidName(title), "BAD_SHEET_DETAILS");
            using (var collector = new FilteredElementCollector(doc))
                Check(!collector.OfClass(typeof(ViewSheet)).Cast<ViewSheet>().Any(existing =>
                    string.Equals(existing.SheetNumber, number, StringComparison.OrdinalIgnoreCase)), "DUPLICATE_SHEET");
            var type = Lookup<FamilySymbol>(doc, req, "titleblock_id");
            Check(type.Category?.BuiltInCategory == BuiltInCategory.OST_TitleBlocks, "TITLE_BLOCK_TYPE_REQUIRED");
            var view = Lookup<View>(doc, req, "view_id");
            Check(!view.IsTemplate && view.CanBePrinted && !(view is ViewSheet) && !(view is ViewSchedule)
                && view.GetPlacementOnSheetStatus() == ViewPlacementOnSheetStatus.NotPlaced, "UNPLACED_VIEW_REQUIRED");
            var center = new XYZ(Units(req.Number("x_mm")), Units(req.Number("y_mm")), 0);
            Check(XYZ.IsWithinLengthLimits(center), "INVALID_POSITION");
            if (req.Stage == "preview")
                return One(Row("number", number, "title_block", Short(type.Name), "view_id", view.Id.Value,
                    "scale", view.Scale, "fit_check", "during_transaction"));
            return Edit(doc, "sheet", () =>
            {
                var sheet = ViewSheet.Create(doc, type.Id);
                sheet.SheetNumber = number;
                sheet.Name = title;
                doc.Regenerate();
                var originalBounds = sheet.Outline;
                Check(Viewport.CanAddViewToSheet(doc, sheet.Id, view.Id), "VIEW_NOT_PLACEABLE");
                var box = Viewport.Create(doc, sheet.Id, view.Id, center);
                doc.Regenerate();
                // Revit may return a nonzero box depth even for a placement at Z = 0.
                // Only paper X and Y were requested. Bounds and label checks are separate.
                var placed = box.GetBoxCenter();
                Check(box.ViewId == view.Id && box.SheetId == sheet.Id && sheet.SheetNumber == number
                    && sheet.Name == title && SheetPosition.Matches(center.X, center.Y, placed.X, placed.Y),
                    "SHEET_READBACK_FAILED");
                Check(Within(originalBounds, box.GetBoxOutline()) && Within(originalBounds, box.GetLabelOutline()),
                    "VIEWPORT_OUTSIDE_SHEET");
                return Row("sheet_id", sheet.Id.Value, "number", sheet.SheetNumber,
                    "viewport_id", box.Id.Value, "view_id", box.ViewId.Value,
                    "x_mm", Mm(placed.X), "y_mm", Mm(placed.Y));
            });
        }
    }
}
