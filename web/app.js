const $=id=>document.getElementById(id)
const data=JSON.parse($('issue').textContent)
let lang='zh', current=data.reports[0].channel
function t(zh,en,fi){return {zh,en,fi}[lang]}
function el(parent,tag,text,cls){
 const node=document.createElement(tag)
 if(text!=null)node.textContent=text
 if(cls)node.className=cls
 parent.append(node)
 return node
}
function channelLabel(c){return {economy:t('全球经济','Economy','Talous'),finland:t('芬兰','Finland','Suomi'),kuopio:t('库奥皮奥','Kuopio','Kuopio')}[c]||c}
function links(parent,refs){
 for(const r of refs){
 if(!/^https?:\/\//i.test(r.url))continue
 const a=el(parent,'a',r.source+' ↗')
 a.href=r.url;a.target='_blank';a.rel='noopener noreferrer'
 }
}
function stamp(d){return new Date(d).toLocaleString(lang,{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Shanghai'})}
function render(){
 document.documentElement.lang=lang
 for(const id of ['tabs','news','side','tools'])$(id).replaceChildren()
 const report=data.reports.find(r=>r.channel===current)
 $('title').textContent=t('今日早报','Morning brief','Aamukatsaus')
 $('date').textContent=stamp(report.end_utc)+'  ·  UTC+8'
 for(const r of data.reports){
 const b=el($('tabs'),'button',channelLabel(r.channel)+'  '+r.items.length)
 b.setAttribute('aria-pressed',String(current===r.channel))
 b.onclick=()=>{current=r.channel;render()}
 }
 const stories=report.digest?.stories||[]
 const news=$('news')
 if(!report.items.length)el(news,'p',t('本期没有可用条目，请查看来源状态。','No entries. Check source status.','Ei uutisia. Tarkista lähteet.'),'panel')
 else if(!stories.length||report.digest.status!=='ready')el(news,'p',t('部分或全部 AI 摘要不可用，可直接阅读原文。','Some AI summaries are unavailable. Open the original sources below.','Osa tiivistelmistä puuttuu. Lue alkuperäiset lähteet.'),'note')
 for(const story of stories){
 const text=story.text[lang]||story.text.en
 const article=el(news,'article')
 el(article,'div',stamp(story.published_utc)+'  ·  '+t('重要度','Impact','Merkitys')+' '+story.score+'/100'+(story.text[lang]?'':' · EN'),'meta')
 el(article,'h2',text.summary)
 el(article,'p',t('AI 解读','AI analysis','Tekoälyn arvio')+' · '+text.analysis,'note')
 links(article,story.references)
 }
 const list=el(news,'details')
 list.open=!stories.length
 el(list,'summary',t('全部原文','All sources','Kaikki uutiset')+' · '+report.items.length)
 for(const i of report.items){
 const row=el(list,'div',null,'row')
 links(row,i.references)
 el(row,'small',stamp(i.published_utc))
 }
 const side=$('side')
 const panel=el(side,'div',null,'panel')
 el(panel,'h3',t('订阅源状态','Source health','Lähteiden tila'))
 for(const h of report.health){
 const row=el(panel,'div',null,'row')
 el(row,'span',h.source)
 el(row,'small',h.status==='ok'?'✓  '+h.recent:h.status)
 }
 el(side,'p',t('AI 摘要可能有误。请核对原文，尤其是数字和政策生效日期。','AI summaries can be wrong. Check figures and dates against the originals.','Tarkista luvut ja päivämäärät alkuperäisistä lähteistä.'),'note')
}
$('language').onchange=e=>{lang=e.target.value;render()}
render()
