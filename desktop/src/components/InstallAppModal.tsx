import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  HardDrive,
  Laptop,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import Badge from "./ui/Badge";
import Button from "./ui/Button";
import Modal from "./ui/Modal";
import {
  getInstallerDownloadUrl,
  type InstallStatusResponse,
} from "../services/api";

export function EduPredictAppIcon({ className = "h-12 w-12" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className={className}
      aria-hidden="true"
      fill="none"
    >
      <rect
        x="3"
        y="3"
        width="58"
        height="58"
        rx="14"
        fill="#0B1120"
        stroke="#3B82F6"
        strokeWidth="2.5"
      />
      <rect x="14" y="36" width="8" height="14" rx="2" fill="#14B8A6" />
      <rect x="25" y="28" width="8" height="22" rx="2" fill="#3B82F6" />
      <rect x="36" y="20" width="8" height="30" rx="2" fill="#60A5FA" />
      <rect x="47" y="14" width="6" height="36" rx="2" fill="#22C55E" />
      <path
        d="M17 32L29 24L40 16L50 11"
        stroke="#F8FAFC"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

type Props = {
  open: boolean;
  onClose: () => void;
  status: InstallStatusResponse | null;
  onLaunchDesktop?: () => void;
  launching?: boolean;
};

export default function InstallAppModal({
  open,
  onClose,
  status,
  onLaunchDesktop,
  launching = false,
}: Props) {
  const version = status?.installed_version || status?.version || "1.0.0";

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Install EduPredict for Windows"
      maxWidthClass="max-w-2xl"
    >
      <div className="space-y-5 text-sm">
        {/* Header Branding */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border)] bg-[var(--surface-elevated)] p-4">
          <div className="flex items-center gap-3.5">
            <EduPredictAppIcon className="h-12 w-12 shrink-0" />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-bold text-[var(--text-primary)]">
                  {status?.application || "EduPredict"} Desktop
                </h3>
                <Badge label={`v${version}`} level="info" />
                <Badge
                  label={status?.platform || "Windows 10 / 11 (64-bit)"}
                  level="neutral"
                />
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Publisher: {status?.publisher || "EduPredict"} · Local-first student
                analytics &amp; risk prediction
              </p>
            </div>
          </div>

          {status?.is_installed && (
            <Badge label="EduPredict is installed" level="low" />
          )}
        </div>

        {/* Status & Primary Action */}
        {status?.running_in_desktop ? (
          <div className="flex items-start gap-3 rounded-xl border border-[var(--success)]/40 bg-[var(--success-soft)] p-3.5 text-xs">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" />
            <div>
              <p className="font-semibold text-[var(--text-primary)]">
                EduPredict is installed and currently running in desktop mode (v{version}).
              </p>
              <p className="mt-1 text-[var(--text-secondary)]">
                Your local FastAPI backend and SQLite database are managed automatically
                without requiring manual terminal commands.
              </p>
            </div>
          </div>
        ) : status?.is_installed ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--success)]/40 bg-[var(--success-soft)] p-3.5 text-xs">
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--success)]" />
              <div>
                <p className="font-semibold text-[var(--text-primary)]">
                  EduPredict is installed (v{version}).
                </p>
                <p className="mt-0.5 text-[var(--text-secondary)]">
                  You can open the installed desktop window directly instead of reinstalling.
                </p>
              </div>
            </div>
            {status.can_launch_installed && onLaunchDesktop && (
              <Button size="sm" onClick={onLaunchDesktop} disabled={launching}>
                <ExternalLink className="h-3.5 w-3.5" />
                {launching ? "Opening..." : "Open EduPredict"}
              </Button>
            )}
          </div>
        ) : status?.installer_available ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--primary)]/40 bg-[var(--primary-soft)] p-4">
            <div className="text-xs">
              <p className="font-semibold text-[var(--text-primary)]">
                Windows Installer Ready ({status.installer_filename})
              </p>
              <p className="mt-0.5 text-[var(--text-secondary)]">
                Size: {status.installer_size_mb} MB · Includes bundled backend, React UI,
                and ML models.
              </p>
            </div>
            <a
              href={getInstallerDownloadUrl()}
              download={status.installer_filename || "EduPredict-Setup-1.0.0.exe"}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-white hover:bg-[var(--primary-hover)]"
            >
              <Download className="h-4 w-4" />
              Download Installer
            </a>
          </div>
        ) : (
          <div className="flex items-start gap-2.5 rounded-xl border border-[var(--warning)]/40 bg-[var(--warning-soft)] p-3.5 text-xs">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" />
            <div>
              <p className="font-semibold text-[var(--text-primary)]">
                Windows installer has not been generated yet
              </p>
              <p className="mt-1 text-[var(--text-secondary)]">
                Run{" "}
                <code className="rounded bg-[var(--background)] px-1.5 py-0.5">
                  powershell -ExecutionPolicy Bypass -File .\packaging\build_windows.ps1
                </code>{" "}
                to build{" "}
                <code className="rounded bg-[var(--background)] px-1.5 py-0.5">
                  dist_installer\EduPredict-Setup-1.0.0.exe
                </code>
                .
              </p>
            </div>
          </div>
        )}

        {/* Installation & Launch Instructions */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--background)] p-4">
            <h4 className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[var(--text-primary)]">
              <Laptop className="h-4 w-4 text-[var(--primary)]" />
              Installation &amp; Launch Steps
            </h4>
            <ol className="list-decimal space-y-1.5 pl-4 text-xs text-[var(--text-secondary)]">
              <li>Download and run <strong>EduPredict-Setup-1.0.0.exe</strong>.</li>
              <li>Choose your installation directory and optional Desktop shortcut.</li>
              <li>Click <strong>Finish</strong> or open <strong>EduPredict</strong> from the Start Menu.</li>
              <li>EduPredict starts its local FastAPI backend and SQLite database automatically.</li>
            </ol>
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--background)] p-4">
            <h4 className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-[var(--text-primary)]">
              <HardDrive className="h-4 w-4 text-[var(--accent)]" />
              System Requirements
            </h4>
            <ul className="list-disc space-y-1.5 pl-4 text-xs text-[var(--text-secondary)]">
              {(
                status?.system_requirements ?? [
                  "Windows 10 or Windows 11 (64-bit)",
                  "Microsoft Edge WebView2 Runtime",
                  "Approx. 450 MB free disk space",
                  "No internet required after installation",
                ]
              ).map((req) => (
                <li key={req}>{req}</li>
              ))}
            </ul>
          </div>
        </div>

        {/* Data Persistence & Troubleshooting */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--background)] p-4 text-xs">
          <h4 className="mb-2 flex items-center gap-2 font-semibold uppercase tracking-wide text-[var(--text-primary)]">
            <Wrench className="h-4 w-4 text-[var(--warning)]" />
            Data Persistence &amp; Troubleshooting
          </h4>
          <ul className="space-y-1.5 text-[var(--text-secondary)]">
            <li className="flex items-start gap-2">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--success)]" />
              <span>
                <strong>Upgrade-safe storage:</strong> Student records, academic marks, and
                prediction history live in{" "}
                <code className="rounded bg-[var(--surface-elevated)] px-1">
                  %USERPROFILE%\.edupredict\edupredict.db
                </code>{" "}
                and survive reinstalls and upgrades.
              </span>
            </li>
            <li>
              <strong>Windows 11 Smart App Control:</strong> Because development builds are
              unsigned, Windows 11 Smart App Control may block unsigned{" "}
              <code>.exe</code> installers until code-signed. You can launch the identical
              desktop shell immediately via{" "}
              <code className="rounded bg-[var(--surface-elevated)] px-1">
                python packaging\desktop_launcher.py
              </code>
              .
            </li>
            <li>
              <strong>Backend startup check:</strong> If a startup error dialog appears,
              inspect logs in{" "}
              <code className="rounded bg-[var(--surface-elevated)] px-1">
                %USERPROFILE%\.edupredict\logs
              </code>
              .
            </li>
          </ul>
        </div>
      </div>
    </Modal>
  );
}
