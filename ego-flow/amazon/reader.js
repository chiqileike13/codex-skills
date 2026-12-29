// Amazon US customer reviews only. Ignore the AI summary, seller content and unrelated videos.
function amazonReviews(key) {
 const s=document.querySelector('#customerReviews,#customer-reviews_feature_div')
 const blocked=/sign in to see customer reviews|登录后.*(?:评论|评价)/i.test(s?.innerText||'')
 if(blocked)return {block:true,reason:'请在 Ego Lite 登录 Amazon 后再采集',data:[]}
 if(!s||document.querySelector('#ASIN')?.value!==key||location.hostname!=='www.amazon.com')
   return {reason:'未加载评价区或 ASIN 不一致',data:[]}
 const rows=new Map(), idOK=id=>/^R[A-Z0-9]{8,22}$/.test(id)
 function get(id){
   if(!rows.has(id))rows.set(id,{review_id:id,body:'',date:'',rating:'',urls:[],videos:[],duration:{}})
   return rows.get(id)
 }
 function media(x,url,video,seconds){
   if(!url||!/^https:\/\/m\.media-amazon\.com\/images\/[A-Za-z0-9_+.\/-]+$/.test(url)||url.includes('..'))return
   if(video){
     if(!url.endsWith('.m3u8')||!seconds||seconds>180)return
     if(!x.videos.includes(url))x.videos.push(url)
     x.duration[url]=seconds
   }else if(/\.(jpe?g|png|webp)$/i.test(url)){
     const id=u=>u.split('/').pop().split('.')[0]
     if(!x.urls.some(u=>id(u)===id(url)))x.urls.push(url)
   }
 }
 for(const b of s.querySelectorAll('button[data-mediatype][data-reviewid][data-url]')){
   const d=b.dataset
   if(d.asin!==key||!idOK(d.reviewid)||!['IMAGE','VIDEO'].includes(d.mediatype))continue
   const x=get(d.reviewid)
   const time=(b.querySelector('[class*=cr-video-thumbnail-duration]')?.textContent||b.innerText).match(/(\d+):(\d{2})\s*$/)
   x.rating=b.innerText.match(/([1-5]) out of 5/)?.[1]||''
   media(x,d.url,d.mediatype==='VIDEO',time?60*Number(time[1])+Number(time[2]):0)
 }
 for(const c of s.querySelectorAll('[data-hook=mobley-review-content],[data-hook=review]')){
   if(!idOK(c.id)||!c.offsetWidth||c.closest('[data-hook=media-popover-container]'))continue
   const x=get(c.id),txt=q=>c.querySelector(q)?.innerText?.trim()||''
   x.body=txt('[data-hook=reviewText],[data-hook=review-body]')
   x.date=txt('[data-hook=review-date]')
   x.rating=txt('[data-hook=review-star-rating],[data-hook=cmps-review-star-rating]').match(/[1-5]/)?.[0]||x.rating
   x.variant=txt('[data-hook=product-variation-attributes]')
   for(const img of c.querySelectorAll('img[data-hook=review-image-tile],img.review-image-tile')){
     const owner=img.closest('button[data-reviewid]')?.dataset.reviewid
     if((!owner||owner===c.id)&&!img.closest('[data-mediatype=VIDEO]'))media(x,img.currentSrc||img.src,false)
   }
 }
 const data=[...rows.values()].filter(x=>x.body||x.urls.length||x.videos.length).slice(0,50)
 return {data,view:'Amazon 商品页顶部评价及买家媒体（可能跨变体）',reason:data.length?'':'未读取到可见评价'}
}
