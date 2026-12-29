// Read only a displayed customer card whose review ID matches the media button.
async function amazonMediaText(page,result,limit=10){
 const candidates=result.data.filter(x=>!x.body && (x.urls.length||x.videos.length)).slice(0,limit)
 if(!candidates.length)return result
 const snap=await page.snapshot({scope:'full_page'})
 if(snap.includes('Quedarse en Amazon.com')){
   await page.click('role:link[name="Quedarse en Amazon.com"]')
   await page.snapshot({scope:'full_page'})
 }
 for(const row of candidates){
   const id=row.review_id
   const selector='button[data-mediatype][data-reviewid="'+id+'"]'
   try{
     for(let step=0;step<5;step++){
       const pos=await page.evaluate(q=>{
         const b=document.querySelector(q),item=b?.closest('li')
         if(!item||item.getAttribute('aria-hidden')!=='true')return null
         const list=[...item.parentElement.children]
         const first=list.findIndex(li=>li.getAttribute('aria-hidden')==='false')
         return {first,dir:list.indexOf(item)>first?'Next':'Previous'}
       },selector)
       if(!pos)break
       const nav='role:button[name="'+pos.dir+' slide"]'
       await page.click(nav)
       await page.waitForFunction(({q,prev})=>{
         const li=document.querySelector(q)?.closest('li')
         return li&&[...li.parentElement.children].findIndex(n=>n.getAttribute('aria-hidden')==='false')!==prev
       },{q:selector,prev:pos.first},{timeout:4200})
     }
     const which=await page.evaluate(q=>{
       const items=[...document.querySelectorAll(q)].filter(b=>b.offsetWidth&&!b.closest('li[aria-hidden=true]'))
       const b=items.find(el=>{const r=el.getBoundingClientRect();return el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))})||items[0]
       return b?.dataset.physicalid
     },selector)
     if(!which||!/^[-+a-zA-Z0-9_.]+$/.test(which))continue
     const button=selector+'[data-physicalid="'+which+'"]'
     await page.evaluate(q=>document.querySelector(q)?.scrollIntoView({behavior:'instant',block:'center',inline:'center'}),button)
     await page.waitForFunction(q=>{
       const el=document.querySelector(q),r=el?.getBoundingClientRect()
       return !!r&&el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))
     },button,{timeout:3000})
     await page.click(button)
     await page.waitForFunction(key=>[...document.querySelectorAll('[data-hook=review]')].some(el=>
       el.offsetWidth && el.id.endsWith('_'+key) && el.querySelector('[data-hook=reviewText]')),id,{timeout:4500})
     const info=await page.evaluate(key=>{
       const el=[...document.querySelectorAll('[data-hook=review]')].find(n=>n.offsetWidth&&n.id.endsWith('_'+key))
       if(!el)return null
       const text=k=>el.querySelector('[data-hook="'+k+'"]')?.innerText?.trim()||''
       return {body:text('reviewText'),date:text('review-date'),variant:text('product-variation-attributes')}
     },id)
     if(info)Object.assign(row,info)
     await page.click('button[aria-label="Close Button"]')
     await page.waitForFunction(()=>![...document.querySelectorAll('[data-hook=review]')].some(n=>n.offsetWidth),null,{timeout:4000})
   }catch(e){
     if(/control|handoff|permission/i.test(String(e)))throw e
     result.note='部分媒体弹窗未读到正文 '+e.name
     break
   }
 }
 return result
}
