import RNFS from "react-native-fs";
import { Share } from "react-native";

const REPORT_PATH = RNFS.DocumentDirectoryPath + "/rus-crash-report.txt";
const MAX_REPORT_CHARS = 24000;
let installed = false;

function redact(value: string): string {
  return value
    .replace(/(Bearer\s+)[A-Za-z0-9._~+\/-]+=*/gi, "$1[REDACTED]")
    .replace(/((?:api[_-]?key|token|secret|password)\s*[:=]\s*)[^\s,;]+/gi, "$1[REDACTED]")
    .replace(/data:image\/[a-z0-9.+-]+;base64,[A-Za-z0-9+/=]+/gi, "data:image/[REDACTED]")
    .slice(0, MAX_REPORT_CHARS);
}

export async function appendCrashReport(title: string, details: string): Promise<void> {
  try {
    const entry = [
      "",
      "===== RUS DIAGNOSTIC =====",
      "Time: " + new Date().toISOString(),
      "Type: " + title,
      redact(details),
      "===== END DIAGNOSTIC =====",
      "",
    ].join("\n");
    const exists = await RNFS.exists(REPORT_PATH);
    if (exists) {
      const old = await RNFS.readFile(REPORT_PATH, "utf8");
      await RNFS.writeFile(REPORT_PATH, (old + entry).slice(-MAX_REPORT_CHARS), "utf8");
    } else {
      await RNFS.writeFile(REPORT_PATH, entry, "utf8");
    }
  } catch {
    // Diagnostics must never interfere with the app's normal error handling.
  }
}

export async function installCrashReporter(): Promise<boolean> {
  if (!installed) {
    installed = true;
    const errorUtils = (globalThis as any).ErrorUtils;
    if (errorUtils?.setGlobalHandler) {
      const previous = errorUtils.getGlobalHandler?.();
      errorUtils.setGlobalHandler((error: unknown, isFatal?: boolean) => {
        const detail = error instanceof Error
          ? (error.stack || error.message)
          : String(error);
        void appendCrashReport(isFatal ? "Fatal JavaScript exception" : "JavaScript exception", detail)
          .finally(() => {
            try { previous?.(error, isFatal); } catch { /* Keep the app's crash path isolated. */ }
          });
      });
    }
  }
  try { return await RNFS.exists(REPORT_PATH); } catch { return false; }
}

export async function shareCrashReport(): Promise<boolean> {
  try {
    if (!(await RNFS.exists(REPORT_PATH))) return false;
    const report = redact(await RNFS.readFile(REPORT_PATH, "utf8"));
    await Share.share({
      title: "RUS crash report",
      message: "RUS crash diagnostics (review before sharing):\n\n" + report,
    });
    return true;
  } catch {
    return false;
  }
}

export async function clearCrashReport(): Promise<void> {
  try {
    if (await RNFS.exists(REPORT_PATH)) await RNFS.unlink(REPORT_PATH);
  } catch {
    // Ignore cleanup errors.
  }
}
