const paths={
  home:'M3 10 12 3 21 10V21H15V14H9V21H3Z',
  traffic:'M2 13H7L10 4L14 20L17 11H22',
  cells:'M4 20V15M9 20V11M14 20V7M19 20V3',
  incident:'M12 3 22 20H2ZM12 9V13M12 16.5V17',
  moon:'M20.5 14A9 9 0 0 1 10 3.5A9 9 0 1 0 20.5 14Z',
  gauge:'M3 18A10 10 0 1 1 21 18H3ZM12 15L17 9',
  calendar:'M4 5H20V21H4ZM4 10H20M8 3V7M16 3V7'
}
const iconSVG = name => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[name]+'"/></svg>'
const $ = s => document.querySelector(s)
const tabs = [...document.querySelectorAll('nav button')]
const links = [...document.querySelectorAll('aside a')]
links.forEach((a,i)=>a.innerHTML=iconSVG(['home','traffic','cells','incident','moon'][i])+a.textContent.split('　')[1])
tabs.forEach((b,i)=>b.innerHTML=iconSVG(['cells','incident','moon'][i])+b.textContent.split('　')[1])
$('h2 i').innerHTML=iconSVG('traffic')
const search = $('input'), filter = $('select')
let summary, traffic, heat, events, sleep, start
let tab=0, page=0, offset=0
const size=12
const colors={A:'#47dbae',P:'#ffc560',D:'#ff6172',M:'#8496ab',X:'#364559'}
const date = t => new Date(+new Date(t)+offset*60000).toISOString().slice(5,16).replace('T',' ')
const slot = i => date(start+i*300000)
const num = n => n.toLocaleString('en-US')
const gb = n => (n/1e9).toFixed(2)
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')

function graph(){
  const canvas=$('#graph'), w=canvas.clientWidth, h=canvas.clientHeight
  canvas.width=w*2; canvas.height=h*2
  const ctx=canvas.getContext('2d')
  ctx.scale(2,2)
  const values=traffic.bytes.map(n=>n/1e9)
  const max=Math.max(40,Math.ceil(Math.max(...values)/40)*40)
  const x=i=>42+i*(w-64)/(values.length-1)
  const y=n=>h-32-n/max*(h-52)
  ctx.font='12px Segoe UI'; ctx.fillStyle='#b4c6db'
  ctx.strokeStyle='#394e63'; ctx.setLineDash([4,3])
  for(let v=0;v<=max;v+=max/4){
    ctx.fillText(v,3,y(v)+4)
    ctx.beginPath();ctx.moveTo(42,y(v));ctx.lineTo(w-22,y(v));ctx.stroke()
  }
  ctx.textAlign='center'
  for(let i=0;i<576;i+=w<600?144:72) ctx.fillText(i%288===0?'Dec '+slot(i).slice(3,5):slot(i).slice(6),x(i),h-9)
  ctx.setLineDash([]);ctx.strokeStyle='#14efef';ctx.lineWidth=2
  ctx.beginPath()
  values.forEach((v,i)=>ctx.lineTo(x(i),y(v)))
  ctx.stroke()
  const shade=ctx.createLinearGradient(0,10,0,h)
  shade.addColorStop(0,'#00d9dddb');shade.addColorStop(1,'#00ced510')
  ctx.lineTo(w-22,y(0));ctx.lineTo(42,y(0));ctx.fillStyle=shade;ctx.fill()
  const original=ctx.getImageData(0,0,canvas.width,canvas.height)
  canvas.onpointermove=e=>{
    const i=Math.min(575,Math.max(0,Math.round((e.offsetX-42)*575/(w-64))))
    ctx.putImageData(original,0,0)
    ctx.save()
    ctx.strokeStyle='#92fff4';ctx.lineWidth=1
    ctx.beginPath();ctx.moveTo(x(i),10);ctx.lineTo(x(i),y(0));ctx.stroke()
    ctx.beginPath();ctx.arc(x(i),y(values[i]),4,0,Math.PI*2)
    ctx.fillStyle='white';ctx.fill();ctx.restore()
    $('#readout').textContent=slot(i)+' · '+values[i].toFixed(2)+' GB'
  }
  canvas.onpointerleave=()=>{ctx.putImageData(original,0,0);$('#readout').textContent='GB per 5 minutes'}
}

function drawRow(canvas,cell){
  canvas.width=576*4;canvas.height=17
  const ctx=canvas.getContext('2d')
  for(let i=0;i<576;i++){
    ctx.fillStyle=colors[cell.states[i]]
    ctx.fillRect(i*4,0,i%6===5?3:4,17)
  }
  const tip=$('#tip')
  canvas.onpointermove=e=>{
    const i=Math.min(575,Math.floor(e.offsetX*576/canvas.clientWidth))
    tip.textContent=cell.cell_id+' · '+slot(i)+' · '+heat.legend[cell.states[i]]
    tip.hidden=false
    tip.style.left=Math.max(0,Math.min(innerWidth-tip.offsetWidth-6,e.clientX))+'px'
    tip.style.top=Math.max(0,e.clientY-52)+'px'
  }
  canvas.onpointerleave=()=>tip.hidden=true
}

