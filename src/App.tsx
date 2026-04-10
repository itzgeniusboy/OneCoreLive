import { useState, useEffect } from "react";
import { Bot, Settings, MessageSquare, AlertCircle, CheckCircle2, ExternalLink, Terminal, Shield, Zap, Cpu, Key } from "lucide-react";

interface BotStatus {
  status: string;
  hasToken: boolean;
  hasAdmin: boolean;
  hasApiId: boolean;
  hasApiHash: boolean;
}

export default function App() {
  const [status, setStatus] = useState<BotStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchStatus = async () => {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();
      setStatus(data);
    } catch (err) {
      console.error("Failed to fetch status:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleRestart = async () => {
    setLoading(true);
    try {
      await fetch("/api/restart", { method: "POST" });
      await fetchStatus();
    } catch (err) {
      console.error("Failed to restart:", err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#E4E3E0] text-[#141414] font-sans selection:bg-[#141414] selection:text-[#E4E3E0]">
      {/* Header */}
      <header className="border-b border-[#141414] p-6 flex justify-between items-center sticky top-0 bg-[#E4E3E0] z-50">
        <div className="flex items-center gap-3">
          <Cpu className="w-8 h-8" />
          <h1 className="text-2xl font-bold tracking-tighter uppercase italic font-serif">Bot Factory Pro</h1>
        </div>
        <div className="flex items-center gap-4">
          <button 
            onClick={handleRestart}
            disabled={loading}
            className="px-4 py-1 border border-[#141414] text-xs font-mono uppercase tracking-widest hover:bg-[#141414] hover:text-[#E4E3E0] transition-colors disabled:opacity-50"
          >
            {loading ? "Processing..." : "Restart Bot"}
          </button>
          <div className="flex items-center gap-2 px-3 py-1 rounded-full border border-[#141414] text-xs font-mono uppercase tracking-widest">
            {status?.status === "Running" ? (
              <CheckCircle2 className="w-3 h-3 text-green-600" />
            ) : (
              <AlertCircle className="w-3 h-3 text-red-600" />
            )}
            {status?.status || "Unknown"}
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto p-6 grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column */}
        <div className="lg:col-span-2 space-y-8">
          <section className="bg-white border border-[#141414] p-8 shadow-[8px_8px_0px_0px_rgba(20,20,20,1)]">
            <h2 className="text-3xl font-bold mb-6 italic font-serif border-b border-[#141414] pb-2">How it works</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <div className="space-y-4">
                <div className="flex items-center gap-2 font-bold text-blue-600 uppercase text-xs tracking-widest">
                  <Zap className="w-4 h-4" /> Step 1: Automation
                </div>
                <p className="text-sm opacity-70 leading-relaxed">
                  Your bot uses <strong>Telethon</strong> to talk to @BotFather. It automates the <code className="text-xs">/newbot</code> command, picks a name, and captures the API token.
                </p>
              </div>
              <div className="space-y-4">
                <div className="flex items-center gap-2 font-bold text-green-600 uppercase text-xs tracking-widest">
                  <CheckCircle2 className="w-4 h-4" /> Step 2: Deployment
                </div>
                <p className="text-sm opacity-70 leading-relaxed">
                  Once the token is captured, the system provides a ready-to-use <code className="text-xs">user_bot.py</code> template with built-in anonymous support features.
                </p>
              </div>
            </div>
          </section>

          <section className="bg-white border border-[#141414] p-8 shadow-[8px_8px_0px_0px_rgba(20,20,20,1)]">
            <h2 className="text-3xl font-bold mb-6 italic font-serif border-b border-[#141414] pb-2">Commands</h2>
            <div className="space-y-4">
              <div className="p-4 border border-[#141414] bg-[#F9F9F9]">
                <code className="font-bold text-lg">/newbot &lt;name&gt; &lt;username&gt;</code>
                <p className="text-xs mt-2 opacity-60">Creates a new bot via BotFather and configures it automatically.</p>
              </div>
              <div className="p-4 border border-[#141414] bg-[#F9F9F9]">
                <code className="font-bold text-lg">/start</code>
                <p className="text-xs mt-2 opacity-60">Shows instructions and welcome message.</p>
              </div>
            </div>
          </section>
        </div>

        {/* Right Column */}
        <div className="space-y-8">
          <div className="bg-[#141414] text-[#E4E3E0] p-6 border border-[#141414]">
            <h3 className="text-xl font-bold mb-4 flex items-center gap-2 italic font-serif text-yellow-400">
              <Key className="w-5 h-5" />
              Required Secrets
            </h3>
            <div className="space-y-3 text-xs font-mono">
              <div className="flex justify-between border-b border-white/10 pb-2">
                <span>TELEGRAM_API_ID</span>
                <span className={status?.hasApiId ? "text-green-400" : "text-red-400"}>
                  {status?.hasApiId ? "✅ SET" : "❌ MISSING"}
                </span>
              </div>
              <div className="flex justify-between border-b border-white/10 pb-2">
                <span>TELEGRAM_API_HASH</span>
                <span className={status?.hasApiHash ? "text-green-400" : "text-red-400"}>
                  {status?.hasApiHash ? "✅ SET" : "❌ MISSING"}
                </span>
              </div>
              <div className="flex justify-between border-b border-white/10 pb-2">
                <span>BOT_TOKEN</span>
                <span className={status?.hasToken ? "text-green-400" : "text-red-400"}>
                  {status?.hasToken ? "✅ SET" : "❌ MISSING"}
                </span>
              </div>
              <div className="flex justify-between border-b border-white/10 pb-2">
                <span>ADMIN_ID</span>
                <span className={status?.hasAdmin ? "text-green-400" : "text-red-400"}>
                  {status?.hasAdmin ? "✅ SET" : "❌ MISSING"}
                </span>
              </div>
            </div>
            <p className="text-[10px] mt-4 opacity-50 leading-tight">
              Get API ID/Hash from <a href="https://my.telegram.org" target="_blank" className="underline">my.telegram.org</a>
            </p>
          </div>

          <div className="bg-white border border-[#141414] p-6 shadow-[8px_8px_0px_0px_rgba(20,20,20,1)]">
            <h3 className="text-xl font-bold mb-4 italic font-serif">Session Setup</h3>
            <p className="text-xs opacity-70 mb-4 leading-relaxed">
              The first time you run <code className="font-bold">main.py</code>, it will ask for your phone number to create a <code className="font-bold">session_name.session</code> file.
            </p>
            <div className="p-3 bg-[#141414] text-[#E4E3E0] text-[10px] font-mono rounded">
              $ python main.py<br/>
              Please enter your phone: +91...<br/>
              Enter code: 12345
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="mt-12 border-t border-[#141414] p-8 text-center opacity-60 text-[10px] font-mono tracking-widest uppercase">
        Bot Factory Pro • Automated BotFather Interaction • v2.0
      </footer>
    </div>
  );
}
