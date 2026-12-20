// Test fixture, deliberately no reference to any CAD product.
using System;
using System.Collections.Concurrent;
using System.Threading;
using Rows = System.Collections.Generic.List<System.Collections.Generic.Dictionary<string, object>>;

namespace ConstructionSkills
{
    internal static class Program
    {
        private static int ui;
        internal static bool Legacy;
        private static int calls;
        private static int expiredConfirmations;
        private static int revision;
        private static readonly ManualResetEvent LateYes = new ManualResetEvent(false);
        private static readonly ManualResetEvent Release = new ManualResetEvent(false);

        // Only this test executable defines BRIDGE_SMOKE. No Autodesk assembly is loaded.
        internal static long ClaimTime(Request r, long now, long expires, ref long permitUntil)
        {
            if (r.Text("layer") == "SMOKE_CLAIM") return expires;
            if (r.Text("layer") == "SMOKE_PERMIT")
            {
                // Only the permit has expired. Keeping the request valid
                // makes each arm of the post-claim guard independently testable.
                permitUntil = expires - 1;
                return permitUntil;
            }
            return now;
        }

        internal static bool Confirm(string prompt, Request r)
        {
            Fingerprint();
            if (r.Action != "line" || !prompt.Contains("Construction Skills")) return false;
            if (r.Text("layer") == "SMOKE_CLAIM" || r.Text("layer") == "SMOKE_PERMIT"
                || r.Text("layer") == "SMOKE_QUICK" || r.Text("layer") == "SMOKE_FAILURE") return true;
            if (r.Text("layer") == "SMOKE_EXPIRED")
            {
                // Python sends Yes only after the listener reports REQUEST_EXPIRED.
                if (!LateYes.WaitOne(15000)) throw new InvalidOperationException("SMOKE_CONFIRM_TIMEOUT");
                ++expiredConfirmations;
                return true;
            }
            if (r.Text("layer") != "SMOKE_LATE" && r.Text("layer") != "SMOKE_WAIT") return false;
            Thread.Sleep(800); // longer than the independent 500 ms execution budget
            return true;
        }

        private static void CheckSheetPosition()
        {
            // Synthetic Revit 2024 regression. The viewport box sits 6 mm above the paper.
            var requested = (X: 420.5 / 304.8, Y: 297.0 / 304.8, Z: 0.0);
            var placed = (X: 420.49999999999994 / 304.8, Y: 297.0 / 304.8, Z: 6.0 / 304.8);
            bool Matches(double x, double y) => Rvt.SheetPosition.Matches(requested.X, requested.Y, x, y);
            if (requested.Z == placed.Z || !Matches(placed.X, placed.Y))
                throw new InvalidOperationException("CORRECT_PAPER_POSITION_REJECTED");
            if (Matches(placed.X + 2e-9, placed.Y) || Matches(placed.X, placed.Y - 2e-9)
                || Matches(placed.X + 8e-10, placed.Y + 8e-10) || Matches(double.NaN, placed.Y))
                throw new InvalidOperationException("INCORRECT_PAPER_POSITION_ACCEPTED");
        }

        private static string Fingerprint()
        {
            if (Thread.CurrentThread.ManagedThreadId != ui)
                throw new InvalidOperationException("WRONG_CALLBACK_THREAD");
            return "smoke-drawing-revision-" + Volatile.Read(ref revision);
        }

        private static Rows Handle(Request r)
        {
            Fingerprint();
            if (r.Stage == "query" && r.Action == "drawing")
            {
                r.Only();
                return new Rows { Request.Row("name", "Bản vẽ thử.dwg", "units", "Millimeters") };
            }
            if (r.Stage == "query" && r.Action == "layers")
            {
                r.Only("limit");
                return new Rows { Request.Row("late_yes", expiredConfirmations, "executions", calls) };
            }
            if (r.Stage == "preview" && r.Action == "line")
            {
                r.Only("layer", "x1", "y1", "x2", "y2");
                return new Rows { Request.Row("layer", r.Text("layer"),
                    "dx", r.Number("x2") - r.Number("x1"), "dy", r.Number("y2") - r.Number("y1")) };
            }
            if (r.Stage == "execute" && r.Action == "line")
            {
                ++calls;
                if (r.Text("layer") == "SMOKE_FAILURE") throw new InvalidOperationException("HOST_OPERATION_FAILED");
                if (r.Text("layer") == "SMOKE_WAIT" && !Release.WaitOne(10000))
                    throw new InvalidOperationException("SMOKE_RELEASE_TIMEOUT");
                if (r.Text("layer") != "SMOKE_QUICK") Thread.Sleep(200);
                return new Rows { Request.Row("simulated", true, "call", calls) };
            }
            throw new InvalidOperationException("SMOKE_UNSUPPORTED");
        }

        private static void Main(string[] args)
        {
            Legacy = args.Length == 1 && args[0] == "--legacy";
            bool busy = args.Length == 1 && args[0] == "--busy";
            bool cadBusy = args.Length == 1 && args[0] == "--cad-busy";
            CheckSheetPosition();
            ui = Thread.CurrentThread.ManagedThreadId;
            using (var callbacks = new BlockingCollection<Action>(8))
            using (var server = new BridgeServer(busy ? "revit" : "autocad", action =>
            {
                if (busy) throw new InvalidOperationException("REVIT_BUSY");
                if (cadBusy) throw new InvalidOperationException("AUTOCAD_BUSY");
                callbacks.Add(action);
            }, Fingerprint, Handle))
            {
                server.Start();
                // Stop automatically when the parent process closes its stdin pipe.
                new Thread(() =>
                {
                    string command;
                    while ((command = Console.ReadLine()) != null)
                    {
                        if (command == "release") Release.Set();
                        if (command == "late-yes") LateYes.Set();
                        if (command == "change") Interlocked.Increment(ref revision);
                    }
                    LateYes.Set();
                    Release.Set();
                    callbacks.CompleteAdding();
                }) { IsBackground = true }.Start();
                foreach (var action in callbacks.GetConsumingEnumerable()) action();
            }
        }
    }
}
