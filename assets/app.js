/* 時短買い物ラボ — チェックリストの進捗管理（localStorage保存） */
(function () {
  'use strict';

  var KEY = 'kl-kindle-matome-2026w1';
  var list = document.getElementById('book-list');
  if (!list) return;

  var items = Array.prototype.slice.call(list.querySelectorAll('.book'));
  if (!items.length) return;
  var boxes = items.map(function (li) { return li.querySelector('.chk'); });

  var countEl = document.getElementById('kl-count');
  var barEl = document.getElementById('kl-bar');
  var trackEl = document.getElementById('kl-track');
  var spentEl = document.getElementById('kl-spent');
  var nextEl = document.getElementById('kl-next');
  var resetBtn = document.getElementById('kl-reset');
  var doneEl = document.getElementById('kl-done');
  var toastEl = document.getElementById('kl-toast');

  var toastTimer = null;

  function load() {
    try {
      var raw = window.localStorage.getItem(KEY);
      var parsed = raw ? JSON.parse(raw) : {};
      return (parsed && typeof parsed === 'object') ? parsed : {};
    } catch (e) {
      return {};
    }
  }

  function save(state) {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(state));
    } catch (e) {
      /* 保存できない環境でも画面上のチェックは動かす */
    }
  }

  function applyState() {
    var state = load();
    for (var i = 0; i < boxes.length; i++) {
      boxes[i].checked = !!state[boxes[i].value];
    }
  }

  function fmt(n) {
    try { return Number(n).toLocaleString('ja-JP'); }
    catch (e) { return String(n); }
  }

  function toast(text) {
    if (!toastEl) return;
    toastEl.textContent = text;
    toastEl.classList.add('show');
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      toastEl.classList.remove('show');
    }, 1900);
  }

  function render() {
    var n = 0;
    var spent = 0;
    var nextLi = null;

    for (var i = 0; i < items.length; i++) {
      var li = items[i];
      var checked = boxes[i].checked;
      li.classList.toggle('is-checked', checked);
      if (checked) {
        n++;
        spent += Number(li.getAttribute('data-card')) || 0;
      } else if (!nextLi) {
        nextLi = li;
      }
    }

    for (var j = 0; j < items.length; j++) {
      items[j].classList.toggle('is-next', items[j] === nextLi);
    }

    if (countEl) countEl.textContent = String(n);
    if (trackEl) trackEl.setAttribute('aria-valuenow', String(n));
    if (barEl) barEl.style.width = (n / items.length * 100) + '%';
    if (spentEl) spentEl.innerHTML = 'カード払い目安 <b>' + fmt(spent) + '円</b>';

    if (nextEl) {
      if (nextLi) {
        var rank = nextLi.getAttribute('data-rank') || '';
        var titleNode = nextLi.querySelector('.book-title');
        var title = titleNode ? titleNode.textContent : '';
        nextEl.textContent = '次は ' + rank + '冊目：' + title;
        nextEl.title = title;
      } else {
        nextEl.textContent = '全部そろいました！';
        nextEl.removeAttribute('title');
      }
    }

    if (doneEl) doneEl.hidden = (n !== items.length);
  }

  for (var k = 0; k < boxes.length; k++) {
    boxes[k].addEventListener('change', function () {
      var state = load();
      if (this.checked) {
        state[this.value] = true;
      } else {
        delete state[this.value];
      }
      save(state);
      render();
      toast(this.checked ? '✓ 購入済みにしました' : 'チェックを外しました');
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      for (var i = 0; i < boxes.length; i++) boxes[i].checked = false;
      save({});
      render();
      toast('すべてのチェックをリセットしました');
    });
  }

  window.addEventListener('storage', function (e) {
    if (e.key === KEY) {
      applyState();
      render();
    }
  });

  applyState();
  render();
})();
