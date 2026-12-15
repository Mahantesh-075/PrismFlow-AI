import { createClient, type SupabaseClient } from "@supabase/supabase-js";
export const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export type Asset = {
  id: string;
  url: string;
  prompt: string;
  model: string;
  seed: number;
  provider: string;
  tier: number;
  width: number;
  height: number;
  source: string;
  cached: boolean;
  template_id: string;
  smart_enhance: boolean;
  color_palette: string;
  title_text: string;
  compiled?: string;
  skill?: string;
};
export type Template = {
  id: string;
  name: string;
  width: number;
  height: number;
  aspect_ratio: string;
  default_tier?: number;
};
export type Quota = {
  used: number;
  limit: number;
  remaining: number;
  pool_providers: string[];
  personal_providers: string[];
  offline: boolean;
};
export type Health = {
  auth: string;
  offline: boolean;
  supabase: string;
  anon: string;
};
let client: SupabaseClient | undefined;
let loading: Promise<Health> | undefined;
export function config() {
  if (!loading)
    loading = fetch(base + "/health")
      .then(async (r) => {
        if (!r.ok) throw Error("Backend unavailable");
        const h: Health = await r.json();
        if (h.auth === "supabase") client = createClient(h.supabase, h.anon);
        return h;
      })
      .catch((e) => {
        loading = undefined;
        throw e;
      });
  return loading;
}
export async function signIn(email: string) {
  if (!client) return;
  const { error } = await client.auth.signInWithOtp({
    email,
    options: { emailRedirectTo: location.origin + "/studio" },
  });
  if (error) throw error;
}
export async function signInWithOAuth(provider: "google" | "github") {
  if (!client) return;
  const { error } = await client.auth.signInWithOAuth({
    provider,
    options: { redirectTo: location.origin + "/studio" },
  });
  if (error) throw error;
}
export function onAuthChange(cb: (ok: boolean) => void) {
  if (!client) return () => {};
  const { data } = client.auth.onAuthStateChange((_event, session) => {
    cb(Boolean(session));
  });
  return () => data.subscription.unsubscribe();
}
export async function logout() {
  await client?.auth.signOut();
  location.reload();
}
export async function signedIn() {
  return Boolean((await client?.auth.getSession())?.data.session);
}
async function token() {
  await config();
  if (client) {
    const jwt = (await client.auth.getSession()).data.session?.access_token;
    if (!jwt) throw Error("Sign in using the link above");
    return jwt;
  }
  let local = localStorage.getItem("prism-device");
  if (!local) {
    local = Array.from(crypto.getRandomValues(new Uint8Array(32)), (x) =>
      x.toString(16).padStart(2, "0"),
    ).join("");
    localStorage.setItem("prism-device", local);
  }
  return local;
}
async function call(path: string, method = "GET", body?: unknown) {
  const r = await fetch(base + "/api/v1/" + path, {
    method,
    headers: {
      Authorization: "Bearer " + (await token()),
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => ({}))).detail ||
        "Request failed. Check server configuration.",
    );
  return r;
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  return (await call(path, method, body)).json();
}
export function src(image: Asset) {
  return image.url.startsWith("/") ? base + image.url : image.url;
}
export async function download(item: Asset, fmt = "webp") {
  const blob = await (await call("export/" + item.id + "?fmt=" + fmt)).blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "prism-" + item.id.slice(0, 8) + "." + fmt;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
export function message(e: unknown) {
  return e instanceof Error ? e.message : "Unable to complete the request";
}
