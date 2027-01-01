(() => {
 document.querySelectorAll('.scanner-widget').forEach(widget=>{
  const input=widget.querySelector('.scanner-code'), status=widget.querySelector('.scanner-status');
  const video=widget.querySelector('video'), start=widget.querySelector('.scanner-camera'), stop=widget.querySelector('.scanner-stop');
  const mode=widget.dataset.scannerMode;let stream=null, frame=0, running=false;
  function end(){running=false;if(frame)cancelAnimationFrame(frame);frame=0;if(stream)stream.getTracks().forEach(t=>t.stop());stream=null;video.srcObject=null;video.hidden=true;stop.hidden=true;start.hidden=false;}
  function use(raw){const code=raw.trim();if(!code){status.textContent='Enter or scan a product code first.';return;}
   if(mode==='lookup'){
    const form=document.getElementById('barcode-lookup-form');
    if(!form.elements.branch.value){status.textContent='Choose a branch first.';return;}
    document.getElementById('lookup-code').value=code;form.requestSubmit();return;
   }
   const rows=[...document.querySelectorAll('#bill-items .bill-item')];
   const options=[...rows[0].querySelector('select').options].filter(o=>o.value&&(o.dataset.barcode===code||o.dataset.sku?.toLowerCase()===code.toLowerCase()));
   if(options.length!==1){status.textContent=options.length?'Multiple products match. Select the product manually.':'No product matches this code in your branch.';return;}
   const id=options[0].value;let row=rows.find(r=>r.querySelector('select').value===id);
   if(row){const qty=row.querySelector('[name=quantity]');qty.value=Number(qty.value||0)+1;}
   else {row=rows.find(r=>!r.querySelector('select').value);if(!row){document.getElementById('add-bill-item').click();row=[...document.querySelectorAll('#bill-items .bill-item')].at(-1);}
    row.querySelector('select').value=id;}
   document.getElementById('billing-form').dispatchEvent(new Event('change',{bubbles:true}));
   status.textContent='Added '+options[0].textContent.trim()+'.';input.value='';input.focus();
  }
  widget.querySelector('.scanner-submit').onclick=()=>use(input.value);
  input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();use(input.value);}});
  stop.onclick=end;window.addEventListener('pagehide',end);
  start.onclick=async()=>{
   if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!('BarcodeDetector' in window)){
    status.textContent='Camera scanning is unavailable in this browser. Use a USB scanner or enter the code.';return;
   }
   try{
    const detector=new BarcodeDetector();stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false});
    video.srcObject=stream;video.hidden=false;await video.play();running=true;start.hidden=true;stop.hidden=false;
    status.textContent='Point the camera at a barcode.';
    const scan=async()=>{if(!running)return;try{const codes=await detector.detect(video);if(codes.length){const value=codes[0].rawValue;end();input.value=value;use(value);return;}}
     catch(e){end();status.textContent='Camera could not read this barcode. Enter the code manually.';return;}
     if(running)frame=requestAnimationFrame(scan);};frame=requestAnimationFrame(scan);
   }catch(e){end();status.textContent='Camera access was unavailable. Use a USB scanner or enter the code.';}
  };
 });
})();
