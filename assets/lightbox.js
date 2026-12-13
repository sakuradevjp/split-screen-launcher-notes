// Tap an article image to see it full screen (for readers following the steps on a phone).
// An <img data-full="..."> shows that file instead (the uncropped screenshot).
// Closes on tap, Esc, or the phone's Back button (a history entry is pushed while open).
(function () {
  var css = document.createElement('style');
  css.textContent =
    'figure img{cursor:zoom-in}' +
    '.lb{position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.92);display:flex;' +
    'align-items:center;justify-content:center;overflow:auto;cursor:zoom-out;-webkit-tap-highlight-color:transparent}' +
    '.lb img{max-width:100vw;max-height:100vh;width:auto;height:auto;margin:0;box-shadow:none;border-radius:0;object-fit:contain}';
  document.head.appendChild(css);

  var box = null;
  function close(fromPop) {
    if (!box) return;
    box.remove();
    box = null;
    document.documentElement.style.overflow = '';
    if (!fromPop && history.state && history.state.lb) history.back();
  }
  function open(src, alt) {
    box = document.createElement('div');
    box.className = 'lb';
    box.setAttribute('role', 'dialog');
    var big = document.createElement('img');
    big.src = src;
    big.alt = alt || '';
    box.appendChild(big);
    box.addEventListener('click', function () { close(false); });
    document.body.appendChild(box);
    document.documentElement.style.overflow = 'hidden';
    history.pushState({ lb: 1 }, '');
  }
  document.addEventListener('click', function (e) {
    var t = e.target;
    if (box || !t || t.tagName !== 'IMG' || !t.closest('figure') || t.closest('a')) return;
    e.preventDefault();
    open(t.getAttribute('data-full') || t.currentSrc || t.src, t.alt);
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(false); });
  window.addEventListener('popstate', function () { close(true); });
})();
