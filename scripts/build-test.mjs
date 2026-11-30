// Сборка статического пакета для изолированных UI-тестов (Playwright).
// Заменяет `NEXT_PUBLIC_API_BASE=/test-api next build`, который не работает в cmd/PowerShell на Windows.
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";

const nextBin = createRequire(import.meta.url).resolve("next/dist/bin/next");
const result = spawnSync(process.execPath, [nextBin, "build"], {
  stdio: "inherit",
  env: { ...process.env, NEXT_PUBLIC_API_BASE: "/test-api", NEXT_PUBLIC_API_FALLBACKS: "" },
});
process.exit(result.status ?? 1);
