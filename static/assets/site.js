(function(){
  var en = document.documentElement.lang === 'en';
  var T = en ? {menuOpen:'Open menu',menuClose:'Close menu',err:'Please fill in the required fields and confirm that you have read the Privacy Notice.',ok:'Thank you, we have received your message and will get back to you shortly.',fail:'Your message could not be sent. Please contact us by phone or e-mail.'}
             : {menuOpen:'Menüyü aç',menuClose:'Menüyü kapat',err:'Lütfen zorunlu alanları doldurun ve KVKK Aydınlatma Metni’ni okuduğunuzu işaretleyin.',ok:'Teşekkürler, mesajınız bize ulaştı. En kısa sürede size dönüş yapacağız.',fail:'Mesajınız gönderilemedi. Lütfen bize telefon veya e-posta ile ulaşın.'};
  var b = document.querySelector('.burger'), m = document.getElementById('mnav'), body = document.body;
  var home = body.classList.contains('is-home');
  function hdr(){
    var h = document.querySelector('header'); document.documentElement.style.setProperty('--hh', h.offsetHeight + 'px');
    var y = Math.max(window.scrollY || 0, (document.scrollingElement || document.documentElement).scrollTop || 0);
    body.classList.toggle('over', home && y < 40 && !(m && m.classList.contains('open')));
  }
  window.addEventListener('scroll', hdr, {passive:true}); window.addEventListener('resize', hdr); hdr();
  if (b && m) {
    b.setAttribute('aria-label', T.menuOpen);
    b.addEventListener('click', function(){ var o = m.classList.toggle('open'); b.setAttribute('aria-expanded', o); b.setAttribute('aria-label', o ? T.menuClose : T.menuOpen); hdr(); });
  }
  if (location.hash.indexOf('#ca-') === 0) { var d = document.querySelector(location.hash); if (d && d.tagName === 'DETAILS') d.open = true; }
  var f = document.getElementById('form'), n = document.getElementById('fnote');
  if (f) f.addEventListener('submit', function(e){
    e.preventDefault();
    if (!f.checkValidity()) { n.textContent = T.err; var bad = f.querySelector(':invalid'); if (bad) bad.focus(); return; }
    var btn = f.querySelector('button[type=submit]'); btn.disabled = true;
    fetch('/', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body:new URLSearchParams(new FormData(f)).toString()})
      .then(function(r){ if (!r.ok) throw 0; f.reset(); n.textContent = T.ok; })
      .catch(function(){ n.textContent = T.fail; })
      .then(function(){ btn.disabled = false; });
  });
})();
