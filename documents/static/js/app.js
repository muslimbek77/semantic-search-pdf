(() => {
  const appendHighlighted=(element,text,query,semanticTerms=[])=>{
    const queryTerms=query.match(/[\p{L}\p{N}]+/gu)||[];
    const terms=[...new Set([...queryTerms,...semanticTerms])].filter(term=>term.length>2).sort((a,b)=>b.length-a.length);
    if(!terms.length){element.textContent=text;return;}
    const escaped=terms.map(term=>term.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
    const boundary='[^\\p{L}\\p{M}\\p{N}_]';
    const pattern=new RegExp(`(^|${boundary})(${escaped.join('|')})(?=$|${boundary})`,'giu');let cursor=0,match;
    while((match=pattern.exec(text))!==null){
      const start=match.index+match[1].length,end=start+match[2].length;
      element.append(document.createTextNode(text.slice(cursor,start)));
      const mark=document.createElement('mark');mark.textContent=match[2];element.append(mark);
      cursor=end;pattern.lastIndex=end;
    }
    element.append(document.createTextNode(text.slice(cursor)));
  };
  const cookie = name => document.cookie.split('; ').find(row => row.startsWith(name + '='))?.split('=')[1] || '';
  const csrf = decodeURIComponent(cookie('csrftoken'));
  const jsonHeaders = {'Accept':'application/json','X-CSRFToken':csrf};
  const form = document.getElementById('search-form');
  if (form) form.addEventListener('submit', async event => {
    event.preventDefault();
    const query = document.getElementById('search-query').value.trim();
    const results = document.getElementById('results'), loading = document.getElementById('search-loading'), error = document.getElementById('search-error');
    results.replaceChildren(); error.classList.add('d-none');
    if (!query) { error.textContent = 'Qidiruv so\'rovini kiriting.'; error.classList.remove('d-none'); return; }
    loading.classList.remove('d-none');
    try {
      const response = await fetch(`${form.action}?q=${encodeURIComponent(query)}`, {headers:{'Accept':'application/json'}});
      const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Qidiruvda xatolik yuz berdi.');
      if (!data.results.length) { const empty = document.createElement('div'); empty.className='result-card text-center text-secondary'; empty.textContent='Mos matn topilmadi. Hujjat yuklangan va “Tayyor” holatida ekanini tekshiring.'; results.append(empty); return; }
      const note=document.createElement('p'); note.className='result-note'; note.textContent='Natijalar ma’no o‘xshashligi va o‘zbekcha atama sinonimlari bo‘yicha saralandi. Sariq belgilarda so‘rov so‘zlari va mos ma’nodoshlar ko‘rsatilgan. Foiz E5 modelining cosine o‘xshashligini ko‘rsatadi.'; results.append(note);
      data.results.forEach(result => {
        const card=document.createElement('article'); card.className='result-card';
        const head=document.createElement('div'); head.className='result-head';
        const title=document.createElement('div'); const link=document.createElement('a'); link.href=result.url; link.target='_blank'; link.rel='noopener'; link.textContent=result.document; title.append(link);
        const meta=document.createElement('div'); meta.className='result-meta'; meta.textContent=`Sahifa: ${result.page}`; head.append(title,meta);
        const text=document.createElement('p'); text.className='result-text'; appendHighlighted(text,result.content,query,data.highlight_terms||[]);
        const score=document.createElement('div'); score.className='score-line'; const label=document.createElement('span'); label.textContent=`O'xshashlik: ${result.percentage.toFixed(2)}%`;
        const track=document.createElement('div'); track.className='score-track'; const bar=document.createElement('span'); bar.style.width=`${result.percentage}%`; track.append(bar); score.append(label,track);
        card.append(head,text,score); results.append(card);
      });
    } catch (err) { error.textContent=err.message; error.classList.remove('d-none'); }
    finally { loading.classList.add('d-none'); }
  });
  const input=document.getElementById('pdf-input'), uploadForm=document.getElementById('upload-form'), zone=uploadForm;
  const uploadFile=file=>{
    if (!file) return;
    if (!(file.name.toLowerCase().endsWith('.pdf') && (file.type==='application/pdf' || !file.type))) { const e=document.getElementById('upload-error'); e.textContent='Faqat PDF fayl yuklash mumkin.';e.classList.remove('d-none');return; }
    const body=new FormData(uploadForm); body.set('file',file);
    const xhr=new XMLHttpRequest(); xhr.open('POST',uploadForm.action); xhr.setRequestHeader('X-CSRFToken',csrf); xhr.setRequestHeader('Accept','application/json');
    const progress=document.getElementById('upload-progress'), bar=progress.querySelector('.progress-bar'); progress.classList.remove('d-none');
    xhr.upload.onprogress=event=>{if(event.lengthComputable){const pct=Math.round(event.loaded/event.total*100);bar.style.width=`${pct}%`;bar.textContent=`${pct}%`;}};
    xhr.onload=()=>{let data={};try{data=JSON.parse(xhr.responseText);}catch{} if(xhr.status>=200&&xhr.status<300){location.reload();}else{const e=document.getElementById('upload-error');e.textContent=data.error||'Faylni yuklab bo\'lmadi.';e.classList.remove('d-none');progress.classList.add('d-none');}};
    xhr.onerror=()=>{const e=document.getElementById('upload-error');e.textContent='Tarmoq xatosi. Qayta urinib ko\'ring.';e.classList.remove('d-none');};xhr.send(body);
  };
  document.getElementById('browse-button')?.addEventListener('click',()=>input.click()); input?.addEventListener('change',()=>uploadFile(input.files[0]));
  zone?.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('dragover');}); zone?.addEventListener('dragleave',()=>zone.classList.remove('dragover'));
  zone?.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('dragover');uploadFile(e.dataTransfer.files[0]);});
  document.querySelectorAll('.delete-button').forEach(button=>button.addEventListener('click',async()=>{if(!confirm('Hujjatni o\'chirasizmi?'))return;const response=await fetch(button.dataset.url,{method:'DELETE',headers:jsonHeaders});if(response.ok)button.closest('.document-row').remove();else alert('Hujjatni o\'chirib bo\'lmadi.');}));
  document.querySelectorAll('.retry-button').forEach(button=>button.addEventListener('click',async()=>{const response=await fetch(button.dataset.url,{method:'POST',headers:jsonHeaders,body:new URLSearchParams({action:'retry'})});if(response.ok)location.reload();else alert('Qayta ishlashni boshlash imkoni bo\'lmadi.');}));
  const refresh=async()=>{let hasPending=false;const rows=[...document.querySelectorAll('.document-row[data-document-id]')];for(const row of rows){const id=row.dataset.documentId;try{const response=await fetch(`/api/documents/${id}/status/`);if(!response.ok)continue;const doc=await response.json();const status=row.querySelector('.status');if(status){status.className=`status status-${doc.status}`;status.textContent=doc.status_label;}if(doc.status==='queued'||doc.status==='processing')hasPending=true;const info=row.querySelector('.document-info');if(info){const error=info.querySelector('small');if(doc.error && !error){const small=document.createElement('small');small.className='text-danger';small.textContent=doc.error;info.append(small);}}if(doc.status==='failed'&&!row.querySelector('.retry-button'))location.reload();}catch{}}
    if(hasPending)setTimeout(refresh,3000);
  };
  const documentList=document.getElementById('document-list');
  if(documentList&&documentList.querySelector('.status-queued, .status-processing'))setTimeout(refresh,3000);
  const initialQuery=new URLSearchParams(location.search).get('q');
  if(initialQuery&&form){document.getElementById('search-query').value=initialQuery;form.requestSubmit();}
})();
