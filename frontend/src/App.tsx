import { useEffect, useState } from "react";
import { checkCase, checkUpload, getConfig, type Config, type Report as ReportData } from "./api";
import { InputPanel } from "./components/InputPanel";
import { Report } from "./components/Report";

// The access code is remembered in this browser only, as a convenience.
function savedCode(): string {
  try {
    return localStorage.getItem("accessCode") ?? "";
  } catch {
    return "";
  }
}

function saveCode(code: string) {
  try {
    localStorage.setItem("accessCode", code);
  } catch {
    // storage blocked (private window): the code just isn't remembered
  }
}

export default function App() {
  const [report, setReport] = useState<ReportData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [config, setConfig] = useState<Config | null>(null);
  const [accessCode, setAccessCode] = useState(savedCode);

  useEffect(() => {
    getConfig().then(setConfig, () => setConfig(null));
  }, []);

  async function run(call: () => Promise<ReportData>) {
    setBusy(true);
    setError(null);
    setReport(null);
    try {
      setReport(await call());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <header>
        <h1>Trade Document Checker</h1>
        <p>
          Checks a commodity trade's commercial invoice against its sales contract. An LLM reads both PDFs;
          plain code compares them.
        </p>
      </header>
      {config?.access_code_required && (
        <section className="card access">
          <label className="field">
            <span>Access code</span>
            <input
              type="password"
              value={accessCode}
              autoComplete="off"
              placeholder="Needed to run a check"
              onChange={(e) => {
                setAccessCode(e.target.value);
                saveCode(e.target.value);
              }}
            />
          </label>
          <p className="hint">
            Each check calls a paid API, so this public demo needs a code. Browsing the test cases and their
            PDFs doesn't.
          </p>
        </section>
      )}
      <InputPanel
        busy={busy}
        maxPdfMb={config?.max_pdf_mb}
        onCheckCase={(id) => run(() => checkCase(id, accessCode))}
        onCheckUpload={(contract, invoice) => run(() => checkUpload(contract, invoice, accessCode))}
      />
      {busy && <Progress />}
      {error && (
        <section className="card error" role="alert">
          <strong>Check failed.</strong> {error}
        </section>
      )}
      {report && <Report report={report} />}
    </main>
  );
}

function Progress() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <section className="card progress" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <div>
        <strong>Reading both documents…</strong>
        <p className="hint">Usually takes 10–20 seconds. {seconds}s so far.</p>
      </div>
    </section>
  );
}
