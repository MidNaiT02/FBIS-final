// CRM shares the existing navigation, session, catalogue and API client.
const escapeText = value => {
  const el = document.createElement('span');
  el.textContent = value ?? '';
  return el.innerHTML;
};
const money = amount => fmt(amount) + ' KZT';
const stat = (value, label) => `<div class="k"><b>${value}</b><span>${label}</span></div>`;
const tierLabel = tier => `<span class="tag ${tier}">${tier}</span>`;
const offerText = p => p.promotion
  ? `<div class="msg ok"><strong>${p.promotion.name}</strong> &nbsp; ${p.promotion.code} gives you ${p.promotion.percent}% off automatically at checkout.</div>`
  : `<div class="msg">No active promotion. ${3-p.delivered_orders} more delivered order${p.delivered_orders===2?'':'s'} to reach VIP.</div>`;
const filters = {q:'', segment:'', repeat_only:false, offset:0, limit:20};
let currentProfile, listRequest=0, quoteRequest=0, quoteTimer;
function crm(reset=true){
  if(reset) Object.assign(filters,{q:'',segment:'',repeat_only:false,offset:0});
  $('main').innerHTML=`<section class="card">
    <div class="tools"><h2>Customer relationships</h2><button onclick="loadCustomers(filters.offset)">Refresh</button></div>
    <div class="kpis" id="totals"></div><div id="mix" aria-label="Customer distribution"></div>
    <small>Lifetime delivered orders across stores and online. New 0, Regular 1–2, VIP 3 or more. Repeat buyers have at least two deliveries.</small>
    </section><section class="card"><h2>Customers by delivered spending</h2>
    <form class="tools" id="searchForm">
    <input aria-label="Search customers" id="query" placeholder="Name, phone or ID" maxlength="100">
    <select aria-label="Segment" id="tier"><option value="">All segments</option><option>New</option><option>Regular</option><option>VIP</option></select>
    <label><input type="checkbox" id="repeats"> Repeat buyers only</label>
    <button class="p">Search</button><button type="button" onclick="crm()">Clear</button></form>
    <div id="results" aria-live="polite"></div></section>`;
  $('query').value=filters.q;
  $('tier').value=filters.segment;
  $('repeats').checked=filters.repeat_only;
  $('searchForm').onsubmit=e=>{e.preventDefault(); loadCustomers(0)};
  $('tier').onchange=$('repeats').onchange=()=>loadCustomers(0);
  loadCustomers(filters.offset);
}
async function loadCustomers(offset){
  const request=++listRequest;
  Object.assign(filters,{offset,q:$('query').value.trim(),segment:$('tier').value,repeat_only:$('repeats').checked});
  const params=new URLSearchParams(filters);
  if(!filters.segment) params.delete('segment');
  $('results').textContent='Loading customers…';
  try{
    const d=await api('GET','/crm?'+params);
    if(request!==listRequest || !$('results')) return;
    const counts=Object.entries(d.counts);
    $('totals').innerHTML=stat(fmt(d.total),'All customers')+counts.map(([key,n])=>stat(fmt(n),key+' customers')).join('')+stat(fmt(d.repeat),'Repeat buyers');
    $('mix').innerHTML=counts.map(([key,n])=>{
      const share=n*100/(d.total||1);
      return `<div class="bar"><span>${key}</span><div><i class="${key}" style="width:${share}%"></i></div>${share.toFixed(1)}%</div>`;
    }).join('');
    $('results').innerHTML=d.matches?`<div class="tw"><table><thead><tr><th>Customer</th><th>City</th><th>Segment</th><th>Delivered</th><th>Last 365 days</th><th>Last purchase</th><th>Spend (KZT)</th><th>Promotion</th></tr></thead><tbody>`+
      d.customers.map(p=>`<tr><td><button class="link" onclick="profile(${p.customer_id})">${escapeText(p.name)} (#${p.customer_id})</button></td>
      <td>${escapeText(p.city)}</td><td>${tierLabel(p.segment)}</td><td>${p.delivered_orders} ${p.repeat?'<span class="tag">Repeat</span>':''}</td>
      <td>${p.orders_365d}</td><td>${p.last_purchase?.slice(0,10)||'—'}</td><td>${fmt(p.spending)}</td><td>${p.promotion?.code||'—'}</td></tr>`).join('')+
      `</tbody></table></div><div class="tools"><button ${offset?'':'disabled'} onclick="loadCustomers(${offset-d.limit})">Previous</button>
       ${offset+1}–${offset+d.customers.length} of ${fmt(d.matches)}
       <button ${offset+d.limit>=d.matches?'disabled':''} onclick="loadCustomers(${offset+d.limit})">Next</button></div>`:'No matching customers.';
  }catch(e){if($('results')) $('results').textContent=e.message}
}
async function profile(id){
  const active=$('main').firstElementChild;
  try{
    const p=await api('GET','/crm/customers/'+id);
    if(!active.isConnected) return;
    currentProfile=p;
    document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.id==='t_crm'));
    $('main').innerHTML=`<section class="card">
      <div class="tools"><button onclick="crm(false)">Back to CRM</button><button onclick="profile(${id})">Refresh</button>
      <button class="p" onclick="orderForCustomer()">New order for this customer</button></div>
      <h2>${escapeText(p.name)} (#${id}) ${tierLabel(p.segment)} ${p.repeat?' · Repeat buyer':''}</h2>
      <p>${escapeText(p.phone)} · ${escapeText(p.city)} · Registered ${escapeText(p.created_at?.slice(0,10))}</p>
      <div class="kpis">${stat(money(p.spending),'Delivered spending')+stat(p.delivered_orders,'Delivered orders')+stat(p.orders_365d,'Orders delivered in the last 365 days')+stat(p.last_purchase?.slice(0,10)||'—','Last purchase')}</div>
      ${offerText(p)}</section><section class="card"><h2>Order history (${p.orders.length})</h2>
      <small>Spending includes delivered totals after discounts. Return records have no refund amounts. All amounts are in KZT.</small>
      ${p.orders.length?`<div class="tw"><table id="history"><tr><th>Order / date</th><th>Status</th><th>Channel / store</th><th>Items at list price</th><th>Subtotal</th><th>Promotion</th><th>Discount</th><th>Total</th></tr>`+
      p.orders.map(o=>`<tr><td>#${o.order_id}<br>${escapeText(o.created_at)}</td>
        <td>${escapeText(o.status)}<br>${escapeText(o.delivered_at)}</td><td>${escapeText(o.channel)}<br>${escapeText(o.store)}</td>
        <td>${o.items.map(i=>`${escapeText(i.name)} ${escapeText(i.size)} / ${escapeText(i.colour)} · ${i.quantity} × ${fmt(i.unit_price)}${i.return_reason?' (returned: '+escapeText(i.return_reason)+')':''}`).join('<br>')}</td>
        <td>${fmt(o.subtotal)}</td><td>${o.promo_code?escapeText(o.promo_code)+' ('+o.discount_percent+'%)':'—'}</td>
        <td>${fmt(o.discount_amount)}</td><td><b>${fmt(o.total)}</b></td></tr>`).join('')+'</table></div>':'<p>No orders yet.</p>'}</section>`;
    window.scrollTo(0,0);
  }catch(e){if(active.isConnected)active.append(document.createTextNode(e.message))}
}
function orderForCustomer(){
  show('neworder');
  $('cn').value=currentProfile.name;
  $('ph').value=currentProfile.phone;
  $('ci').value=currentProfile.city;
  scheduleQuote();
}
function checkoutData(){
  return {phone:$('ph').value.trim(),variant_id:+$('va').value,quantity:+$('qt').value,promo_code:$('code').value.trim()};
}
function setupCheckout(){
  for(const id of ['ph','qt','code','pr','va']) $(id).addEventListener(id==='pr'||id==='va'?'change':'input',scheduleQuote);
  scheduleQuote();
}
function scheduleQuote(){
  clearTimeout(quoteTimer);
  const request=++quoteRequest, box=$('quote'), submit=$('submitOrder'), view=$('customerView');
  const data=checkoutData();
  submit.disabled=view.disabled=true;
  $('om').textContent='';
  if(data.phone.replace(/\D/g,'').length<5){box.textContent='Enter a phone number to check loyalty and price.';return}
  box.textContent='Checking price…';
  quoteTimer=setTimeout(async()=>{
    try{
      const r=await api('POST','/checkout/preview',data);
      if(request!==quoteRequest || !box.isConnected)return;
      const summary=`${offerText(r)}<p>Subtotal ${money(r.subtotal)} &nbsp; Discount ${money(r.discount_amount)} &nbsp; <strong>Total ${money(r.total)}</strong></p>`;
      box.innerHTML=`<strong>${escapeText(r.customer_name||'New customer')}</strong> ${tierLabel(r.segment)} · ${r.delivered_orders} delivered`+summary;
      $('customerPrice').innerHTML=summary;
      submit.disabled=view.disabled=false;
    }catch(e){if(request===quoteRequest){box.textContent=e.message}}
  },180);
}
async function place(){
  const submit=$('submitOrder'), data=checkoutData();
  if(submit.disabled)return;
  submit.disabled=true;
  try{
    const r=await api('POST','/orders',{...data,customer_name:$('cn').value.trim(),city:$('ci').value.trim()});
    if(!submit.isConnected)return;
    M('om',escapeText(r.message)+` ${r.promo_code||'No promotion'} · Discount ${money(r.discount_amount)} · Total ${money(r.total)}.
     ${r.low_stock_alert?'In-app low-stock warning: this store is at or below its reorder level.':''}
     <button onclick="profile(${r.customer_id})">View customer history</button>`,r.low_stock_alert?'warn':'ok');
    chk();
  }catch(e){if(submit.isConnected){M('om',escapeText(e.message),'err');submit.disabled=false}}
}
