const themeBtn = document.getElementById('themeToggle');
if(themeBtn){
  const uid = window.__uid || 'guest';
  const key = 'aidme_theme_'+uid;
  const set = (t)=>{ document.documentElement.setAttribute('data-theme', t); localStorage.setItem(key, t); themeBtn.innerHTML = t==='dark' ? '<i class="ri-moon-clear-line"></i>' : '<i class="ri-sun-line"></i>'; };
  const saved = localStorage.getItem(key) || 'dark';
  set(saved);
  themeBtn.onclick = ()=>{ const next = document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark'; set(next); };
}

const messagesEl = document.getElementById('messages');
if(messagesEl){
  const observer = new MutationObserver(()=>{ messagesEl.scrollTop = messagesEl.scrollHeight; });
  observer.observe(messagesEl, {childList:true});
}

const shareBtn = document.getElementById('shareLink');
if(shareBtn){
  shareBtn.onclick = async ()=>{
    const url = location.origin;
    try{ await navigator.clipboard.writeText(url); shareBtn.innerHTML = '<i class="ri-check-line"></i>'; setTimeout(()=>{ shareBtn.innerHTML = '<i class="ri-link"></i>'; }, 1200); }
    catch{ alert('Copied: '+url); }
  };
}

// Mobile navbar menu
const mmBtn = document.getElementById('mobileMenuBtn');
const mm = document.getElementById('mobileMenu');
if(mmBtn && mm){
  mmBtn.addEventListener('click',(e)=>{ e.stopPropagation(); mm.classList.toggle('show'); });
  document.addEventListener('click',(e)=>{ if(!mm.contains(e.target) && e.target!==mmBtn){ mm.classList.remove('show'); } });
  document.addEventListener('keydown',(e)=>{ if(e.key==='Escape'){ mm.classList.remove('show'); } });
  const mmChat = document.getElementById('mmChat');
  const mmTheme = document.getElementById('mmTheme');
  const mmLink = document.getElementById('mmLink');
  const mmProfile = document.getElementById('mmProfile');
  if(mmChat){ mmChat.onclick = ()=>{ location.href='/chat'; }; }
  if(mmProfile){ mmProfile.onclick = (e)=>{ e.preventDefault(); mm.classList.remove('show'); location.href='/profile'; }; }
  if(mmTheme){ mmTheme.onclick = ()=>{ document.getElementById('themeToggle')?.click(); }; }
  if(mmLink){ mmLink.onclick = ()=>{ document.getElementById('shareLink')?.click(); }; }
}
