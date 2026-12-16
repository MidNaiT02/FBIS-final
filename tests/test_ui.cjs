// Real HTTP + the actual inline script on a small DOM fixture (not a visual browser).
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {mkdtempSync,copyFileSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const {runInNewContext}=require('node:vm');
const root=resolve(__dirname,'..');
const folder=mkdtempSync(join(tmpdir(),'fbis-crm-ui-')), db=join(folder,'exam.db');
copyFileSync(join(root,'data/qazaq_republic.db'),db);
const child=spawn(process.env.PYTHON||'python',['-u','-m','uvicorn','app:app','--host','127.0.0.1','--port','0'],
 {cwd:root,env:{...process.env,QR_DB:db,QR_BACKUP_DIR:folder},stdio:['ignore','pipe','pipe']});
let stderr='';child.stderr.on('data',v=>stderr+=v);
child.on('exit',()=>rmSync(folder,{recursive:true,force:true}));
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const nodes={};
function el(){
 return {value:'',checked:false,disabled:false,style:{setProperty(){}},classList:{add(){},remove(){},toggle(){}},
   setAttribute(){},querySelector(){return this.innerHTML.includes('type="submit"')?{disabled:false}:null},querySelectorAll(){return []},
   set innerHTML(v){this.html=v;for(const [,id] of v.matchAll(/ id="([\w-]+)"/g))nodes[id]=el()},
   get innerHTML(){return this.html||''},set textContent(v){this.html=String(v)},get textContent(){return this.html||''},insertBefore(){}};
}
for(const id of ['main','nav','loyalty','carttotal','cartcode'])nodes[id]=el();
const document={getElementById:id=>nodes[id]||null,querySelectorAll:()=>[],documentElement:{scrollHeight:100,style:{setProperty(){}}},createElement:el};
async function run(){
 for(let i=0;i<200&&!stderr.includes('Uvicorn running');i++)await pause(40);
 const origin=stderr.match(/http:\/\/127\.0\.0\.1:\d+/)?.[0];assert.ok(origin,stderr);
 const fetchLocal=(u,o)=>fetch(origin+u,o);
 const html=await(await fetchLocal('/')).text();
 const script=[...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi)].map(m=>m[1]).find(x=>x.includes('function startApp'));
 const ctx={document,fetch:fetchLocal,URLSearchParams,setTimeout,clearTimeout,sessionStorage:{getItem(){return null},setItem(){},clear(){}},
  window:{matchMedia(){return{matches:true}},addEventListener(){},innerHeight:100,scrollY:0},MutationObserver:class{observe(){}},requestAnimationFrame(){return 0}};
 const vm=code=>runInNewContext(code,ctx);
 vm(script);
 async function signIn(username,password){
  const r=await(await fetchLocal('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username,password})})).json();
  assert.ok(r.token);ctx.authResult=r;vm('S=authResult');
 }
 await signIn('manager','manager123');
 await ctx.crm();
 assert.match(nodes.crmkpis.innerHTML,/7,500/);
 assert.match(nodes.crmkpis.innerHTML,/624/);
 nodes.crmvaluable.checked=true;
 await ctx.loadCRM(99999);
 assert.match(nodes.crmrows.innerHTML,/621–624 of 624/);
 await ctx.showCustomerHistory(9);
 assert.match(nodes.historybox.innerHTML,/140,100/);
 assert.match(nodes.historybox.innerHTML,/LOYAL10/);
 await ctx.showCustomerHistory(1520);
 assert.doesNotMatch(nodes.historybox.innerHTML,/LOYAL10/);
 await signIn('customer','customer123');
 // Use live API values; recipient is not the loyalty identity.
 await vm("(async()=>{ME=await api('GET','/me');CART=[{variant_id:1,quantity:2}]})()");
 await ctx.quoteCart();
 assert.match(nodes.loyalty.innerHTML,/LOYAL10/);
 assert.match(nodes.carttotal.innerHTML,/17,820/);
 nodes.cartcode.value='LOYAL10';
 await ctx.quoteCart();assert.match(nodes.carttotal.innerHTML,/1,980/);
 const order=await vm("api('POST','/orders',{items:CART,address:'Test address',promo_code:'LOYAL10'})");
 assert.equal(order.total,17820);
 await ctx.myorders();
 assert.match(nodes.main.innerHTML,/LOYAL10 saved 1,980/);
 const reg=await fetchLocal('/api/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'Test Buyer',phone:'+77000009900',username:'crmui',password:'crm-ui-password',city:'Almaty'})});
 assert.equal(reg.status,200);
 await signIn('crmui','crm-ui-password');
 await vm("(async()=>{ME=await api('GET','/me');CART=[{variant_id:1,quantity:2}]})()");
 nodes.cartcode.value='';
 await ctx.quoteCart();
 assert.doesNotMatch(nodes.loyalty.innerHTML,/LOYAL10/);
 assert.match(nodes.carttotal.innerHTML,/19,800/);
 nodes.cartcode.value='LOYAL10';
 await ctx.quoteCart();
 assert.match(nodes.carttotal.innerHTML,/restricted/);
 assert.doesNotMatch(nodes.carttotal.innerHTML,/Place order/);
 console.log('PASS: live HTTP, CRM counts/filter/paging, profiles, VIP quote, saved discount, non-VIP full price and rejection');
}
run().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>child.kill());

