// Production-only header generation. The API's exact HTTPS origin becomes the CSP.
import { writeFileSync } from "node:fs";
const configured = process.env.VITE_API_URL;
if (!configured) throw new Error("Defina VITE_API_URL antes de publicar no Netlify.");
const url = new URL(configured);
if (url.protocol !== "https:" || url.username || url.password || url.pathname !== "/" || url.search || url.hash) {
  throw new Error("VITE_API_URL deve ser uma origem HTTPS sem caminho.");
}
const csp = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' " + url.origin + "; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";
writeFileSync("dist/_headers", [
  "/*",
  "  Content-Security-Policy: " + csp,
  "  X-Content-Type-Options: nosniff",
  "  X-Frame-Options: DENY",
  "  Referrer-Policy: no-referrer",
  "  Permissions-Policy: camera=(), microphone=(), geolocation=()",
  "",
].join("\n"), { encoding: "utf8" });
