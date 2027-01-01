(() => {
 const form=document.getElementById('billing-form'); if(!form)return;
 const items=document.getElementById('bill-items');
 const first=items.querySelector('.bill-item').cloneNode(true);
 const currency=n=>n.toLocaleString('en-IN',{style:'currency',currency:'INR'});
 function update(){
  let subtotal=0;
  items.querySelectorAll('.bill-item').forEach(row=>{
   subtotal+=Number(row.querySelector('[name=product]').selectedOptions[0]?.dataset.price||0)*Number(row.querySelector('[name=quantity]').value||0);
  });
  const discount=Math.round(subtotal*Number(form.elements.discount_percent.value||0))/100;
  const redemption=Number(form.elements.points_redeemed.value||0)*Number(form.dataset.pointValue);
  const taxable=Math.max(0,subtotal-discount-redemption);
  const tax=Math.round(taxable*Number(form.dataset.tax))/100;
  document.getElementById('bill-breakdown').textContent='Discount '+currency(discount)+' · Points '+currency(redemption)+' · Tax ('+form.dataset.tax+'%) '+currency(tax);
  document.getElementById('bill-estimate').textContent='Estimated total '+currency(taxable+tax);
 }
 document.getElementById('add-bill-item').onclick=()=>{
  const row=first.cloneNode(true);row.querySelector('select').value='';row.querySelector('input').value='1';items.append(row);update();
 };
 items.addEventListener('click',e=>{
  if(e.target.closest('.remove-bill-item')&&items.querySelectorAll('.bill-item').length>1){e.target.closest('.bill-item').remove();update();}
 });
 form.addEventListener('input',update);form.addEventListener('change',update);update();
})();
