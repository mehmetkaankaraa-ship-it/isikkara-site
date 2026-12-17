// Decap CMS GitHub OAuth. Only the stable Pages host handles callbacks.
const host = 'https://isikkara-site.pages.dev';
const client_id = 'Ov23liJdSGtrAhFgMY9R';
const redirect_uri = host + '/api/callback';
const origins = new Set(['isikkara.com','www.isikkara.com',new URL(host).hostname]);
const random = () => crypto.randomUUID().replaceAll('-','');
const cookie = '__Host-ik_login';
const flags = '; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=';
export async function onRequestGet({request,env,params}) {
  const url = new URL(request.url), q = url.searchParams;
  const headers = new Headers({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex','X-Content-Type-Options':'nosniff'});
  const fail = (status=400) => new Response('Panel oturumu başlatılamadı. Lütfen tekrar deneyin.',{headers,status});
  if (url.origin !== host) return fail(404);
  if (!env.GITHUB_CLIENT_SECRET) return fail(503);
  if (params.action === 'auth') {
    const site = q.get('site_id');
    if (!origins.has(site) || q.get('provider') !== 'github') return fail();
    const state = random(), verifier = random()+random();
    const hash = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier));
    const code_challenge = btoa(String.fromCharCode(...new Uint8Array(hash))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
    const query = new URLSearchParams({client_id,redirect_uri,scope:'public_repo',state,code_challenge,code_challenge_method:'S256'});
    headers.set('Set-Cookie',cookie+'='+[state,verifier,site].join('~')+flags+'600');
    headers.set('Location','https://github.com/login/oauth/authorize?'+query);
    return new Response(null,{status:302,headers});
  }
  if (params.action !== 'callback') return fail(404);
  const session = (request.headers.get('Cookie')||'').split(/;\s*/).find(x=>x.startsWith(cookie+'='));
  const [state,code_verifier,site] = (session||'').slice(cookie.length+1).split('~');
  headers.set('Set-Cookie',cookie+'='+flags+'0');
  const code = q.get('code');
  if (!code || !state || state !== q.get('state') || !code_verifier || !origins.has(site)) return fail();
  try {
    const res = await fetch('https://github.com/login/oauth/access_token',{method:'POST',headers:{Accept:'application/json'},body:new URLSearchParams({client_id,client_secret:env.GITHUB_CLIENT_SECRET,code,code_verifier,redirect_uri})});
    const data = await res.json();
    if (!res.ok || !/^[a-zA-Z0-9_]+$/.test(data.access_token || '')) return fail(403);
    const nonce=random();
    headers.set('Content-Type','text/html; charset=utf-8');
    headers.set('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'; script-src 'nonce-"+nonce+"'");
    const message='authorization:github:success:'+JSON.stringify({provider:'github',token:data.access_token});
    const script = 'const target="https://'+site+'";addEventListener("message",e=>{if(e.source===opener && e.origin===target){opener.postMessage('+JSON.stringify(message)+',target);window.close()}});if(opener)opener.postMessage("authorizing:github",target);';
    return new Response('<!doctype html><meta charset="utf-8"><title>Işık Kara</title>Giriş tamamlanıyor…<script nonce="'+nonce+'">'+script+'</script>',{headers});
  } catch { return fail(502); }
}
