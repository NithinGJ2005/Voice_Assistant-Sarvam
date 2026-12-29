/**
 * Lightweight Upstash Redis REST rate limiter & daily paise spend breaker
 * with automatic in-memory fallback for local dev. Zero TCP sockets needed.
 */

const memCounters = new Map<string, number>();

function istDateKey(): string {
  const ist = new Date(Date.now() + 5.5 * 60 * 60 * 1000);
  return ist.toISOString().slice(0, 10);
}

function istHourKey(): string {
  const ist = new Date(Date.now() + 5.5 * 60 * 60 * 1000);
  return ist.toISOString().slice(0, 13);
}

async function redisCmd(parts: (string | number)[]): Promise<unknown> {
  const url = (process.env.UPSTASH_REDIS_REST_URL ?? "").replace(/\/+$/, "");
  const token = process.env.UPSTASH_REDIS_REST_TOKEN ?? "";
  if (!url || !token) return null;

  const resp = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(parts),
  });
  if (!resp.ok) return null;
  const data = await resp.json();
  return data?.result ?? null;
}

async function incrWithTtl(key: string, amount: number, ttlSeconds: number): Promise<number> {
  const hasRedis = Boolean(process.env.UPSTASH_REDIS_REST_URL && process.env.UPSTASH_REDIS_REST_TOKEN);
  if (!hasRedis) {
    const next = (memCounters.get(key) ?? 0) + amount;
    memCounters.set(key, next);
    return next;
  }
  const val = Number((await redisCmd(["INCRBY", key, amount])) ?? amount);
  if (val === amount) {
    await redisCmd(["EXPIRE", key, ttlSeconds]);
  }
  return val;
}

async function getInt(key: string): Promise<number> {
  const hasRedis = Boolean(process.env.UPSTASH_REDIS_REST_URL && process.env.UPSTASH_REDIS_REST_TOKEN);
  if (!hasRedis) {
    return memCounters.get(key) ?? 0;
  }
  const raw = await redisCmd(["GET", key]);
  return raw !== null ? Number(raw) : 0;
}

export function getClientIp(req: Request): string {
  const fwd = req.headers.get("x-forwarded-for");
  if (fwd) {
    const parts = fwd.split(",").map((s) => s.trim()).filter(Boolean);
    if (parts.length > 0) return parts[parts.length - 1];
  }
  return req.headers.get("x-real-ip") ?? "unknown";
}

export async function verifyTurnstileIfEnabled(token: string | undefined, ip: string): Promise<boolean> {
  const secret = process.env.TURNSTILE_SECRET_KEY ?? "";
  if (!secret) return true;
  if (!token) return false;
  const body = new URLSearchParams({ secret, response: token, remoteip: ip });
  const resp = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
    method: "POST",
    body,
  });
  if (!resp.ok) return false;
  const data = await resp.json();
  return Boolean(data?.success);
}

export async function allowTextTurn(ip: string): Promise<boolean> {
  return (await incrWithTtl(`rl:sl:text:${ip}:${istHourKey()}`, 1, 3600)) <= 20;
}

export async function allowServerStt(ip: string): Promise<boolean> {
  return (await incrWithTtl(`rl:sl:stt:${ip}:${istDateKey()}`, 1, 86400)) <= 15;
}

export async function allowLiveTts(ip: string): Promise<boolean> {
  return (await incrWithTtl(`rl:sl:tts:${ip}:${istDateKey()}`, 1, 86400)) <= 30;
}

export async function isVoiceSpendAllowed(): Promise<boolean> {
  const capPaise = Number(process.env.DAILY_SPEND_CAP_PAISE ?? "1500");
  const spent = await getInt(`spend:${istDateKey()}`);
  return spent < capPaise;
}

export async function recordSttSpend(audioBytes: number): Promise<number> {
  const ratePerMin = Number(process.env.STT_PAISE_PER_MIN ?? "49");
  // Approximate compressed/PCM duration conservatively (16 kHz Int16 mono = 32000 bytes/sec)
  const paise = Math.max(1, Math.round((audioBytes / 32000) * (ratePerMin / 60)));
  return incrWithTtl(`spend:${istDateKey()}`, paise, 90000);
}

export async function recordTtsSpend(chars: number): Promise<number> {
  const ratePer1k = Number(process.env.TTS_PAISE_PER_1K_CHARS ?? "200");
  const paise = Math.max(1, Math.round(chars * (ratePer1k / 1000)));
  return incrWithTtl(`spend:${istDateKey()}`, paise, 90000);
}