function render(){
  const source=[heat.cells,events.incidents,sleep.periods][tab]
  const q=search.value.trim().toLowerCase()
  const matches=source.filter(r=>[r.cell_id,r.site_id,r.ticket,...(r.cells||[])].some(v=>v?.toLowerCase().includes(q))
    && (!filter.value || [r.vendor,r.status,r.cell_id][tab]===filter.value))
  const first=page*size, visible=matches.slice(first,first+size)
  $('#count').textContent=matches.length+[' cells',' incidents',' periods'][tab]
  $('#range').textContent=matches.length?(first+1)+'–'+(first+visible.length)+' of '+matches.length:'No matches'
  $('#prev').disabled=!page; $('#next').disabled=first+size>=matches.length
  const axis=[0,144,288,432].map(i=>'<span>'+slot(i)+'</span>').join('')
  const heads=[
    ['Cell ID','Cluster','Vendor','<div id="axis">'+axis+'</div>'],
    ['Site','Start','End','Minutes','Affected cells','Status','Ticket'],
    ['Cell ID','Start','End','Minutes','Day 1 GB','Day 2 GB','Busy / matched','Peak users']
  ][tab]
  $('#note').innerHTML=[
    Object.entries(colors).map(([key,c])=>'<span><bdi style="color:'+c+'">■</bdi> '+heat.legend[key]+'</span>').join(''),
    'An incident is planned only when one approved window covers the entire outage.',
    'Full availability and zero traffic for at least 60 minutes. At least 80% of the same slots were busy yesterday.'
  ][tab]
  const rows=visible.map(r=>{
    const fields=tab===0?[r.cell_id,r.cluster,r.vendor]:tab===1?
      [r.site_id,date(r.start_utc),date(r.end_utc),r.minutes,r.cells.join(', '),r.status,r.ticket||'—']:
      [r.cell_id,date(r.start_utc),date(r.end_utc),r.minutes,gb(r.day1_bytes),gb(r.day2_bytes),r.busy_slots+' / '+r.matched_slots,r.max_users]
    return '<tr>'+fields.map(v=>'<td class="'+(v===r.status?r.status:'')+'">'+esc(v)+'</td>').join('')+
      (tab===0?'<td class="map"><canvas></canvas></td>':'')+'</tr>'
  })
  $('#results').innerHTML=visible.length?'<table><thead><tr>'+heads.map(h=>'<th>'+h+'</th>').join('')+
    '</tr></thead><tbody>'+rows.join('')+'</tbody></table>':'No results. Clear the search or filter.'
  document.querySelectorAll('.map canvas').forEach((c,i)=>drawRow(c,visible[i]))
}

function selectTab(i){
  if(links.slice(2).some(a=>a.classList.contains('on')))
    links.slice(2).forEach((a,j)=>a.classList.toggle('on',i===j))
  tab=i;page=0;search.value=''
  tabs.forEach((b,j)=>b.classList.toggle('on',i===j))
  const options=[new Set(heat.cells.map(r=>r.vendor)),['planned','unplanned'],sleep.cell_ids][i]
  filter.replaceChildren(new Option(['All vendors','All statuses','All suspects'][i],''))
  for(const item of options) filter.add(new Option(item,item))
  render()
}

function refresh(){
  $('#dates').innerHTML=iconSVG('calendar')+'Dec '+slot(0).slice(3)+' – Dec '+slot(576).slice(3)+' · 2026'
  graph();render()
}

async function init(){
  const names=['summary','traffic','heatmap','incidents','sleeping']
  ;[summary,traffic,heat,events,sleep]=await Promise.all(names.map(async name=>{
    const response=await fetch('/api/'+name)
    if(!response.ok) throw Error(name)
    return response.json()
  }))
  start=Date.parse(traffic.start_utc)
  const s=summary
  if(s.minimum_down_slots===3) $('#mode').textContent='Updated replay'
  $('#stats').innerHTML=[
    ['traffic','Total Traffic',num(s.traffic_gb)+' GB',num(s.clean_readings)+' clean readings'],
    ['incident','Incidents',events.incidents.length,s.unplanned_incidents+' unplanned · '+s.planned_incidents+' planned'],
    ['moon','Sleeping Cells',s.sleeping_cells,sleep.periods.length+' suspect periods'],
    ['gauge','Mean PRB',s.mean_prb+'%',s.cells+' network cells']
  ].map(([icon,label,value,detail])=>'<div><i>'+iconSVG(icon)+'</i>'+label+'<b>'+value+'</b><small>'+detail+'</small></div>').join('')
  tabs.forEach((b,i)=>b.onclick=()=>selectTab(i))
  links.forEach((a,i)=>a.onclick=()=>{
    links.forEach(l=>l.classList.toggle('on',l===a))
    if(i>=2) selectTab(i-2)
  })
  links[0].classList.add('on')
  document.querySelectorAll('#zone button').forEach((b,i)=>b.onclick=()=>{
    $('#zone .on').classList.remove('on');b.classList.add('on');offset=i*330;refresh()
  })
  search.oninput=filter.onchange=()=>{page=0;render()}
  $('#prev').onclick=()=>{page--;render()}
  $('#next').onclick=()=>{page++;render()}
  selectTab(0);refresh()
  window.onresize=graph
}
init().catch(e=>{$('#stats').textContent='Unable to load reports. Restart the API and refresh.';console.error(e)})
