// Shared source compiled into each desktop add-in. One stream per request.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Pipes;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
#if NETFRAMEWORK
using System.Security.AccessControl;
using System.Security.Principal;
using System.Web.Script.Serialization;
#else
using System.Text.Json;
#endif

namespace ConstructionSkills
{
    public sealed class Request
    {
        public string Stage { get; internal set; }
        public string Action { get; internal set; }
        public Dictionary<string, object> Args { get; internal set; }

        public static Dictionary<string, object> Row(params object[] pairs)
        {
            var d = new Dictionary<string, object>();
            for (int i = 0; i < pairs.Length; i += 2) d.Add((string)pairs[i], pairs[i + 1]);
            return d;
        }

        public void Only(params string[] fields)
        {
            if (Args.Count != fields.Length || !fields.All(Args.ContainsKey)) throw Bad();
        }
        internal static InvalidOperationException Bad() { return new InvalidOperationException("BAD_ARGUMENTS"); }
        internal object Get(string k)
        {
            object o;
            if (!Args.TryGetValue(k, out o) || o == null) throw Bad();
            return o;
        }
        public string Text(string k)
        {
            string v = Get(k) as string;
            if (v == null || v.Length > 512 || v.Any(c => char.IsControl(c) ||
                char.GetUnicodeCategory(c) == UnicodeCategory.Format)) throw Bad();
            return v;
        }
        public int Integer(string k)
        {
            object v = Get(k);
            if (!(v is int) && !(v is long)) throw Bad();
            return Convert.ToInt32(v, CultureInfo.InvariantCulture);
        }
        public double Number(string k)
        {
            object v = Get(k);
            if (!(v is int || v is long || v is decimal || v is double)) throw Bad();
            double n = Convert.ToDouble(v, CultureInfo.InvariantCulture);
            if (double.IsInfinity(n) || double.IsNaN(n)) throw Bad();
            return n;
        }
        public bool Flag(string k) { return (bool)Get(k); }
    }

    public sealed class BridgeServer : IDisposable
    {
        private readonly string host, session = Guid.NewGuid().ToString("N");
        private readonly int pid = Process.GetCurrentProcess().Id;
        private readonly Action<Action> enqueue;
        private readonly Func<string> fingerprint;
        private readonly Func<Request, List<Dictionary<string, object>>> handle;
        private readonly Dictionary<string, Tuple<string, long>> permits = new Dictionary<string, Tuple<string, long>>();
        private sealed class Receipt
        {
            internal string Revision, Action, Response;
            internal long Until = long.MaxValue;
        }
        private readonly Dictionary<string, Receipt> receipts = new Dictionary<string, Receipt>();
        // Each preview reserves space for a pending confirmation or a refusal.
        // Only a command that passes the final checks enters execution history.
        private readonly Dictionary<string, Receipt> beforeExecution = new Dictionary<string, Receipt>();
        private readonly object history = new object();
        private const int Capacity = 64;
        private int processing;
        private const int ConfirmSeconds = 120;
        private const int ProtocolVersion = 2;
#if BRIDGE_SMOKE
        private const int ExecuteMilliseconds = 500;
#else
        private const int ExecuteMilliseconds = 120000;
#endif
        private volatile bool stopped;
        private NamedPipeServerStream active;
        private readonly object sync = new object();
        private Thread listener;
        private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);

        public BridgeServer(string host, Action<Action> enqueue, Func<string> fingerprint,
                            Func<Request, List<Dictionary<string, object>>> handle)
        {
            this.host = host;
            this.enqueue = enqueue;
            this.fingerprint = fingerprint;
            this.handle = handle;
        }

        private NamedPipeServerStream Open()
        {
            string name = "ConstructionSkills.v1." + host + "." + pid;
#if NETFRAMEWORK
            var acl = new PipeSecurity();
            acl.SetAccessRuleProtection(true, false);
            acl.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.NetworkSid, null),
                PipeAccessRights.FullControl, AccessControlType.Deny));
            acl.AddAccessRule(new PipeAccessRule(WindowsIdentity.GetCurrent().User,
                PipeAccessRights.FullControl, AccessControlType.Allow));
            return new NamedPipeServerStream(name, PipeDirection.InOut, 1, PipeTransmissionMode.Byte,
                PipeOptions.Asynchronous, 16384, 16384, acl);
