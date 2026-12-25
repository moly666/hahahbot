const tg = window.Telegram?.WebApp;
tg?.ready(); tg?.expand();
const $ = id => document.getElementById(id);
function initData(){ return tg?.initData || ""; }
async function api(path, options={}) {
  const r = await fetch(path, {headers:{"Content-Type":"application/json"}, ...options});
  const data = await r.json();
  if(!r.ok) throw new Error(data.detail || "Ошибка запроса");
  return data;
}
$("create").onclick = async () => {
  const btn=$("create"); btn.disabled=true; btn.textContent="Создаём…";
  try{
    const data=await api("/api/offers",{method:"POST",body:JSON.stringify({
      init_data:initData(), nft_url:$("url").value.trim(), nft_title:$("title").value.trim(),
      amount:Number($("amount").value), currency:$("currency").value, hours:Number($("hours").value)
    })});
    $("result").classList.remove("hidden");
    $("result").innerHTML=`<small>ОФФЕР СОЗДАН</small><strong>${data.code}</strong><small>Чтобы поделиться: откройте любой чат и введите @${window.BOT_USERNAME||"ваш_бот"} ${data.code} в строке сообщения (Inline Mode).</small>`;
    await load();
  }catch(e){ alert(e.message); }
  finally{btn.disabled=false;btn.innerHTML='Создать оффер <span>↗</span>';}
};
async function load(){
  if(!initData()){ $("list").textContent="Откройте приложение через Telegram, чтобы увидеть свои офферы."; return; }
  try{
    const rows=await api("/api/offers?init_data="+encodeURIComponent(initData()));
    $("list").innerHTML=rows.length?rows.map(x=>`<div class="item"><span class="status">${x.status}</span><b>${x.title.replaceAll("<","&lt;")}</b><small>${x.amount} ${x.currency} · ${x.code}</small></div>`).join(""):'<div class="empty">Пока офферов нет</div>';
  }catch(e){$("list").textContent=e.message;}
}
$("refresh").onclick=load; load();
