const $ = (s, root=document) => root.querySelector(s);
const money = value => Number(value || 0).toLocaleString('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2});
const safe = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function noticeContent(message,type='error',title='') {
 const box=document.createElement('div');box.className='notice-card notice-'+type;
 box.setAttribute('role',type==='error'?'alert':'status');
 const icon=document.createElement('span');icon.className='notice-symbol';icon.setAttribute('aria-hidden','true');icon.textContent=type==='error'?'!':'✓';
 const body=document.createElement('div');const heading=document.createElement('strong');
 heading.textContent=title||(type==='error'?'Something needs attention':'Saved successfully');
 const text=document.createElement('p');text.textContent=message;body.append(heading,text);box.append(icon,body);return box;
}
function showInlineNotice(host,message,type='error',title='') {
 if(!host)return;host.replaceChildren();host.hidden=!message;
 if(message)host.append(noticeContent(message,type,title));
}
function initLoginCharacter() {
 const scene=$('.login-visual'), face=$('.character-eyes'), pupils=$('.character-pupils'), password=$('#id_password');
 if(!scene||!face||!pupils||!password)return;
 const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');let frame=0,point=null;
 const update=()=>{
  frame=0;if(!point||scene.classList.contains('cover-eyes')||reduced.matches)return;
  const rect=face.getBoundingClientRect();if(!rect.width)return;
  const dx=point.x-(rect.left+rect.width/2),dy=point.y-(rect.top+rect.height/2);
  const length=Math.max(1,Math.hypot(dx,dy));
  pupils.setAttribute('transform',`translate(${(dx/length*4).toFixed(2)} ${(dy/length*3).toFixed(2)})`);
 };
 const cover=()=>{
  const active=document.activeElement===password||password.value.length>0;
  scene.classList.toggle('cover-eyes',active);
  if(active||reduced.matches)pupils.removeAttribute('transform');
 };
 window.addEventListener('pointermove',e=>{point={x:e.clientX,y:e.clientY};if(!frame)frame=requestAnimationFrame(update)},{passive:true});
 password.addEventListener('focus',cover);password.addEventListener('blur',cover);password.addEventListener('input',cover);
 window.addEventListener('pageshow',cover);reduced.addEventListener('change',cover);cover();
}
function toast(message, type='success') {
 const host=$('#toast-container'); if(!host) return;
 const item=noticeContent(message,type);item.classList.add('notice-toast');host.append(item);
 const close=document.createElement('button');close.type='button';close.className='notice-close';close.textContent='×';close.setAttribute('aria-label','Dismiss notification');close.onclick=()=>item.remove();item.append(close);
 if(type!=='error')setTimeout(()=>item.remove(),4500);
}
async function api(url, options={}) {
 const config={credentials:'same-origin',...options,headers:{'Accept':'application/json',...(options.headers||{})}};
 const method=(config.method||'GET').toUpperCase();
 if(!['GET','HEAD','OPTIONS','TRACE'].includes(method)){
  const csrf=document.querySelector('#csrf-holder input[name=csrfmiddlewaretoken]')?.value;
  if(csrf) config.headers['X-CSRFToken']=csrf;
 }
 if(config.body && !(config.body instanceof FormData)) config.headers['Content-Type']='application/json';
 const response=await fetch(url,config);
 const type=response.headers.get('content-type')||'';
 let data=null;
 if(type.includes('application/json')){
  try{data=await response.json()}catch{throw new Error('The server returned an invalid response. Please try again.');}
 }
 if(response.status===401){location.href='/login/';throw new Error('Your session expired. Please sign in again.');}
 if(!response.ok||data===null){
  const flatten=(value,key='')=>{
   if(Array.isArray(value)) return value.flatMap(v=>flatten(v,key));
   if(value&&typeof value==='object') return Object.entries(value).flatMap(([k,v])=>flatten(v,k));
   const label=key&&!['non_field_errors','detail'].includes(key)?key.replaceAll('_',' ')+': ':'';
   return value==null?[]:[label+String(value)];
  };
  const detail=data?flatten(data).join(' · '):'';
  throw new Error(String(detail||`Request failed (${response.status}). Please try again or contact your administrator.`).slice(0,300));
 }
 return data;
}
function listOf(data){return Array.isArray(data)?data:(data.results||[])}
function setDate(){const el=$('#current-date');if(el)el.textContent=new Intl.DateTimeFormat('en-IN',{weekday:'short',day:'numeric',month:'short',year:'numeric'}).format(new Date());}

async function loadDashboard(){
 try{
  const d=await api('/api/dashboard/'); const s=d.summary||{};
  const set=(id,val)=>{const el=document.getElementById(id);if(el)el.textContent=val};
  set('total-revenue',money(s.total_revenue));set('total-sales',Number(s.total_sales||0).toLocaleString('en-IN'));set('total-expenses',money(s.total_expenses));set('inventory-value',money(s.inventory_value));
  const low=d.low_stock||[];const host=$('#low-stock-list');
  if(host)host.innerHTML=low.length?low.slice(0,6).map(x=>`<div class="stock-row"><div class="stock-product"><span class="stock-product-icon">◇</span><span><b>${safe(x.product__name)}</b><small>${safe(x.branch__name)}</small></span></div><span class="stock-level">${safe(x.quantity)} <small>/ ${safe(x.reorder_level)}</small></span></div>`).join(''):'<div class="empty-inline">No low-stock alerts. Inventory looks healthy.</div>';
  renderRevenueChart(d.monthly_sales||[]);
 }catch(e){toast(e.message,'error');}
}
function renderRevenueChart(rows){
 const canvas=$('#revenue-chart');if(!canvas)return;
 const empty=$('#chart-empty');if(empty)empty.style.display=rows.length?'none':'block';
 const labels=rows.map(r=>{const v=r.month||r.label||'';const d=new Date(v);return Number.isNaN(d.getTime())?String(v):d.toLocaleDateString('en-IN',{month:'short',year:'2-digit'});});const values=rows.map(r=>Number(r.revenue||r.total_revenue||r.total||0));
 if(!window.Chart){
  const ctx=canvas.getContext('2d');if(!ctx||!values.length)return;
  const draw=()=>{const w=canvas.parentElement.clientWidth,h=canvas.parentElement.clientHeight;if(!w||!h)return;
   const ratio=window.devicePixelRatio||1;canvas.width=w*ratio;canvas.height=h*ratio;canvas.style.width=w+'px';canvas.style.height=h+'px';ctx.scale(ratio,ratio);
   const left=52,right=w-18,top=16,bottom=h-30,max=Math.max(...values,1);
   ctx.font='11px sans-serif';ctx.fillStyle='#8792a6';ctx.strokeStyle='#edf0f6';
   for(let i=0;i<=4;i++){const y=bottom-(bottom-top)*i/4;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke();ctx.fillText('₹'+Math.round(max*i/4).toLocaleString('en-IN'),0,y+4)}
   const points=values.map((v,i)=>[left+(right-left)*i/Math.max(1,values.length-1),bottom-(bottom-top)*v/max]);
   ctx.strokeStyle='#7867ef';ctx.lineWidth=2.5;ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();
   points.forEach(([x,y],i)=>{ctx.fillStyle='#7867ef';ctx.beginPath();ctx.arc(x,y,3,0,Math.PI*2);ctx.fill();if(i%Math.max(1,Math.ceil(points.length/6))===0){ctx.fillStyle='#8792a6';ctx.fillText(labels[i],Math.min(x,right-35),h-8)}});
  };draw();if(window.ResizeObserver)new ResizeObserver(draw).observe(canvas.parentElement);return;
 }
 if(window.nexoraChart)window.nexoraChart.destroy();
 window.nexoraChart=new Chart(canvas,{type:'line',data:{labels,datasets:[{label:'Revenue',data:values,borderColor:'#7867ef',backgroundColor:'rgba(120,103,239,.12)',fill:true,tension:.42,borderWidth:2.5,pointRadius:3,pointHoverRadius:6,pointBackgroundColor:'#fff',pointBorderWidth:2}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>money(c.raw)}}},scales:{x:{grid:{display:false},ticks:{color:'#9aa3b5',font:{family:'DM Sans'}}},y:{beginAtZero:true,grid:{color:'#edf0f6'},ticks:{color:'#9aa3b5',callback:v=>v>=1000?`₹${v/1000}k`:`₹${v}`}}}}});
}
const configs={
 inventory:{url:'/api/inventory/',columns:[['product_name','Product'],['branch_name','Branch'],['quantity','Available'],['reorder_level','Reorder level'],['updated_at','Last updated']]},
 sales:{url:'/api/sales/',columns:[['id','Sale #'],['branch','Branch ID'],['customer','Customer ID'],['total_amount','Total'],['created_at','Created']]},
 procurement:{url:'/api/purchase-orders/',columns:[['id','Order #'],['supplier','Supplier ID'],['branch','Branch ID'],['status','Status'],['total_amount','Total'],['created_at','Created']]},
 finance:{url:'/api/expenses/',columns:[['description','Description'],['branch','Branch ID'],['category','Category ID'],['amount','Amount'],['expense_date','Date'],['payment_method','Payment']]},
 activity:{url:'/api/audit-logs/',columns:[['action','Action'],['model_name','Module'],['description','Description'],['created_at','Time']]},
};
function tableMarkup(rows,columns){if(!rows.length)return '<div class="empty-state"><div class="empty-icon">⌁</div><b>No records yet</b><p>Records will appear here when business activity is added.</p></div>';return `<table class="nexora-table"><thead><tr>${columns.map(c=>`<th>${safe(c[1])}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${columns.map(([k,label])=>{let v=r[k];if(k==='total_amount'||k==='amount')v=money(v);if(k==='created_at'&&v)v=new Date(v).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'});if(k==='expense_date'&&v)v=new Date(v+'T00:00:00').toLocaleDateString('en-IN');return `<td>${safe(v===null||v===undefined?'—':v)}</td>`}).join('')}</tr>`).join('')}</tbody></table>`;}
async function loadModule(){const page=window.NEXORA_PAGE;if(!page)return;
 if(page==='branches'){try{const [b,br]=await Promise.all([api('/api/businesses/'),api('/api/branches/')]);$('#business-list').innerHTML=listOf(b).map(x=>`<div class="business-item"><span class="business-logo">${safe((x.name||'B').slice(0,1).toUpperCase())}</span><span><b>${safe(x.name)}</b><small>${safe(x.city||'')}</small></span><span class="role-pill">Business</span></div>`).join('')||'<p class="empty-inline">No business memberships found.</p>';$('#branch-list').innerHTML=tableMarkup(listOf(br),[['name','Branch'],['city','City'],['phone','Phone'],['is_active','Active']]);}catch(e){toast(e.message,'error')}return;}
 const cfg=configs[page];if(!cfg)return;try{const data=await api(cfg.url);const rows=listOf(data);$('#module-content').innerHTML=tableMarkup(rows,cfg.columns);$('#record-count').textContent=`${rows.length} RECORDS`;}catch(e){$('#module-content').innerHTML=`<div class="empty-state"><b>Could not load records</b><p>${safe(e.message)}</p></div>`;toast(e.message,'error')}
}
async function runAssistant(question){const messages=$('#chat-messages');if(!messages)return;const user=document.createElement('div');user.className='chat-bubble user-bubble';user.textContent=question;messages.append(user);const loading=document.createElement('div');loading.className='chat-bubble bot-bubble typing';loading.textContent='NEXORA is reviewing your business context…';messages.append(loading);messages.scrollTop=messages.scrollHeight;
 try{const businessId=$('#assistant-business')?.value;if(!businessId)throw new Error('No active business membership was found.');const result=await api('/api/assistant/ask/',{method:'POST',body:JSON.stringify({question,business_id:businessId})});loading.classList.remove('typing');loading.textContent=result.answer||'No answer was returned.';const source=document.createElement('small');source.className='answer-source';source.textContent=`Based on ${result.data_source||'workspace data'} · ${result.data_period||''}`;loading.append(source);}catch(e){loading.classList.remove('typing');loading.textContent=e.message;}messages.scrollTop=messages.scrollHeight;}
async function runForecast(form){const out=$('#forecast-result');out.classList.remove('hidden');out.innerHTML='<div class="loading-line"></div><p>Training model and preparing forecast…</p>';try{const payload=Object.fromEntries(new FormData(form));const d=await api('/api/ml/forecast/',{method:'POST',body:JSON.stringify(payload)});out.innerHTML=`<div class="forecast-summary"><div><small>Estimated demand</small><strong>${safe(d.total_predicted_demand??d.total_demand??'—')}</strong></div><div><small>Recommended restock</small><strong>${safe(d.inventory?.recommended_restock_quantity??'—')}</strong></div><div><small>Model MAE</small><strong>${safe(d.evaluation?.mean_absolute_error??'—')}</strong></div></div><p class="form-footnote">This is a model estimate, not a guaranteed sales outcome.</p>`;if(d.forecast)out.innerHTML+=`<div class="forecast-days">${d.forecast.map(x=>`<span>${safe(x.date)} <b>${safe(x.predicted_quantity)}</b></span>`).join('')}</div>`;}catch(e){showInlineNotice(out,e.message,'error','Forecast could not be generated')}}

document.addEventListener('DOMContentLoaded',()=>{
 initLoginCharacter();
 setDate();$('#menu-toggle')?.addEventListener('click',()=>$('#sidebar')?.classList.toggle('open'));
 document.querySelectorAll('[data-toggle-password]').forEach(btn=>btn.addEventListener('click',()=>{
  const input=document.getElementById(btn.dataset.togglePassword); if(!input)return;
  const visible=input.type==='password'; input.type=visible?'text':'password';
  const label=visible?'Hide password':'Show password';
  btn.setAttribute('aria-pressed',String(visible));btn.setAttribute('aria-label',label);btn.title=label;
  if(!btn.querySelector('svg'))btn.textContent=visible?'Hide':'Show';
 }));
 const loginPassword=$('#id_password'), capsWarning=$('#caps-warning');
 if(loginPassword&&capsWarning){
  const checkCaps=e=>{capsWarning.hidden=!e.getModifierState('CapsLock')};
  loginPassword.addEventListener('keyup',checkCaps);loginPassword.addEventListener('keydown',checkCaps);
  loginPassword.addEventListener('blur',()=>{capsWarning.hidden=true});
 }
 const p=$('#reg-password');p?.addEventListener('input',()=>{const val=p.value;let score=0;if(val.length>=8)score++;if(/[A-Z]/.test(val)&&/[a-z]/.test(val))score++;if(/[0-9]/.test(val))score++;if(/[^A-Za-z0-9]/.test(val))score++;const bar=$('#strength-bar');if(bar)bar.style.width=`${score*25}%`;const label=$('#strength-label');if(label)label.textContent=['Use at least 8 characters.','Weak password','Fair password','Good password','Strong password'][score];});
 if($('#total-revenue'))loadDashboard();if(window.NEXORA_PAGE&&!window.NEXORA_SERVER_RENDERED)loadModule();$('#refresh-module')?.addEventListener('click',()=>window.NEXORA_SERVER_RENDERED?location.reload():loadModule());
 $('#assistant-form')?.addEventListener('submit',e=>{e.preventDefault();const input=$('#assistant-question');const q=input.value.trim();if(q){input.value='';runAssistant(q)}});document.querySelectorAll('[data-question]').forEach(b=>b.addEventListener('click',()=>runAssistant(b.dataset.question)));
 $('#forecast-form')?.addEventListener('submit',e=>{e.preventDefault();runForecast(e.currentTarget)});
});
