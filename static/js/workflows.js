const workflowDefs = {
 inventory: {product:'Product', stock:'Stock adjustment'},
 procurement: {supplier:'Supplier', order:'Purchase order', receipt:'Goods receipt'},
 finance: {expense:'Expense', category:'Expense category'}
};
const schemas = {
 product: [['branch','branch'],['name','text'],['sku','optional'],['barcode','optional'],['cost_price','decimal'],['selling_price','decimal'],['initial_quantity','integer'],['reorder_level','integer'],['description','optional']],
 stock: [['branch','branch'],['product','product'],['quantity','integer'],['reorder_level','integer'],['notes','optional']],
 supplier: [['branch','branch'],['name','text'],['email','optional'],['phone','optional'],['address','optional']],
 category: [['branch','branch'],['name','text']],
 order: [['branch','branch'],['supplier','supplier'],['items','orderitems']],
 receipt: [['purchase_order','order'],['payment_method','payment'],['reference','optional'],['notes','optional'],['items','receiptitems']],
 expense: [['branch','branch'],['category','category'],['description','text'],['amount','decimal'],['payment_method','payment'],['expense_date','date']]
};
const sources = {branch:'/api/branches/',product:'/api/products/',supplier:'/api/suppliers/',
 category:'/api/expense-categories/',order:'/api/purchase-orders/'};
const titles = {sku:'Product code (SKU, optional)',initial_quantity:'Opening stock',reorder_level:'Low-stock threshold',
 purchase_order:'Purchase order',payment_method:'Payment method',cost_price:'Cost price (₹)',selling_price:'Selling price (₹)'};
