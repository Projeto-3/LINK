/* Tema claro/escuro, contadores animados e botão de copiar link. */
(function () {
  var raiz = document.documentElement;

  function temaSalvo() { try { return localStorage.getItem('link-tema'); } catch (e) { return null; } }
  function aplicarTema(t) {
    raiz.setAttribute('data-bs-theme', t);
    var b = document.getElementById('alternar-tema');
    if (b) {
      b.setAttribute('aria-pressed', t === 'dark' ? 'true' : 'false');
      b.querySelector('i').className = t === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
    }
  }
  var inicial = temaSalvo() || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  aplicarTema(inicial);

  document.addEventListener('DOMContentLoaded', function () {
    aplicarTema(raiz.getAttribute('data-bs-theme'));
    var botao = document.getElementById('alternar-tema');
    if (botao) botao.addEventListener('click', function () {
      var novo = raiz.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
      aplicarTema(novo);
      try { localStorage.setItem('link-tema', novo); } catch (e) {}
    });

    // contadores animados (respeita "reduzir movimento")
    var reduzir = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    document.querySelectorAll('[data-contar]').forEach(function (el) {
      var alvo = parseFloat(el.getAttribute('data-contar')) || 0;
      var prefixo = el.getAttribute('data-prefixo') || '';
      var fmt = function (n) { return prefixo + Math.round(n).toLocaleString('pt-BR'); };
      if (reduzir || !('IntersectionObserver' in window)) { el.textContent = fmt(alvo); return; }
      el.textContent = fmt(0);
      new IntersectionObserver(function (entradas, obs) {
        entradas.forEach(function (e) {
          if (!e.isIntersecting) return;
          obs.unobserve(el);
          var inicio = performance.now(), dur = 1200;
          (function passo(agora) {
            var p = Math.min(1, (agora - inicio) / dur);
            el.textContent = fmt(alvo * (1 - Math.pow(1 - p, 3)));
            if (p < 1) requestAnimationFrame(passo);
          })(inicio);
        });
      }).observe(el);
    });

    // copiar link / código Pix
    document.querySelectorAll('[data-copiar]').forEach(function (b) {
      b.addEventListener('click', function () {
        var texto = b.getAttribute('data-copiar') === 'pagina' ? location.href
          : document.getElementById(b.getAttribute('data-copiar')).value;
        var original = b.innerHTML;
        var ok = function () { b.innerHTML = '<i class="bi bi-check2"></i> Copiado!'; setTimeout(function () { b.innerHTML = original; }, 1800); };
        if (navigator.clipboard) navigator.clipboard.writeText(texto).then(ok); else ok();
      });
    });
  });
})();