#else
            // Refuse remote logons as well as other desktop users.
            var acl = new PipeSecurity();
            acl.SetAccessRuleProtection(true, false);
            acl.AddAccessRule(new PipeAccessRule(new System.Security.Principal.SecurityIdentifier(
                System.Security.Principal.WellKnownSidType.NetworkSid, null), PipeAccessRights.FullControl,
                System.Security.AccessControl.AccessControlType.Deny));
            acl.AddAccessRule(new PipeAccessRule(System.Security.Principal.WindowsIdentity.GetCurrent().User,
                PipeAccessRights.FullControl, System.Security.AccessControl.AccessControlType.Allow));
            return NamedPipeServerStreamAcl.Create(name, PipeDirection.InOut, 1, PipeTransmissionMode.Byte,
                PipeOptions.Asynchronous, 16384, 16384, acl);
#endif
        }

        public void Start()
        {
            lock (sync)
            {
                if (listener != null || stopped) throw new InvalidOperationException("BRIDGE_ALREADY_STARTED");
                active = Open();
                listener = new Thread(Listen) { IsBackground = true, Name = "Construction Skills" };
                listener.Start();
            }
        }
        public void Dispose()
        {
            lock (sync) { stopped = true; if (active != null) active.Dispose(); }
        }
        private static byte[] Read(Stream pipe, int length)
        {
            if (length < 1 || length > 16384) throw Request.Bad();
            var b = new byte[length];
            for (int p = 0; p < length;)
            {
                int n = pipe.Read(b, p, length - p);
                if (n == 0) throw new EndOfStreamException();
                p += n;
            }
            return b;
        }
        private void Listen()
        {
            while (!stopped)
            {
                NamedPipeServerStream pipe;
                lock (sync)
                {
                    if (stopped) return;
                    pipe = active;
                }
                try
                {
                    pipe.WaitForConnection();
                    using (var timeout = new System.Threading.Timer(_ => pipe.Dispose(), null, 5000, Timeout.Infinite))
                    {
                        var bytes = Read(pipe, BitConverter.ToInt32(Read(pipe, 4), 0));
                        timeout.Change(Timeout.Infinite, Timeout.Infinite);
                        byte[] response = Utf8.GetBytes(Dispatch(Utf8.GetString(bytes)));
                        if (response.Length > 512 * 1024) throw Request.Bad();
                        timeout.Change(5000, Timeout.Infinite);
                        pipe.Write(BitConverter.GetBytes(response.Length), 0, 4);
                        pipe.Write(response, 0, response.Length);
                        pipe.Flush();
                    }
                }
                catch (Exception) { /* Closed host, broken pipe or invalid frame. Never replay. */ }
                finally { pipe.Dispose(); }
                lock (sync)
                {
                    if (stopped) return;
                    try { active = Open(); }
                    catch { stopped = true; }
                }
            }
        }

#if NETFRAMEWORK
        private static string Json(object val) { return new JavaScriptSerializer().Serialize(val); }
        private static Dictionary<string, object> Parse(string data)
        {
            return new JavaScriptSerializer { RecursionLimit = 6, MaxJsonLength = 16384 }
                .Deserialize<Dictionary<string, object>>(data);
        }
#else
        private static string Json(object val) { return JsonSerializer.Serialize(val); }
        private static object ConvertValue(JsonElement el)
        {
            switch (el.ValueKind)
            {
                case JsonValueKind.String: return el.GetString();
                case JsonValueKind.True: case JsonValueKind.False: return el.GetBoolean();
                case JsonValueKind.Number:
                    long n;
                    if (el.TryGetInt64(out n)) return n;
                    return el.GetDouble();
                case JsonValueKind.Object: return el.EnumerateObject().ToDictionary(p => p.Name, p => ConvertValue(p.Value));
                default: throw Request.Bad();
            }
        }
        private static Dictionary<string, object> Parse(string data)
        {
            using (var doc = JsonDocument.Parse(data, new JsonDocumentOptions { MaxDepth = 6 }))
                return (Dictionary<string, object>)ConvertValue(doc.RootElement);
        }