let workflowData = {}, activeWorkflow = '';
function fieldLabel(key) {return titles[key] || key.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());}
function optionMarkup(type, rows) {
 return rows.map(x=>{
  let label=x.name || ('#'+x.id);
  if(type==='branch') label=(x.business_name||'')+' · '+x.name;
  if(type==='order') label='PO #'+x.id+' · '+x.status+' · '+x.total_amount;
  if(type==='product') label=x.name+' · '+x.sku;
  return '<option value="'+safe(x.id)+'">'+safe(label)+'</option>';
 }).join('');
}
function control(key,type) {
 let input;
 if(sources[type]) {
  let rows=workflowData[type]||[];
  if(type==='order') rows=rows.filter(x=>['ORDERED','PARTIAL'].includes(x.status));
  input='<select name="'+key+'" required><option value="">Select '+safe(type)+'</option>'+optionMarkup(type,rows)+'</select>';
 } else if(type==='payment') {
  input='<select name="'+key+'" required><option value="">Select payment method</option><option value="CASH">Cash</option><option value="UPI">UPI</option><option value="CARD">Card</option><option value="BANK">Bank transfer</option><option value="UNSPEC">Not specified</option></select>';
 } else {
  const numeric=['decimal','integer'].includes(type);
  const value=numeric?(key==='reorder_level'?'10':'0'):'';
  input='<input name="'+key+'" type="'+(numeric?'number':type==='date'?'date':'text')+'" '+
   (numeric?'min="0" step="'+(type==='decimal'?'0.01':'1')+'" value="'+value+'" ':'')+(type==='optional'?'':'required')+'>';
 }
 const hint=key==='sku'?'<small>A stock keeping unit is your product code. Leave blank to generate one.</small>':'';
 return '<label class="workflow-field">'+safe(fieldLabel(key))+input+hint+'</label>';
}
function itemRow(type) {
 const options=type==='orderitems'?optionMarkup('product',workflowData.product||[]):'';
 return '<div class="workflow-item"><select class="item-product" required><option value="">Select item</option>'+options+
  '</select><input class="item-quantity" type="number" min="1" value="1" required aria-label="Quantity">'+
  (type==='orderitems'?'<input class="item-cost" type="number" min="0.01" step="0.01" placeholder="Unit cost" required>':'')+
  '<button type="button" class="remove-item outline-button" aria-label="Remove item">×</button></div>';
}
function receiptOptions(order) {
 return '<option value="">Select received item</option>'+(order?.items||[])
  .filter(x=>x.received_quantity<x.quantity)
  .map(x=>'<option value="'+safe(x.id)+'">'+safe(x.product_name)+' ('+safe(x.quantity-x.received_quantity)+' remaining)</option>').join('');
}
function filterWorkflow() {
 const form=$('#workflow-form'), branch=form.querySelector('[name=branch]');
 const business=(workflowData.branch||[]).find(x=>String(x.id)===branch?.value)?.business;
 if(!branch) return;
 for(const type of ['supplier','category','product']) {
  const selects=[...form.querySelectorAll('[name="'+type+'"]')];
  if(type==='product' && activeWorkflow==='order') selects.push(...form.querySelectorAll('.item-product'));
  selects.forEach(select=>{
   const old=select.value;
   const rows=(workflowData[type]||[]).filter(x=>!business||String(x.business)===String(business));
   select.innerHTML='<option value="">Select '+type+'</option>'+optionMarkup(type,rows);
   if([...select.options].some(x=>x.value===old)) select.value=old;
  });
 }
}
function renderWorkflow(kind) {
 activeWorkflow=kind;
 $('#workflow-title').textContent='Add '+(workflowDefs[window.NEXORA_PAGE]?.[kind]||kind);
 showInlineNotice($('#workflow-error'),'');
 $('#workflow-fields').innerHTML=schemas[kind].map(([key,type])=>type.endsWith('items')?
  '<div class="workflow-items" data-type="'+type+'"><b>Items</b>'+itemRow(type)+'<button type="button" class="add-item outline-button">＋ Add item</button></div>':
  control(key,type)).join('');
 const fields=$('#workflow-fields');
 const order=fields.querySelector('[name=purchase_order]');
 const selectedOrder=()=> (workflowData.order||[]).find(x=>String(x.id)===order?.value);
 if(order) order.onchange=()=>fields.querySelectorAll('.item-product').forEach(s=>s.innerHTML=receiptOptions(selectedOrder()));
 fields.querySelectorAll('.add-item').forEach(button=>button.onclick=()=>{
  const type=button.parentElement.dataset.type;
  button.insertAdjacentHTML('beforebegin',itemRow(type));
  if(type==='receiptitems') button.previousElementSibling.querySelector('.item-product').innerHTML=receiptOptions(selectedOrder());
  else filterWorkflow();
 });
 fields.onclick=e=>{
  const button=e.target.closest('.remove-item');
  if(button) {
   const row=button.closest('.workflow-item');
   if(row.parentElement.querySelectorAll('.workflow-item').length>1) row.remove();
  }
 };
 fields.querySelector('[name=branch]')?.addEventListener('change',filterWorkflow);
 filterWorkflow();
}
document.addEventListener('DOMContentLoaded',()=>{
 const defs=workflowDefs[window.NEXORA_PAGE]; if(!defs) return;
 const select=$('#workflow-select'), open=$('#open-workflow'), dialog=$('#workflow-dialog');
 select.innerHTML=Object.entries(defs).map(([k,v])=>'<option value="'+k+'">'+safe(v)+'</option>').join('');
 const updateLabel=()=>open.textContent='＋ '+(defs[select.value]||'Add');
 select.addEventListener('change',updateLabel); updateLabel();
 $('#close-workflow').onclick=()=>dialog.close();
 open.onclick=async()=>{
  open.disabled=true;
  try {
   const kind=select.value, needed=new Set(schemas[kind].map(x=>x[1]).filter(t=>sources[t]));
   if(kind==='order') needed.add('product');
   await Promise.all([...needed].map(async type=>{workflowData[type]=listOf(await api(sources[type]));}));
   renderWorkflow(kind); dialog.showModal();
  } catch(e) {toast(e.message,'error');} finally {open.disabled=false;}
 };
 $('#workflow-form').onsubmit=async e=>{
  e.preventDefault();
  const form=e.currentTarget, data=Object.fromEntries(new FormData(form)), kind=activeWorkflow;
  const items=form.querySelector('.workflow-items');
  if(items) data.items=[...items.querySelectorAll('.workflow-item')].map(row=>{
   const id=Number(row.querySelector('.item-product').value), qty=Number(row.querySelector('.item-quantity').value);
   return kind==='receipt'?{purchase_order_item:id,quantity_received:qty}:{product:id,quantity:qty,unit_cost:row.querySelector('.item-cost').value};
  });
  let url,body=data;
  if(['product','supplier','category'].includes(kind)) {url='/api/workspace-records/';body={kind,record:data};}
  else url=({stock:'/api/stock-adjustments/',order:'/api/purchase-orders/',receipt:'/api/goods-receipts/create/',expense:'/api/expenses/'})[kind];
  const button=form.querySelector('[type=submit]');button.disabled=true;
  try {await api(url,{method:'POST',body:JSON.stringify(body)});dialog.close();location.reload();}
  catch(err) {showInlineNotice($('#workflow-error'),err.message,'error','Record could not be saved');} finally {button.disabled=false;}
 };
 document.querySelectorAll('[data-mark-ordered]').forEach(button=>button.onclick=async()=>{
  button.disabled=true;
  try {await api('/api/purchase-orders/'+button.dataset.markOrdered+'/mark-ordered/',{method:'POST',body:'{}'});location.reload();}
  catch(err) {toast(err.message,'error');button.disabled=false;}
 });
});
