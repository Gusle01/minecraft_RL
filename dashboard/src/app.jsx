import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'

const fmt=(n,d=1)=>Number.isFinite(n)?n.toLocaleString('ko-KR',{maximumFractionDigits:d}):'—'
const clock=n=>n==null?'—':[Math.floor(n/3600),Math.floor(n/60)%60,Math.floor(n%60)].map(v=>String(v).padStart(2,'0')).join(':')
const names={train:'학습',evaluate:'평가',random:'무작위',amnesia:'기억 초기화 평가'}
function Metric({label,value}) {
 return <div className="metric"><small>{label}</small><strong>{value}</strong></div>
}
function Graph({data,field,title,color}){
 const values=data.map(p=>p[field]), low=Math.min(0,...values), high=Math.max(0.00001,...values)
 const points=values.map((v,i)=>[i*350/Math.max(1,values.length-1),5+70*(high-v)/(high-low)].join(',')).join(' ')
 return <article><h3>{title}<b style={{color}}>{fmt(values.at(-1),5)}</b></h3>
 <svg viewBox="0 0 350 80" preserveAspectRatio="none" aria-label={title}>
 {[5,40,75].map(y=><path key={y} d={'M0 '+y+'H350'} stroke="#2c3938"/>)}
 <polyline points={points} stroke={color} strokeWidth="2" fill="none"/></svg>
 <small>{data.length?'스텝 '+data[0].step+' – '+data.at(-1).step:'관측 대기 중'}</small></article>
}
const params={learning_rate:'학습률',curiosity:'호기심 가중치',entropy:'엔트로피 계수',rollout:'업데이트 간격',save_every:'저장 간격',keep:'보관 개수'}
const itemName=id=>id?.replace('minecraft:','').replaceAll('_',' ')
function Journey({m}){
 const j=m.guide?.journey
 if(!j)return null
 const t=j.totals, rate=(a,b)=>b?fmt(100*(a||0)/b)+'%':'—'
 const entries=o=>Object.entries(o).map(([k,n])=>itemName(k)+' '+n).join(' · ')||'기록 없음'
 return <article id="journey">
 <h3>성장 목표　{j.destination}<small>이번 생애 보유 기록　{j.done.filter(Boolean).length} / {j.plan.length}</small></h3>
 <div className="actions">{j.plan.map((v,i)=><span style={j.done[i]?{}:{background:'#222b32',color:'#acbfc6'}} key={v}>{j.done[i]?'✓ ':''}{v}</span>)}</div>
 <p>첫 미달성 항목　{j.done.every(Boolean)?'모두 달성':j.stage+' '+j.count+' / '+j.need}　·　채굴 {fmt(j.mining*100,0)}%　·　제련 {fmt(j.cooking*100,0)}%　{j.waiting>0?'회수 확인 중':''}</p>
 <div className="stats">
 <Metric label="성장 항목 달성률" value={rate(j.done.filter(Boolean).length,j.plan.length)}/>
 <Metric label="채굴 완료 / (완료+중단)" value={rate(t.mined,(t.mined||0)+(t.interrupted||0))}/>
 <Metric label="최근 달성 평균 · 부활 후 스텝" value={fmt(j.history.length?j.history.reduce((a,e)=>a+e[1],0)/j.history.length:null,0)}/>
 <Metric label="채굴 완료 / 중단" value={(t.mined||0)+' / '+(t.interrupted||0)}/>
 <Metric label="회수 확인 / 채굴" value={rate(t.pickup,t.mined)}/>
 <Metric label="제작 확인 / 요청" value={rate(t.crafted,t.requests)}/>
 <Metric label="성공 / 실패 경험" value={(t.success||0)+' / '+(t.failure||0)}/>
 <Metric label="경험 저장 수" value={fmt(m.replay_size,0)}/>
 <Metric label="게임 응답과 관측 처리" value={fmt(m.bridge_ms,0)+' ms'}/>
 </div>
 <p>기억한 위치　{entries(j.memory)}</p>
 <details><summary>이번 실행의 성장 기록과 사망 당시 상황</summary>
 <p>{j.history.map(([name,n])=>name+' '+n+'스텝').join(' · ')||'성장 기록 대기 중'}</p>
 <p>{entries(j.deaths)}</p>
 <small>성장은 부활 후 경과 스텝 기준입니다. 회수와 제작은 해당 시간 안에 확인한 이벤트를 집계합니다. 사망 당시 정보는 추정에 사용합니다.</small></details>
 </article>
}
function Book({m}){
 const k=m.knowledge
 const [list,setList]=useState([]),[query,setQuery]=useState('')
 if(!k||!m.use_items)return null
 const recipes=list.filter(r=>[r.out.id,...r.ingredients.flat()].some(id=>itemName(id).includes(query.toLowerCase().replaceAll('_',' '))))
 const recipe=r=><p key={r.id}><b>{itemName(r.out.id)} × {r.out.count}</b> · {r.table?'제작대 필요':'2×2 가능'} · {r.width?r.width+'칸 너비':'자유 배치'} {r.ready===true?' · 제작 가능':r.ready===false?' · 조건 미충족':''}<br/><small>{r.ingredients.map(a=>a.map(itemName).join('/')||'빈칸').join(' · ')}</small></p>
 const t=k.target
 return <article style={{overflowWrap:'anywhere'}}><h3>아이템과 제작 <small>{k.grid}×{k.grid} · 제작 가능 {k.ready} / {k.catalog}</small></h3>
 <div className="actions">{['일반','설치','사용','손에 들기','제작·관리'].map((v,i)=><span key={v}>{v} {fmt(m.option_probs[i]*100)}%</span>)}</div>
 <p>선택한 행동　{m.operation} {({rejected:'거절',equipped:'선택 완료',requested:'제작 요청',collected:'결과 회수',transfer_requested:'이동 요청'})[k.result]}</p>
 <p>손에 든 아이템　{itemName(k.hand?.id)||'빈손'}　{t?.speed!=null&&`대상 경도 ${t.hardness} · 채굴 속도 ${fmt(t.speed)} · 도구 ${t.suitable?'적합':'부적합'}`}</p>
 {Object.entries(k.inventory).map(([i,a])=><p key={i}>{+i+1}번　{itemName(a.id)} × {a.count} <small>{[a.food>0&&'허기 회복 '+a.food,a.tool,a.max>0&&'내구도 '+a.remaining+'/'+a.max,a.place&&'설치 가능 · 경도 '+a.hardness,a.fuel>0&&'연료 '+a.fuel+'틱'].filter(Boolean).join(' · ')}</small></p>)}
 <details><summary>재료가 충분한 제작법 {k.recipes.length}개</summary>{k.recipes.map(recipe)}</details>
 <details onToggle={async e=>{if(e.currentTarget.open)setList(await (await fetch('/recipes')).json())}}>
 <summary>전체 제작법 검색</summary><input placeholder="영문 아이템 또는 재료" value={query} onChange={e=>setQuery(e.target.value)}/> {recipes.length}개
 <div style={{maxHeight:320,overflow:'auto'}}>{recipes.map(recipe)}</div></details></article>
}