#endif

        private static long Now() { return DateTimeOffset.UtcNow.ToUnixTimeSeconds(); }
        private string Revision()
        {
            string value = fingerprint();
            if (string.IsNullOrEmpty(value)) throw new InvalidOperationException("NO_DOCUMENT");
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(Utf8.GetBytes(session + "|" + value))).Replace("-", "").ToLowerInvariant();
        }

        private string Dispatch(string data)
        {
            var envelope = new Request { Args = Parse(data) };
            envelope.Only("version","id","host","stage","action","session","revision","args","permit","expires");
            if (envelope.Text("host") != host) throw Request.Bad();
            string id = envelope.Text("id");
            long expires = envelope.Integer("expires");
            var req = new Request { Stage = envelope.Text("stage"), Action = envelope.Text("action"),
                Args = (Dictionary<string, object>)envelope.Get("args") };
            bool execute = req.Stage == "execute";
            long now = Now();
            int window = execute ? ConfirmSeconds : 20;
            if (expires > now + window || !Regex.IsMatch(id, "^[0-9a-f]{32}$"))
                throw Request.Bad();
            Func<string, bool, string> error = (code, refused) => Json(Request.Row("id",id,"ok",false,"error",code,
                "host",host,"pid",pid,"session",session,"not_executed",refused,"protocol_version",ProtocolVersion));
            // Keep the existing discovery pipe and v1 status probe. Never downgrade a command.
            int protocol = envelope.Integer("version");
#if BRIDGE_SMOKE
            // A pre-v2 listener closes the stream on an unsupported envelope.
            if (Program.Legacy && protocol != 1) throw Request.Bad();
#endif
            if (protocol != ProtocolVersion && !(protocol == 1 && req.Stage == "status"))
                return error("UNSUPPORTED_PROTOCOL", false);
            Receipt record = null;
            long validUntil = 0;
            if (execute || req.Stage == "receipt")
            {
                if (envelope.Text("session") != session)
                {
                    // Only the initial dispatch can attest non-execution. A new session
                    // cannot attest what its predecessor did with an earlier request.
                    if (!execute) return error("SESSION_CHANGED", false);
                    return Json(Request.Row("id",id,"ok",false,"error","SESSION_CHANGED",
                        "host",host,"pid",pid,"session",session,"requested_session",envelope.Text("session"),
                        "not_executed",true,"protocol_version",ProtocolVersion));
                }
                string revision = envelope.Text("revision");
                lock (history)
                {
                    Prune(now);
                    if (!execute)
                    {
                        req.Only();
                        if (expires <= now || envelope.Text("permit") != "") throw Request.Bad();
                        Receipt found;
                        if ((!receipts.TryGetValue(id, out found) && !beforeExecution.TryGetValue(id, out found))
                            || found.Revision != revision || found.Action != req.Action)
                            return error("RECEIPT_NOT_FOUND", false);
                        return found.Response ?? error("RECEIPT_PENDING", false);
                    }
                    if (receipts.ContainsKey(id) || beforeExecution.ContainsKey(id)) return error("DUPLICATE_REQUEST", false);
                    // Exchange the permit for exactly one receipt under the same
                    // lock, even if the UI is busy or the document has changed.
                    string key = envelope.Text("permit");
                    Tuple<string, long> entry;
                    if (!permits.TryGetValue(key, out entry) || entry.Item1 != Scope(revision, req))
                        return error("PREVIEW_EXPIRED", true);
                    validUntil = entry.Item2;
                    permits.Remove(key);
                    record = new Receipt { Revision = revision, Action = req.Action };
                    beforeExecution.Add(id, record);
                    if (expires <= now || Volatile.Read(ref processing) != 0 || receipts.Count >= Capacity)
                    {
                        record.Response = error(expires <= now ? "REQUEST_EXPIRED" : "HOST_BUSY", true);
                        record.Until = now + 600;
                        return record.Response;
                    }
                }
            }
            // First terminal response wins even if the pipe closes or the dialog outlives its deadline.
            Func<string, string> save = response =>
            {
                if (record == null) return response;
                lock (history)
                {
                    if (record.Response == null)
                    {
                        record.Response = response;
                        record.Until = Now() + 600;
                    }
                    return record.Response;
                }
            };
            if (expires <= now) return save(error("REQUEST_EXPIRED", execute));
            // A modal message loop may pump BeginInvoke while a previous handler is still running.
            // Hold the gate until the UI callback exits, including after a transport timeout.
            if (Interlocked.CompareExchange(ref processing, 1, 0) != 0) return save(error("HOST_BUSY", execute));
            var done = new TaskCompletionSource<string>();
            var started = new TaskCompletionSource<bool>();
            int phase = 0; // waiting for confirmation, 1 running, -1 cancelled before the handler
            Action<long> begin = permitUntil =>
            {
                lock (history)
                {
                    if (receipts.Count >= Capacity)
                        throw new InvalidOperationException("HOST_BUSY");
                    if (Interlocked.CompareExchange(ref phase, 1, 0) != 0)
                        throw new InvalidOperationException("REQUEST_EXPIRED");
                    // Recheck after claiming the callback. A clock read made before the
                    // claim can become stale if the UI thread is suspended in between.
#if BRIDGE_SMOKE
                    long claimedAt = Program.ClaimTime(req, Now(), expires, ref permitUntil);
#else
                    long claimedAt = Now();
#endif
                    if (stopped || expires <= claimedAt || permitUntil <= claimedAt)
                    {
                        Interlocked.Exchange(ref phase, -1);
                        throw new InvalidOperationException(permitUntil <= claimedAt ? "PREVIEW_EXPIRED" : "REQUEST_EXPIRED");
                    }
                    // Keep the same receipt visible to lookups across the handoff.
                    // A handler error after this point may still have changed the host.
                    receipts.Add(id, record);
                    beforeExecution.Remove(id);
                }
                started.TrySetResult(true);
            };
            try
            {
                enqueue(() => {
                    string response;
                    try
                    {
                        long enteredAt = Now();
#if BRIDGE_SMOKE
                        if (execute && req.Text("layer") == "SMOKE_QUEUED") enteredAt = expires;
#endif
                        if (stopped || Volatile.Read(ref phase) < 0 || expires <= enteredAt)
                            throw new InvalidOperationException("REQUEST_EXPIRED");
                        response = Invoke(envelope, req, id, validUntil, begin);
                    }
                    catch (Exception ex)
                    {
                        string msg = ex is InvalidOperationException && Regex.IsMatch(ex.Message, "^[A-Z][A-Z0-9_]{1,75}$")
                            ? ex.Message : "HOST_OPERATION_FAILED";
                        response = error(msg, execute && Volatile.Read(ref phase) != 1);
                    }
                    finally { Interlocked.Exchange(ref processing, 0); }
                    done.TrySetResult(save(response));
                });
            }
            catch (Exception ex)
            {
                if (Interlocked.CompareExchange(ref phase, -1, 0) == 0)
                {
                    Interlocked.Exchange(ref processing, 0);
                    bool busy = ex is InvalidOperationException &&
                        ((host == "revit" && ex.Message == "REVIT_BUSY") ||
                         (host == "autocad" && ex.Message == "AUTOCAD_BUSY"));
                    return save(error(busy ? ex.Message : "UI_NOT_READY", execute));
                }
                return error("HOST_TIMEOUT", false);
            }
            // Include time already spent enqueueing and the fractional second
            // since the envelope's whole-second timestamp.
            long remaining = expires * 1000L - DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            int wait = (int)Math.Max(0L, Math.Min(window * 1000L, remaining));
            if (Task.WaitAny(new Task[] { done.Task, started.Task }, wait) < 0 &&
                Interlocked.CompareExchange(ref phase, -1, 0) == 0)
                return save(error("REQUEST_EXPIRED", execute));
            if (execute && !done.Task.Wait(ExecuteMilliseconds)) return error("HOST_TIMEOUT", false);
            return done.Task.Result;
        }

        private string Scope(string revision, Request req)
        {
            return revision + "|" + req.Action + "|" + Json(req.Args);
        }

        // Caller holds history. Until remains MaxValue while a command runs.
        private void Prune(long now)
        {
            foreach (var k in permits.Where(x => x.Value.Item2 <= now).Select(x => x.Key).ToList())
                permits.Remove(k);
            foreach (var k in receipts.Where(x => x.Value.Until <= now).Select(x => x.Key).ToList())
                receipts.Remove(k);
            foreach (var k in beforeExecution.Where(x => x.Value.Until <= now).Select(x => x.Key).ToList())
                beforeExecution.Remove(k);
        }

        private string Invoke(Request env, Request req, string id, long validUntil, Action<long> begin)
        {
            string before = Revision(), permit = "";
            long previewExpires = 0;
            var rows = new List<Dictionary<string, object>>();
            if (req.Stage != "status")
            {
                if (env.Text("session") != session || env.Text("revision") != before)
                    throw new InvalidOperationException("STALE_DOCUMENT");
                if (req.Stage != "query" && req.Stage != "preview" && req.Stage != "execute") throw Request.Bad();
                bool write = (host == "revit" && new[] {"wall","parameter","sheet","export"}.Contains(req.Action))
                    || (host == "autocad" && (req.Action == "layer" || req.Action == "line"))
                    || (host == "navisworks" && req.Action == "rerun");
                if (write != (req.Stage != "query")) throw Request.Bad();
                foreach (var key in req.Args.Keys) if (req.Args[key] is string) req.Text(key);
                if (req.Stage == "execute")
                {
                    if (validUntil <= Now())
                        throw new InvalidOperationException("PREVIEW_EXPIRED");
                    var prompt = "Construction Skills · " + host + " · PID " + pid + "\n" +
                        req.Action + "\n" + Json(req.Args) + "\nRevision " + before.Substring(0, 16) +
                        "\n\nThực hiện một lần trên tài liệu đang mở? Kiểm tra đúng hồ sơ và thông số trước khi đồng ý.";
#if BRIDGE_SMOKE
                    if (!Program.Confirm(prompt, req))
#else
                    if (MessageBox.Show(prompt, "Construction Skills", MessageBoxButtons.YesNo,
                        MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
#endif
                        throw new InvalidOperationException("OPERATOR_DECLINED");
                    if (stopped || before != Revision())
                        throw new InvalidOperationException("STALE_DOCUMENT");
                    begin(validUntil);
                }
                rows = handle(req);
                if (req.Stage != "execute" && before != Revision()) throw new InvalidOperationException("DOCUMENT_CHANGED");
                if (req.Stage == "preview")
                {
                    lock (history)
                    {
                        Prune(Now());
                        // Keep all 64 previews available even with 64 earlier refusals.
                        // Beyond that, only grant a permit if its refusal would still fit.
                        if (permits.Count >= Capacity || permits.Count + beforeExecution.Count >= 2 * Capacity)
                            throw new InvalidOperationException("PREVIEW_LIMIT");
                        permit = Guid.NewGuid().ToString("N");
                        previewExpires = Now() + 600;
#if BRIDGE_SMOKE
                        if (req.Text("layer") == "SMOKE_SHORT") previewExpires = Now() + 4;
#endif
                        permits.Add(permit, Tuple.Create(Scope(before, req), previewExpires));
                    }
                }
            }
            if (rows == null || rows.Count > 200) throw new InvalidOperationException("RESULT_LIMIT");
#if BRIDGE_SMOKE
            if (Program.Legacy && req.Stage == "status")
                return Json(Request.Row("id",id,"ok",true,"host",host,"pid",pid,"session",session,
                    "revision",Revision(),"permit",permit,"rows",rows));
#endif
            return Json(Request.Row("id",id,"ok",true,"host",host,"pid",pid,"session",session,"protocol_version",ProtocolVersion,
                "revision",Revision(),"permit",permit,"preview_expires",previewExpires,"rows",rows));
        }
    }
}
