using System;
using System.Reflection;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;

namespace ConstructionSkills.Rvt
{
    public sealed class Host : IExternalApplication
    {
        internal static Host Active { get; private set; }
        private PushButton button;
        private Handler listener;
        private long version;
        internal long Version => version;

        public Result OnStartup(UIControlledApplication app)
        {
            if (app.ControlledApplication.VersionNumber != "2024") return Result.Failed;
            var panel = app.CreateRibbonPanel("Construction Skills");
            button = (PushButton)panel.AddItem(new PushButtonData("CS.Revit.Connect",
                "Connect\nSkills", Assembly.GetExecutingAssembly().Location, typeof(Toggle).FullName));
            // A conservative session counter also invalidates previews on switching away and back.
            app.ControlledApplication.DocumentChanged += OnChange;
            app.ControlledApplication.DocumentClosing += OnChange;
            app.ControlledApplication.DocumentSavedAs += OnChange;
            app.SelectionChanged += OnChange;
            app.ViewActivated += OnChange;
            Active = this;
            return Result.Succeeded;
        }

        private void OnChange(object sender, EventArgs args) => version++;

        internal void ToggleConnection(UIDocument selected)
        {
            if (listener != null)
            {
                listener.Dispose();
                listener = null;
                button.ItemText = "Connect\nSkills";
                return;
            }
            if (selected == null || !selected.Document.IsValidObject)
                throw new InvalidOperationException("NO_ACTIVE_DOCUMENT");
            var next = new Handler(this, selected.Document);
            try { next.Start(); }
            catch { next.Dispose(); throw; }
            listener = next;
            button.ItemText = "Disconnect\nSkills";
        }

        public Result OnShutdown(UIControlledApplication app)
        {
            Active = null;
            listener?.Dispose();
            listener = null;
            app.ControlledApplication.DocumentChanged -= OnChange;
            app.ControlledApplication.DocumentClosing -= OnChange;
            app.ControlledApplication.DocumentSavedAs -= OnChange;
            app.SelectionChanged -= OnChange;
            app.ViewActivated -= OnChange;
            return Result.Succeeded;
        }
    }

    [Transaction(TransactionMode.Manual)]
    public sealed class Toggle : IExternalCommand
    {
        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            try
            {
                Host.Active.ToggleConnection(data.Application.ActiveUIDocument);
                return Result.Succeeded;
            }
            catch
            {
                message = "Không thể đổi trạng thái Construction Skills. Kiểm tra phiên Revit và thử lại.";
                return Result.Failed;
            }
        }
    }

    internal sealed class Handler : IExternalEventHandler, IDisposable
    {
        private readonly Host host;
        private readonly object gate = new object();
        private readonly string session = Guid.NewGuid().ToString("N");
        private ExternalEvent signal;
        private BridgeServer bridge;
        private Action pending;
        private UIApplication context;

        private readonly Document bound;
        internal Handler(Host host, Document bound) { this.host = host; this.bound = bound; }

        internal void Start()
        {
            signal = ExternalEvent.Create(this);
            bridge = new BridgeServer("revit", Enqueue, Fingerprint, req => Commands.Run(Current(), req));
            bridge.Start();
        }

        // Only Raise() crosses threads. Document and selection access happens in Execute.
        private void Enqueue(Action job)
        {
            lock (gate)
            {
                if (signal == null || pending != null) throw new InvalidOperationException("REVIT_BUSY");
                pending = job;
                try
                {
                    if (signal.Raise() != ExternalEventRequest.Accepted)
                        throw new InvalidOperationException("REVIT_BUSY");
                }
                catch { pending = null; throw; }
            }
        }

        private UIDocument Current()
        {
            var ui = context?.ActiveUIDocument;
            if (ui == null || !ui.Document.IsValidObject || ui.ActiveView == null)
                throw new InvalidOperationException("NO_ACTIVE_DOCUMENT");
            if (!bound.IsValidObject || !bound.Equals(ui.Document))
                throw new InvalidOperationException("DOCUMENT_SWITCHED");
            return ui;
        }

        private string Fingerprint()
        {
            var ui = Current();
            // The original document must still be valid. Reopening requires a new connection.
            var doc = ui.Document;
            return session + ":" + doc.GetHashCode() + ":" + host.Version + ":" + ui.ActiveView.UniqueId
                + ":" + doc.GetWorksetTable().GetActiveWorksetId().IntegerValue;
        }

        public string GetName() => "Construction Skills";
        public void Execute(UIApplication app)
        {
            Action job;
            lock (gate) { job = pending; pending = null; }
            if (job == null) return;
            context = app;
            try { job(); }
            finally { context = null; }
        }

        public void Dispose()
        {
            lock (gate)
            {
                pending = null;
                signal?.Dispose();
                signal = null;
            }
            bridge?.Dispose();
            bridge = null;
        }
    }
}