function App(){
 const [s,set]=useState(null),[error,fail]=useState(''),[offline,net]=useState(false)
 const [limit,steps]=useState(0),[file,choose]=useState(''),[reports,report]=useState([])
 useEffect(()=>{
  let alive=true,timer
  async function poll(){
   try{let next=await (await fetch('/state')).json();if(alive){set(next);net(false)}}
   catch{net(true)}
   if(alive)timer=setTimeout(poll,300)
  }
  poll();return ()=>{alive=false;clearTimeout(timer)}
 },[])
 useEffect(()=>{if(s&&!s.active)fetch('/reports').then(r=>r.json()).then(report).catch(()=>{})},[s?.active])
 async function send(op,extra={}){
  fail('')
  try{
   const r=await fetch('/command',{method:'POST',headers:{'Content-Type':'application/json','X-Genesis':'local'},
    body:JSON.stringify({op,limit,...extra})})
   if(!r.ok){let e=await r.json();fail(typeof e.detail==='string'?e.detail:'입력값 범위를 확인하세요')}
  }catch{fail('제어 서버 연결 실패')}
 }
 if(!s)return <main>관제 서버 연결 중…</main>
 const m=s.metrics,h=s.hardware,busy=s.active,paused=s.status==='일시정지'
 const src='/frame/',stamp='?s='+m.tick+'-'+m.steps
 return <main>
 <header><div className="brand"><i/> GENESIS <small> / 자율 학습 관제실</small></div>
 {!offline&&<span className={s.sleep_guard==='on'?'active':s.sleep_guard==='failed'?'error':''}>
 자동 절전 방지 · {({on:'켜짐',off:'해제',failed:'요청 실패',unsupported:'지원되지 않음'})[s.sleep_guard]||'확인 중'}</span>}
 <span className={busy?'active':''}>● {offline?'연결 끊김':(names[s.mode]||'')+' '+s.status}</span></header>
 {(error||s.error)&&<p className="error">{error||s.error}</p>}
 <div className="bar">
 <button className="primary" disabled={busy} onClick={()=>send('train')}>▶ 학습 시작</button>
 <button disabled={!busy} onClick={()=>send(paused?'resume':'pause')}>{paused?'재개':'일시정지'}</button>
 <button disabled={!busy||s.mode!=='train'} onClick={()=>send('save')}>{s.saving?'저장 대기':'저장'}</button>
 <button disabled={!busy} onClick={()=>send('stop')}>종료</button>
 <button disabled={busy} onClick={()=>send('evaluate')}>모델 평가</button>
 <button disabled={busy} onClick={()=>send('amnesia')}>기억 초기화 평가</button>
 <button disabled={busy} onClick={()=>send('random')}>무작위</button>
 <label>스텝 한도 <input type="number" min="0" value={limit} disabled={busy} onChange={e=>steps(+e.target.value)}/></label>
 <button className="danger" disabled={!busy} onClick={()=>send('emergency')}>■ 긴급 정지</button>
 </div>
 <section className="grid">
 <article className="visual"><h3>실험 월드 <small>144 × 81 · 틱 {fmt(m.tick,0)}</small></h3>
 <div className="screen">{m.tick!=null?<img src={src+'game'+stamp}/>:<div>실험 월드에서 학습 또는 평가를 시작하세요</div>}</div>
 <div className="actions">{m.use_items&&m.operation!=='일반 조작'?<span>{m.operation}</span>:m.action?.map((v,i)=><span key={i}>{s.labels[i][v]}</span>)}</div></article>
 <article><h3>에이전트 상태 <small>{s.training.device.toUpperCase()} · {s.training.memory?'CNN + LSTM':'CNN'}</small></h3>
 <div className="stats">{[
 ['누적 스텝',fmt(m.steps,0)],['실행 시간',clock(m.seconds)],['사망',fmt(m.deaths,0)],['현재 생존',clock(m.life)],
 ['평균 생존',m.deaths?clock(m.average):'—'],['최장 생존',m.deaths?clock(m.best):'—'],['이동 거리',fmt(m.distance)+' m'],['방문 면적',fmt(m.area,0)+' m²'],
 ['반복 비율',fmt(100*m.repeat)+'%'],['정지 시간',fmt(m.idle)+' s'],['초당 스텝',fmt(m.fps)],['학습 갱신',fmt(m.updates,0)]
 ].map(([label,value])=><Metric key={label} {...{label,value}}/>)}</div>
 <div className="inputs">{m.tick!=null&&<img src={src+'input'+stamp}/>}<div>{m.baseline?'C 평가':m.advanced?'G 방식':m.guide?.goal?'F 방식':m.use_items?'E 방식':'D 방식'} · RGB 96 × 96<br/><small>화면 · 이전 행동 · 신체 감각 6개</small></div></div>
 </article>
 </section>
 {m.guide?.goal&&<article id="guide"><h3>단기 목표　{m.guide.goal}<small>{m.guide.age}스텝 유지 · 경로 재설정 {m.guide.resets}회</small></h3>
 <p>추천 행동　{m.guide.hint}　·　진전 대기 {m.guide.stale}스텝</p>
 <div className="actions"><span>{m.guide.night?'밤':'낮'} · 밝기 {m.guide.light}</span>
 <span>조준　{itemName(m.guide.block)||'없음'}</span>
 <span>전방　{itemName(m.guide.ahead)} {m.guide.danger?'위험':m.guide.wall?'장애물':''}</span>
 {m.guide.water&&<span>물속</span>}{m.guide.mobs.map((v,i)=><span key={i}>{v.replace('hostile/','적대적 · ').replace('animal/','동물 · ')}</span>)}</div></article>}
 <Journey m={m}/>
 <Book m={m}/>
 <article><h3>{m.baseline?'C 방식 기준선':m.level!=null?'Lv.'+m.level+' · '+m.level_name:'G 방식 · 단계별 학습'}<small>{!m.baseline&&m.promotion} · 단계 내 {fmt(m.level_steps,0)}스텝</small></h3>
 <div className="stats">
 <Metric label="성장 보상" value={fmt(m.growth,3)}/><Metric label="반복 비용" value={fmt(m.penalty,3)}/>
 <Metric label="발견한 지역" value={fmt(m.regions,0)}/>
 <Metric label="슬롯 선택 비율" value={fmt(100*m.slot_rate)+'%'}/><Metric label="가방 열기 비율" value={fmt(100*m.bag_rate)+'%'}/>
 <Metric label="명령 반복 비율" value={fmt(100*m.command_repeat)+'%'}/>
 </div><div className="actions">{m.recent?.length?m.recent.map((v,i)=><span key={i}>{v}</span>):<small>성장 기록 대기 중</small>}</div></article>
 <article><h3>신체 감각 <small>{m.practicing?'기초 조작 연습':s.mode==='train'?'생존 · 호기심 · 성장 학습':'신체 정보'}</small></h3>
 <div className="stats">{['체력','허기 충족도','산소','최근 피해','지면 접촉','속도'].map((label,i)=>{
 const v=m.body?.[i]
 const value=v==null?'—':i<3?fmt(v*100,1)+'%':i===5?fmt(v*4,3)+' 블록/틱':v?'예':'아니요'
 return <Metric key={label} {...{label,value}}/>
 })}</div></article>
 <section className="charts">{[['total','전체 보상','#87efba'],['survival','생존 보상','#87c8ff'],['curiosity','호기심 보상','#ffbd76']].map(([field,title,color])=><Graph key={field} data={s.history} {...{field,title,color}}/>)}</section>
<section className="charts">{[['life','생존 시간 · 초','#87efba'],['area','방문 면적 · m²','#87c8ff'],['distance','이동 거리 · m','#ffbd76']].map(([field,title,color])=><Graph key={field} data={s.history} {...{field,title,color}}/>)}</section>
<article><h3>반복 행동 분석 <small>현재 실행 구간</small></h3><div className="stats">
{[['jump_rate','점프'],['turn_rate','이동 없는 회전'],['noop_rate','무입력'],['click_rate','클릭']].map(([key,label])=><Metric key={key} label={label} value={fmt(100*m[key])+'%'}/>)}
<Metric label="최장 정지" value={fmt(m.longest_idle)+' s'}/><Metric label="스텝당 방문 면적" value={fmt(m.exploration_rate,3)+' m²'}/></div></article>
 <section className="grid">
 <article><h3>행동 선택 확률 <small>슬롯 1~9 합계 {m.probs?fmt(m.probs[7].slice(3).reduce((x,y)=>x+y,0)*100,2)+'%':'—'}</small></h3>
 {s.labels.map((group,i)=><div className="group" key={i}>{group.map((name,j)=>{
 const p=m.probs?.[i][j]*100
 return <div key={j} className={m.action?.[i]===j?'picked':''}>{name} <b>{fmt(p,0)}%</b>
 <div className="track"><div style={{width:(p||0)+'%'}}/></div></div>})}</div>)}</article>
 <article><h3>최적화 및 시스템</h3><div className="stats">
 {Object.entries({policy:'정책 손실',value:'가치 손실',entropy:'엔트로피',rnd:'RND 손실',forward:'결과 예측 손실',inverse:'행동 추정 손실',rules:'게임 규칙 예측 손실'}).map(([k,v])=><Metric key={k} label={v} value={fmt(m[k],5)}/>)}
 <Metric label="GPU" value={fmt(h.gpu)+'%'}/><Metric label="온도" value={fmt(h.temp)+' °C'}/>
 <Metric label="CPU" value={fmt(h.cpu)+'%'}/><Metric label="RAM" value={fmt(h.ram)+'%'}/>
 </div><p>VRAM <b>{fmt(h.vram,0)} / {fmt(h.capacity,0)} MiB</b></p>
 <small>모델 평가와 무작위 실행은 학습 기록을 변경하지 않습니다. 스텝 한도 0은 수동 종료입니다. 일시정지 중에도 월드 시간은 흐릅니다.</small></article>
 </section>
 <article><h3>체크포인트 <small>{s.selected||'무작위 초기화'}</small></h3>
 <div className="bar"><select disabled={busy} value={file} onChange={e=>choose(e.target.value)}>
 <option value="">최신 체크포인트</option>{s.files.map(f=><option key={f}>{f}</option>)}</select>
 <button disabled={busy||!s.files.length} onClick={()=>send('load',{name:file||'latest'})}>불러오기</button></div>
 <details><summary>학습 설정</summary><form key={JSON.stringify(s.training)} onSubmit={e=>{
 e.preventDefault();send('settings',{settings:Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,+v]))})
 }}>{Object.entries(params).map(([k,v])=><label key={k}>{v}<input required disabled={busy} name={k} type="number" step="any" defaultValue={s.training[k]}/></label>)}
 <button disabled={busy}>설정 적용</button></form></details></article>
 <article><h3>평가 기록 <small>최근 20회</small></h3>
 <div className="table"><table><thead><tr>{['모델','스텝','사망','평균 생존','탐험 면적','거리','반복률'].map(t=><th key={t}>{t}</th>)}</tr></thead>
 <tbody>{reports.map(({mode,source,metrics:r},i)=><tr key={i}><td>{names[mode]} {source}</td><td>{r.steps}</td><td>{r.deaths}</td><td>{r.deaths?clock(r.average):'—'}</td><td>{r.area} m²</td><td>{fmt(r.distance)} m</td><td>{fmt(100*r.repeat)}%</td></tr>)}</tbody></table></div></article>
 </main>
}
createRoot(document.getElementById('root')).render(<App/>)
