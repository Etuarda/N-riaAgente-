// Empty for embedded frontend; for a split deployment the build defines the API origin.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
function validationDetail(detail: unknown): string {
  if (!Array.isArray(detail)) return "Entrada inválida. Confira os campos.";
  const messages = detail
    .slice(0, 5)
    .map((issue: unknown) => {
      if (
        !issue ||
        typeof issue !== "object" ||
        !("msg" in issue) ||
        typeof issue.msg !== "string"
      )
        return "";
      const loc =
        "loc" in issue && Array.isArray(issue.loc)
          ? issue.loc
              .filter(
                (part) =>
                  part !== "body" &&
                  (typeof part === "string" || typeof part === "number"),
              )
              .join(".")
          : "";
      const msg = issue.msg.replace(/^Value error, /, "");
      return loc ? loc + ": " + msg : msg;
    })
    .filter(Boolean);
  return messages.join(" · ") || "Entrada inválida. Confira os campos.";
}
export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const token = sessionStorage.getItem("noria-token");
  const res = await fetch(BASE + "/api" + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    let p: { detail?: unknown } = {};
    try {
      p = await res.json();
    } catch {}
    if (res.status === 401) window.dispatchEvent(new Event("auth-needed"));
    throw Error(
      typeof p.detail === "string"
        ? p.detail
        : res.status === 422
          ? validationDetail(p.detail)
          : "Erro de requisição: " + res.status,
    );
  }
  return res.json();
}
export const post = <T>(p: string, data: unknown) =>
  api<T>(p, { method: "POST", body: JSON.stringify(data) });
