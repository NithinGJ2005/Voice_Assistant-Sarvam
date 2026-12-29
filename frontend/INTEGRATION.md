# Next.js / Vercel Integration Guide

Drop the React/TypeScript modules under `frontend/` into your `nithingj.vercel.app` Next.js App Router repository.

## 1. Copy Files
- `frontend/components/AssistantDrawer.tsx` → `src/components/AssistantDrawer.tsx`
- `frontend/lib/audio/pcmWorklet.ts` → `src/lib/audio/pcmWorklet.ts`
- `frontend/lib/audio/audioQueue.ts` → `src/lib/audio/audioQueue.ts`
- `frontend/lib/voice/webSpeechFallback.ts` → `src/lib/voice/webSpeechFallback.ts`
- *(Optional static worklet)* `frontend/public/audio/pcm-worklet.js` → `public/audio/pcm-worklet.js`

Requires Tailwind CSS (already standard in Next.js App Router projects) and React 18+.

## 2. Environment Variables (Vercel Project Settings)
```env
# Public (browser -> Render WebSocket / SSE)
NEXT_PUBLIC_API_BASE_URL=https://voice-assistant-sarvam-api.onrender.com
NEXT_PUBLIC_TURNSTILE_SITE_KEY=your_cloudflare_turnstile_site_key

# Server-only (used by app/api/assistant-session/route.ts; NEVER prefix with NEXT_PUBLIC_)
BACKEND_INTERNAL_URL=https://voice-assistant-sarvam-api.onrender.com
PROXY_SHARED_SECRET=same_random_secret_as_render_env
```

## 3. Add Server-Side GeoIP Proxy (`src/app/api/assistant-session/route.ts`)
Direct browser requests to `*.onrender.com` do **not** carry `x-vercel-ip-country`. Proxy session creation through Vercel so EEA/CH/UK compliance routing is baked into the signed 10-minute HS256 JWT:

```ts
import { NextRequest, NextResponse } from "next/server";

const BACKEND_URL = process.env.BACKEND_INTERNAL_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

export async function POST(req: NextRequest) {
  const body = await req.json();
  const country =
    req.headers.get("x-vercel-ip-country") ??
    req.headers.get("cf-ipcountry") ??
    "";

  const upstream = await fetch(`${BACKEND_URL}/api/session`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(country ? { "x-vercel-ip-country": country } : {}),
      ...(process.env.PROXY_SHARED_SECRET
        ? { "X-Proxy-Secret": process.env.PROXY_SHARED_SECRET }
        : {}),
    },
    body: JSON.stringify(body),
  });

  const data = await upstream.json();
  return NextResponse.json(data, { status: upstream.status });
}
```

## 4. Mount `<AssistantDrawer />` in `src/app/layout.tsx`
```tsx
import { AssistantDrawer } from "@/components/AssistantDrawer";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {children}
        <AssistantDrawer sessionEndpoint="/api/assistant-session" />
      </body>
    </html>
  );
}
```

On mount, `AssistantDrawer` fires a silent `GET ${NEXT_PUBLIC_API_BASE_URL}/health` ping to wake Render Free while the visitor reads your portfolio (`Warming up AI engine…` → `Ready` → `Offline — Tap to retry` → `Eco Voice Mode`).

## 5. Verification Commands (on your Next.js machine)
```bash
npx tsc --noEmit && npm run build
```
