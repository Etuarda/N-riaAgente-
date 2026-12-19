export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const token = sessionStorage.getItem("noria-token");
  const res = await fetch("/api" + path, {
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
          ? "Entrada inválida. Confira os campos."
          : "Erro de requisição: " + res.status,
    );
  }
  return res.json();
}
export const post = <T>(p: string, data: unknown) =>
  api<T>(p, { method: "POST", body: JSON.stringify(data) });
