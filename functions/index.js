// Only the contact form posts to the site root. GET requests fall through to Pages assets.
export async function onRequestPost({request, env}) {
  const url = new URL(request.url);
  const fail = status => new Response('Form unavailable', {status,headers:{'Cache-Control':'no-store'}});
  if (!['isikkara.com','www.isikkara.com','isikkara-site.pages.dev'].includes(url.hostname) || request.headers.get('Origin') !== url.origin) return fail(403);
  if (!request.headers.get('content-type')?.toLowerCase().startsWith('application/x-www-form-urlencoded')) return fail(415);
  const length = Number(request.headers.get('content-length'));
  if (!length || length > 65000) return fail(413);
  const ip = request.headers.get('CF-Connecting-IP');
  if (!ip) return fail(403);
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(ip + ':' + Math.floor(Date.now()/60000)));
  const key = new Request(url.origin + '/.form-limit/' + Array.from(new Uint8Array(digest)).join('-'));
  const cache = caches.default;
  if (await cache.match(key)) return fail(429);
  const data = await request.text();
  if (data.length > 65000 || !new URLSearchParams(data).has('form-name')) return fail(400);
  await cache.put(key,new Response('1',{headers:{'Cache-Control':'public, max-age=65'}}));
  try {
    const sent = await env.CONTACT.fetch('https://contact.internal/submit',{method:'POST',body:data});
    return sent.status === 204 ? new Response(null,{status:204}) : fail(502);
  } catch { return fail(503); }
}
