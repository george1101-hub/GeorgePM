#!/usr/bin/env node
/* Read-only, project-mapped browser oracle. Expected values come from the rule mapping, never current CSS. */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {pathToFileURL} from 'node:url';

const argv=process.argv.slice(2),arg=k=>argv.includes(k)?argv[argv.indexOf(k)+1]:undefined;
if(argv.includes('--help')){console.log('audit-stage2-workbench.mjs --html FILE --mapping JSON --output JSON [--playwright MODULE] [--rules JSON]');process.exit(0);}
const requiredArgs=['--html','--mapping','--output'];
function usageError(message){console.error(message);process.exit(2);}
for(const key of requiredArgs)if(!arg(key))usageError('Missing '+key);
for(let i=0;i<argv.length;i+=2){
 const key=argv[i];
 if(![...requiredArgs,'--playwright','--rules'].includes(key))usageError('Unknown argument '+key);
 if(argv.indexOf(key)!==i)usageError('Duplicate argument '+key);
 if(!argv[i+1]||argv[i+1].startsWith('--'))usageError('Missing value for '+key);
}
const html=path.resolve(arg('--html')),mappingFile=path.resolve(arg('--mapping')),output=path.resolve(arg('--output'));
const moduleFile=arg('--playwright')||process.env.STAGE2_PLAYWRIGHT_MODULE;
const inputs=[html,mappingFile,arg('--rules'),moduleFile,process.argv[1]].filter(Boolean);
const outStat=fs.statSync(output,{throwIfNoEntry:false});
for(const input of inputs){
 const stat=fs.statSync(input,{throwIfNoEntry:false});
 if(path.resolve(input)===output||(outStat&&stat&&stat.dev===outStat.dev&&stat.ino===outStat.ino))
  usageError('--output must differ from input '+input);
}
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const required={styles:['selector'],flow:['paragraph','text','toggle'],transition:['trigger','selector'],locatability:['cards','getState'],routes:['routes','readers'],documentation:['pages','navigateCall','tabs','cards','main','evidence'],'viewport-fit':['frame','port']};
const allowedExpected={styles:['css','box','children'],flow:['lineHeight','visualMaxHeight','hit','marginLeft','lineCenterTolerance','naturalWidth','clickEdges'],transition:['duration','from','to','stableNode','intermediate'],locatability:['numberRequired','keyboardRequired','requireTargets','requiredTargetIds','allowedMissingTargets'],routes:['history'],documentation:['duplicateMinChars','maxMainLength'],'viewport-fit':['fitInside','hostNoOverflow','localOverflow','chrome']};
const object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const entries=v=>object(v)&&Object.keys(v).length>0;
const text=v=>typeof v==='string'&&v.trim().length>0;
const list=v=>Array.isArray(v)&&v.length>0;
const positiveInt=v=>Number.isInteger(v)&&v>0;
const size=v=>positiveInt(v?.width)&&positiveInt(v?.height);
const finite=Number.isFinite;
function ensure(ok,at,message){if(!ok)throw new Error(at+': '+message);}
function knownKeys(value,keys,at){
 ensure(object(value),at,'expected an object');
 for(const key of Object.keys(value))ensure(keys.includes(key),at,'unsupported key '+key);
}
function resolve(value,rules,at){
 if(Array.isArray(value))return value.map((v,i)=>resolve(v,rules,at+'['+i+']'));
 if(!object(value))return value;
 if(Object.hasOwn(value,'$rule')){
  ensure(Object.keys(value).length===1&&text(value.$rule),at,'expected a single $rule path');
  ensure(rules!==undefined,at,'$rule requires --rules');
  let result=rules;
  for(const key of value.$rule.split('.')){
   ensure(result!=null&&Object.hasOwn(result,key),at,'unknown rule '+value.$rule);
   result=result[key];
  }
  return result;
 }
 return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,resolve(v,rules,at+'.'+k)]));
}
function validateMatch(value,at){
 if(finite(value)||text(value))return;
 if(list(value))return value.forEach((v,i)=>validateMatch(v,at+'['+i+']'));
 ensure(entries(value),at,'expected a value, nonempty alternatives or comparison');
 knownKeys(value,['equals','min','max','contains','notContains'],at);
 if('equals' in value)validateMatch(value.equals,at+'.equals');
 for(const key of ['min','max'])if(key in value)ensure(finite(value[key]),at+'.'+key,'expected a finite number');
 if('min' in value&&'max' in value)ensure(value.min<=value.max,at,'min exceeds max');
 for(const key of ['contains','notContains'])if(key in value)ensure(text(value[key]),at+'.'+key,'expected nonempty text');
 if('notContains' in value)try{new RegExp(value.notContains,'i');}catch(e){throw new Error(at+'.notContains: '+e.message);}
}
function validateStyles(ex,at){
 ensure(entries(ex),at,'styles has no assertions');
 for(const key of Object.keys(ex))ensure(entries(ex[key]),at+'.'+key,'expected a nonempty assertion object');
 for(const [key,value] of Object.entries(ex.css||{})){
  ensure(text(key),at+'.css','expected CSS property name');
  validateMatch(value,at+'.css.'+key);
 }
 for(const [key,value] of Object.entries(ex.box||{})){
  ensure(/^(width|height|x|y|top|right|bottom|left|(min|max)(Width|Height|X|Y|Top|Right|Bottom|Left))$/.test(key),at+'.box','unsupported key '+key);
  ensure(finite(value),at+'.box.'+key,'expected a finite number');
 }
 const children=ex.children;
 if(!children)return;
 knownKeys(children,['count','equalWidths','sameRow','rowCenterTolerance'],at+'.children');
 if('count' in children)ensure(Number.isInteger(children.count)&&children.count>=0,at+'.children.count','expected a nonnegative integer');
 for(const key of ['equalWidths','sameRow'])if(key in children)ensure(typeof children[key]==='boolean',at+'.children.'+key,'expected a boolean');
 if('rowCenterTolerance' in children)ensure(finite(children.rowCenterTolerance)&&children.rowCenterTolerance>=0,at+'.children.rowCenterTolerance','expected a nonnegative number');
 ensure('count' in children||children.equalWidths||children.sameRow,at+'.children','no active child assertions');
}
function validateActions(actions,at){
 if(actions===undefined)return;
 ensure(Array.isArray(actions),at,'expected an action array');
 for(const [i,a] of actions.entries()){
  const path=at+'['+i+']',ops=['call','click','hover','key','resize','waitMs'];
  knownKeys(a,[...ops,'args'],path);
  const selected=ops.filter(k=>k in a),op=selected[0];
  ensure(selected.length===1,path,'expected exactly one operation');
  ensure(!('args' in a)||op==='call'&&Array.isArray(a.args),path,'args requires call and an array');
  if(op==='resize')ensure(a.resize==='initial'||size(a.resize),path,'resize requires width and height or "initial"');
  else if(op==='waitMs')ensure(finite(a.waitMs)&&a.waitMs>=0&&a.waitMs<=1000,path,'waitMs must be 0..1000');
  else ensure(text(a[op]),path,'expected nonempty '+op);
 }
}
function validateMapping(mapping,rules){
 ensure(object(mapping)&&list(mapping.cases),'cases','expected a nonempty array');
 if('viewports' in mapping)ensure(list(mapping.viewports),'viewports','expected a nonempty array');
 for(const [i,v] of (mapping.viewports||[]).entries()){
  ensure(size(v),'viewports['+i+']','width and height must be positive integers');
  validateActions(v.actions,'viewports['+i+'].actions');
 }
 validateActions(mapping.setup,'setup');
 if('timeoutMs' in mapping)ensure(positiveInt(mapping.timeoutMs),'timeoutMs','expected a positive integer');
 if('readyGlobals' in mapping)ensure(Array.isArray(mapping.readyGlobals)&&mapping.readyGlobals.every(text),'readyGlobals','expected global names');
 const ids=new Set();
 for(const [i,c] of mapping.cases.entries()){
  ensure(text(c?.id)&&text(c.clause)&&text(c.kind)&&Object.hasOwn(required,c.kind),'cases['+i+']','expected id, clause and supported kind');
  ensure(!ids.has(c.id),c.id,'duplicate case id');
  ids.add(c.id);
  for(const k of required[c.kind]){
   const valid=k==='readers'?entries(c[k]):['routes','pages','tabs'].includes(k)?list(c[k]):text(c[k]);
   ensure(valid,c.id,'missing or invalid '+k);
  }
  for(const key of ['tolerance','cssTolerance','minWidth','maxWidth'])if(key in c)ensure(finite(c[key])&&c[key]>=0,c.id+'.'+key,'expected a nonnegative number');
  ensure(!(c.minWidth>c.maxWidth),c.id,'minWidth exceeds maxWidth');
  validateActions(c.actions,c.id+'.actions');
  const at=c.id+'.expected';
  const ex=c.expected=resolve('expected' in c?c.expected:{},rules,at);
  knownKeys(ex,allowedExpected[c.kind],at);
  for(const k of ['naturalWidth','clickEdges','stableNode','intermediate','numberRequired','keyboardRequired','requireTargets','history','fitInside','hostNoOverflow','localOverflow'])
   if(k in ex)ensure(typeof ex[k]==='boolean',at+'.'+k,'expected a boolean');
  for(const k of ['lineHeight','visualMaxHeight','marginLeft','lineCenterTolerance','duration','from','to'])
   if(k in ex)ensure(finite(ex[k]),at+'.'+k,'expected a finite number');
  if(c.kind==='styles')validateStyles(ex,at);
  if('includeHidden' in c)ensure(typeof c.includeHidden==='boolean',c.id+'.includeHidden','expected a boolean');
  if('stateTimeoutMs' in c)ensure(finite(c.stateTimeoutMs)&&c.stateTimeoutMs>=1,c.id+'.stateTimeoutMs','expected a positive timeout in ms');
  if('fixtureRemainingWidth' in c)ensure(finite(c.fixtureRemainingWidth)&&c.fixtureRemainingWidth>0,c.id+'.fixtureRemainingWidth','expected a positive number');
  if('hit' in ex)ensure(Array.isArray(ex.hit)&&ex.hit.length===2&&ex.hit.every(v=>finite(v)&&v>0),at+'.hit','expected [width, height]');
  if('requiredTargetIds' in ex)ensure(Array.isArray(ex.requiredTargetIds)&&ex.requiredTargetIds.every(text),at+'.requiredTargetIds','expected explicit IDs');
  if('allowedMissingTargets' in ex)ensure(Array.isArray(ex.allowedMissingTargets)&&ex.allowedMissingTargets.every(v=>text(v?.id)&&text(v.reason)),at+'.allowedMissingTargets','expected ID and reason');
  if(c.kind==='viewport-fit'){
   if('chrome' in c)ensure(Array.isArray(c.chrome)&&c.chrome.every(text),c.id+'.chrome','expected selectors');
   if('chrome' in ex)ensure(entries(ex.chrome),at+'.chrome','expected selector assertions');
   for(const [selector,value] of Object.entries(ex.chrome||{})){
    ensure(text(selector)&&entries(value),at+'.chrome','expected selector with assertions');
    knownKeys(value,['fontSize'],at+'.chrome.'+selector);
    validateMatch(value.fontSize,at+'.chrome.'+selector+'.fontSize');
   }
   c.chrome=[...new Set([...(c.chrome||[]),...Object.keys(ex.chrome||{})])];
  }
  if(c.kind==='routes'){
   for(const [key,reader] of Object.entries(c.readers))ensure(text(key)&&text(reader?.global),c.id+'.readers','expected a global for '+key);
   const hasReader=k=>text(k)&&Object.hasOwn(c.readers,k);
   if('historyKeys' in c)ensure(list(c.historyKeys)&&c.historyKeys.every(hasReader),c.id+'.historyKeys','expected nonempty reader keys');
   for(const route of c.routes){
    ensure(text(route?.id)&&text(route.selector)&&entries(route.expected),c.id+'.routes','expected id, selector and nonempty expected state');
    for(const k of ['expected','beforeExpected'])if(k in route)ensure(entries(route[k])&&Object.keys(route[k]).every(hasReader),c.id+'.'+route.id+'.'+k,'expected nonempty state with matching readers');
    validateActions(route.actions,c.id+'.'+route.id+'.actions');
   }
  }
  if(c.kind==='documentation'){
   ensure(c.tabs.every(t=>text(t?.id)&&text(t.selector)),c.id+'.tabs','expected tab id and selector');
   for(const k of ['duplicateMinChars','maxMainLength'])if(k in ex)ensure(positiveInt(ex[k]),at+'.'+k,'expected a positive integer');
  }
 }
}

const report={revision:'VISUAL-CONSUMER-20261109',status:'RUNNING',scope:'Mapped browser invariants only; semantic review and full rule coverage remain explicit obligations.',html,rules_sha256:null,rows:[],pageErrors:[]};
function writeReport(){
 fs.mkdirSync(path.dirname(output),{recursive:true});
 fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify({status:report.status,html_sha256:report.html_sha256,rows:report.rows.length,
  failures:report.rows.filter(r=>r.status==='FAIL').map(r=>r.id),uncoveredCases:report.uncoveredCases,error:report.error,output}));
}
function readJSON(file,field){
 const raw=fs.readFileSync(file);
 report[field]=sha(raw);
 try{return JSON.parse(raw.toString('utf8'));}catch(e){throw new Error(file+': '+e.message);}
}
let mapping,browser;
try{
 report.html_sha256=sha(fs.readFileSync(html));
 mapping=readJSON(mappingFile,'mapping_sha256');
 const rules=arg('--rules')?readJSON(arg('--rules'),'rules_sha256'):undefined;
 validateMapping(mapping,rules);
 report.userOverrides=mapping.userOverrides||[];
 report.declaredNotApplicable=mapping.notApplicable||[];
 let playwright;
 if(moduleFile){
  if(!fs.existsSync(moduleFile))throw new Error('Playwright module path does not exist: '+moduleFile);
  playwright=await import(pathToFileURL(path.resolve(moduleFile)).href);
 }else{
  try{playwright=await import('playwright');}
  catch(error){throw new Error('Playwright unavailable; pass --playwright MODULE, set STAGE2_PLAYWRIGHT_MODULE, or make an existing playwright package resolvable. This script installs no dependencies.',{cause:error});}
 }
 if(!playwright.chromium)throw new Error('Selected Playwright module does not export chromium');
 browser=await playwright.chromium.launch({headless:true});
}catch(error){
 report.status='ERROR';
 report.error=error.message;
 writeReport();
 console.error(error.message);
 process.exit(2);
}
const number=(actual,expected,tolerance=1)=>Number.isFinite(actual)&&Math.abs(actual-expected)<=tolerance;
function rgba(value){const s=String(value).trim().toLowerCase();if(s==='transparent')return [0,0,0,0];if(/^#[0-9a-f]{3,8}$/.test(s)){let h=s.slice(1);if(h.length===3||h.length===4)h=[...h].map(c=>c+c).join('');if(h.length===6)h+='ff';if(h.length!==8)return null;return [parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16),parseInt(h.slice(6,8),16)/255];}const m=s.match(/^rgba?\(([^)]+)\)$/);if(m){const n=m[1].split(/[,\s/]+/).filter(Boolean).map(Number);if(n.length===3)n.push(1);if(n.length===4&&n.every(Number.isFinite))return n;}return null;}
function match(actual,expected,tolerance=1){
 if(typeof expected==='number')return number(parseFloat(actual),expected,tolerance);
 if(Array.isArray(expected))return expected.some(x=>match(actual,x,tolerance));
 if(expected&&typeof expected==='object')return (expected.equals===undefined||match(actual,expected.equals,tolerance))&&(expected.min===undefined||parseFloat(actual)>=expected.min-tolerance)&&(expected.max===undefined||parseFloat(actual)<=expected.max+tolerance)&&(expected.contains===undefined||String(actual).includes(expected.contains))&&(expected.notContains===undefined||!new RegExp(expected.notContains,'i').test(String(actual)));
 const a=rgba(actual),b=rgba(expected);if(a&&b)return a.every((v,i)=>Math.abs(v-b[i])<=(i===3?0.01:0.5));
 return String(actual).trim()===String(expected).trim();
}
async function ready(page){
 await page.waitForFunction(names=>names.every(n=>n.split('.').reduce((v,k)=>v?.[k],globalThis)!=null),mapping.readyGlobals||[],{timeout:mapping.timeoutMs||5000});
}
async function actions(page,list=[],initialViewport=null){for(const a of list){if(['call','click','hover','key','resize','waitMs'].filter(k=>a[k]!==undefined).length!==1)throw new Error('An action must have exactly one operation');
 if(a.call)await page.evaluate(({name,args})=>{const parts=name.split('.'),method=parts.pop(),owner=parts.reduce((v,k)=>v?.[k],globalThis);if(typeof owner?.[method]!=='function')throw new Error('Missing callable '+name);return owner[method](...(args||[]));},{name:a.call,args:a.args});
 else if(a.click)await page.locator(a.click).click();
 else if(a.hover)await page.locator(a.hover).hover();
 else if(a.key)await page.keyboard.press(a.key);
 else if(a.resize){const size=a.resize==='initial'?initialViewport:a.resize;if(!size||!Number.isFinite(size.width)||!Number.isFinite(size.height))throw new Error('resize needs dimensions or initial viewport');await page.setViewportSize({width:size.width,height:size.height});}
 else if(a.waitMs!==undefined){if(a.waitMs<0||a.waitMs>1000)throw new Error('waitMs must be0..1000');await page.waitForTimeout(a.waitMs);}
 else throw new Error('Unsupported action');
 }await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));}
async function state(page,readers){return page.evaluate(spec=>{const result={};for(const [name,r] of Object.entries(spec||{})){const keys=r.global.split('.'),last=keys.pop(),owner=keys.reduce((v,k)=>v?.[k],globalThis);let value=r.invoke?owner?.[last]?.():owner?.[last];for(const key of (r.path||'').split('.').filter(Boolean))value=value?.[key];result[name]=value;}return result;},readers);}
async function expectedState(page,readers,expected,timeout=3000){
 const started=Date.now();let actual;do{actual=await state(page,readers);if(Object.entries(expected).every(([k,v])=>JSON.stringify(actual[k])===JSON.stringify(v)))return actual;await page.waitForTimeout(20);}while(Date.now()-started<timeout);return actual;
}
function add(viewport,c,actual,failures){report.rows.push({id:c.id,clause:c.clause,kind:c.kind,viewport,expected:c.expected||null,actual,status:failures.length?'FAIL':'PASS',failures});}
async function check(page,c,viewport){
 const failures=[];let actual;
 if(c.kind==='styles'){
  actual=await page.locator(c.selector).evaluateAll((es,o)=>es.filter(e=>{
   if(o.includeHidden)return true;
   const box=e.getBoundingClientRect(),style=getComputedStyle(e);
   if(!e.isConnected||!e.getClientRects().length||box.width<=0||box.height<=0||style.visibility==='hidden'||style.visibility==='collapse')return false;
   // Visibility may be overridden by a descendant; ancestor opacity/display cannot.
   for(let node=e;node;node=node.parentElement){const parentStyle=getComputedStyle(node);if(parentStyle.display==='none'||Number(parentStyle.opacity)===0)return false;}
   return true;
  }).map(e=>{const s=getComputedStyle(e,o.pseudo||null),b=e.getBoundingClientRect();return {id:e.id||e.getAttribute('data-node-id')||e.parentElement?.getAttribute('data-node-id')||e.getAttribute('data-requirement-id')||e.className,css:Object.fromEntries(Object.keys(o.expected.css||{}).map(k=>[k,s.getPropertyValue(k)])),box:{width:b.width,height:b.height,x:b.x,y:b.y,top:b.top,right:b.right,bottom:b.bottom,left:b.left},children:[...e.children].map(child=>{const r=child.getBoundingClientRect();return {width:r.width,height:r.height,cy:r.y+r.height/2,top:r.top,bottom:r.bottom};}).filter(r=>r.width>0&&r.height>0)};}),c);
  if(!actual.length)failures.push('NO_MATCHING_TARGET');for(const item of actual){const ex=c.expected.children;if(!ex)continue;if((ex.sameRow||ex.equalWidths)&&!item.children.length)failures.push(item.id+':NO_VISIBLE_CHILDREN');if(ex.count!==undefined&&item.children.length!==ex.count)failures.push(item.id+':CHILD_COUNT');if(ex.equalWidths&&item.children.some(r=>Math.abs(r.width-item.children[0].width)>(c.tolerance??1)))failures.push(item.id+':UNEQUAL_CHILD_WIDTHS');if(ex.sameRow&&item.children.some(r=>Math.abs(r.cy-item.children[0].cy)>(ex.rowCenterTolerance??3)))failures.push(item.id+':CHILDREN_NOT_SAME_ROW');}
  for(const item of actual){for(const [k,v] of Object.entries(c.expected.css||{}))if(item.css[k]==='')failures.push(item.id+':MISSING_CSS_PROPERTY '+k);else if(!match(item.css[k],v,c.cssTolerance??0.05))failures.push(item.id+':css '+k+' expected '+JSON.stringify(v)+' actual '+item.css[k]);for(const [k,v] of Object.entries(c.expected.box||{})){const min=k.startsWith('min'),max=k.startsWith('max'),name=min||max?k.slice(3,4).toLowerCase()+k.slice(4):k;if(!(min?item.box[name]>=v-(c.tolerance??1):max?item.box[name]<=v+(c.tolerance??1):number(item.box[name],v,c.tolerance??1)))failures.push(item.id+':box '+k+' expected '+v+' actual '+item.box[name]);}}
 }else if(c.kind==='flow'){
  let fixture=null,paragraphSelector=c.paragraph;
  if(c.fixtureRemainingWidth!==undefined){
   fixture='stage2-audit-fixture-'+Date.now();
   await page.locator(c.paragraph).first().evaluate((original,o)=>{const p=original.cloneNode(true);p.id=o.id;p.setAttribute('data-stage2-audit-fixture','true');p.style.width='1000px';p.style.maxWidth='none';const text=p.querySelector(o.text);text.textContent=o.fixtureText||'版式验证';original.parentElement.append(p);const r=document.createRange();r.selectNodeContents(text);p.style.width=(r.getBoundingClientRect().width+o.remaining)+'px';},{...c,id:fixture,remaining:c.fixtureRemainingWidth});
   paragraphSelector='#'+fixture;
  }
  actual=[];const paragraphs=page.locator(paragraphSelector);
  try{for(let i=0;i<await paragraphs.count();i++){
   const p=paragraphs.nth(i);await p.scrollIntoViewIfNeeded();await p.locator(c.toggle).evaluate(button=>{const b=button.getBoundingClientRect();for(let e=button.parentElement;e;e=e.parentElement){const style=getComputedStyle(e);if(/auto|scroll/.test(style.overflowY)&&e.scrollHeight>e.clientHeight){const r=e.getBoundingClientRect();e.scrollTop+=b.y+b.height/2-(r.top+e.clientTop+e.clientHeight/2);break;}}});
   const item=await p.evaluate((p,o)=>{
    const text=p.querySelector(o.text),toggle=p.querySelector(o.toggle);if(!text||!toggle)return {missing:true};
    const range=document.createRange();range.selectNodeContents(text);const rects=[...range.getClientRects()].filter(r=>r.width>0&&r.height>0),last=rects.at(-1),b=toggle.getBoundingClientRect(),pr=p.getBoundingClientRect(),s=getComputedStyle(toggle),pseudo=getComputedStyle(toggle,'::before'),after=getComputedStyle(toggle,'::after');
    const tr=document.createRange();tr.selectNodeContents(toggle);const raw=after.content,arrow=raw==='none'||raw==='normal'?'':raw.slice(1,-1),ctx=document.createElement('canvas').getContext('2d');ctx.font=after.fontStyle+' '+after.fontWeight+' '+after.fontSize+' '+after.fontFamily;
    const naturalWidth=tr.getBoundingClientRect().width+(arrow?ctx.measureText(arrow).width:0)+(parseFloat(after.marginLeft)||0)+(parseFloat(after.marginRight)||0)+(parseFloat(s.paddingLeft)||0)+(parseFloat(s.paddingRight)||0)+(parseFloat(s.borderLeftWidth)||0)+(parseFloat(s.borderRightWidth)||0);
    return {fixtureRemainingWidth:o.fixtureRemainingWidth,paragraphHeight:pr.height,paragraphRight:pr.right,lineHeight:parseFloat(getComputedStyle(p).lineHeight),textLines:rects.length,last:last&&{right:last.right,cy:last.y+last.height/2},toggle:{width:b.width,height:b.height,naturalWidth,left:b.left,cy:b.y+b.height/2,marginLeft:parseFloat(s.marginLeft)},hit:{width:parseFloat(pseudo.width),height:parseFloat(pseudo.height),content:pseudo.content,pointerEvents:pseudo.pointerEvents}};
   },c);actual.push(item);
   if(item.missing){failures.push('MISSING_TEXT_OR_TOGGLE');continue;}
   const ex=c.expected||{},tol=c.tolerance??1;
   if(!number(item.lineHeight,ex.lineHeight??16,tol))failures.push('BODY_LINE_HEIGHT');
   if(item.toggle.height>(ex.visualMaxHeight??16)+tol)failures.push('VISUAL_BOX_USES_HIT_HEIGHT');
   if(ex.naturalWidth!==false&&item.toggle.width>item.toggle.naturalWidth+tol)failures.push('VISUAL_WIDTH_NOT_INTRINSIC_CONTENT');
   if(item.hit.content==='none'||!number(item.hit.width,ex.hit?.[0]??44,tol)||!number(item.hit.height,ex.hit?.[1]??44,tol))failures.push('TRANSPARENT_HIT_GEOMETRY');
   if(ex.marginLeft!==undefined&&!number(item.toggle.marginLeft,ex.marginLeft,tol))failures.push('TAIL_MARGIN');
   const needed=(ex.naturalWidth===false?item.toggle.width:item.toggle.naturalWidth)+item.toggle.marginLeft,room=item.last&&item.last.right+needed<=item.paragraphRight+tol;
   if(room&&Math.abs(item.toggle.cy-item.last.cy)>(ex.lineCenterTolerance??4))failures.push('UNNECESSARY_TOGGLE_LINE');
   const lines=item.textLines+(room?0:1);if(item.paragraphHeight>lines*(ex.lineHeight??16)+tol*2)failures.push('LINEBOX_INFLATED_BY_CONTROL');
   item.edgeHits=[];const size=ex.hit||[44,44];
   for(const [dx,dy] of [[0,0],[-size[0]/2+1,0],[size[0]/2-1,0],[0,-size[1]/2+1],[0,size[1]/2-1]]){
    const button=p.locator(c.toggle),point=await button.evaluate((button,d)=>{const b=button.getBoundingClientRect(),x=b.x+b.width/2+d[0],y=b.y+b.height/2+d[1],target=document.elementFromPoint(x,y);return {x,y,hit:target===button||button.contains(target)};},[dx,dy]);
    if(!point.hit)failures.push('HIT_EDGE_NOT_REACHABLE');
    if(point.hit&&!fixture&&ex.clickEdges!==false){const before=await button.getAttribute('aria-expanded');await page.mouse.click(point.x,point.y);await page.evaluate(()=>new Promise(r=>requestAnimationFrame(r)));const after=await button.getAttribute('aria-expanded');point.before=before;point.after=after;if(before===after||!['true','false'].includes(after))failures.push('HIT_EDGE_CLICK_DID_NOT_TOGGLE');}
    item.edgeHits.push(point);
   }
  }if(!actual.length)failures.push('NO_MATCHING_PARAGRAPH');}
  finally{if(fixture)await page.locator('#'+fixture).evaluate(e=>e.remove()).catch(()=>{});}
 }else if(c.kind==='transition'){
  actual=await page.evaluate(async o=>{const find=()=>document.querySelector(o.selector),original=find(),trigger=document.querySelector(o.trigger);if(!original||!trigger)return {missing:true};const angle=e=>{const v=getComputedStyle(e,o.pseudo||null).transform;if(v==='none')return 0;const m=new DOMMatrixReadOnly(v);return Math.atan2(m.b,m.a)*180/Math.PI;};const before=angle(original),reduced=matchMedia('(prefers-reduced-motion:reduce)').matches;trigger.click();const style=getComputedStyle(find()||original,o.pseudo||null),properties=style.transitionProperty.split(',').map(v=>v.trim()),durations=style.transitionDuration.split(',').map(v=>v.trim());
   let duration=0;
   // CSS repeats shorter time lists; the last property matching transform wins.
   properties.forEach((property,index)=>{if(property==='transform'||property==='all'){const value=durations[index%durations.length];duration=parseFloat(value)*(value.endsWith('ms')?1:1000);}});
   const t0=performance.now(),samples=[];await new Promise(resolve=>{function frame(t){const e=find();samples.push({ms:t-t0,angle:e?angle(e):null,sameNode:e===original,connected:original.isConnected});if(t-t0<(o.expected.duration??140)+50)requestAnimationFrame(frame);else resolve();}requestAnimationFrame(frame);});return {before,duration,reduced,samples,stableNode:samples.every(s=>s.sameNode&&s.connected)};},c);
  if(actual.missing)failures.push('MISSING_TRANSITION_TARGET');else{const ex=c.expected||{},tol=c.tolerance??1;if(!number(actual.before,ex.from??0,tol))failures.push('INITIAL_ANGLE');if(ex.stableNode!==false&&!actual.stableNode)failures.push('NODE_REPLACED_DURING_TRANSITION');if(!actual.reduced){if(!number(actual.duration,ex.duration??140,2))failures.push('TRANSITION_DURATION');const lo=Math.min(ex.from??0,ex.to??90),hi=Math.max(ex.from??0,ex.to??90);if(ex.intermediate!==false&&!actual.samples.some(s=>s.angle>lo+tol&&s.angle<hi-tol))failures.push('NO_VISIBLE_INTERMEDIATE_FRAME');}const last=actual.samples.at(-1);if(last&&!number(last.angle,ex.to??90,tol))failures.push('FINAL_ANGLE');}
 }else if(c.kind==='locatability'){
  const inspection=await page.evaluate(o=>{
   const model=JSON.parse(document.querySelector(o.model||'#sandbox-model').textContent),getState=o.getState.split('.').reduce((v,k)=>v?.[k],globalThis);
   if(!globalThis.AnnotationAdapters?.sandbox||typeof getState!=='function')throw new Error('Shared sandbox adapter is not ready');
   const host=(o.hostGlobal||'AnnotationPointerHost').split('.').reduce((v,k)=>v?.[k],globalThis);if(!host||typeof host!=='object')throw new Error('Actual shared annotation host configuration is not ready');
   const identityFailures=[];
   function indexById(values,readId,kind){
    const index=new Map();
    for(const value of values){
     const id=readId(value);
     if(typeof id!=='string'||!id.trim()){identityFailures.push('EMPTY_'+kind+'_ID');continue;}
     if(index.has(id)){identityFailures.push(id+':DUPLICATE_'+kind+'_ID');continue;}
     index.set(id,value);
    }
    return index;
   }
   const items=AnnotationAdapters.sandbox({...host,model,getState}).getItems();
   const byId=indexById(items,item=>item?.id,'ADAPTER');
   const byCard=indexById(document.querySelectorAll(o.cards),card=>card.getAttribute(o.idAttribute||'data-requirement-id'),'CARD');
   // Union includes adapter entries missing a card. Required targets cannot disappear together with their card.
   const ids=[...new Set([...byCard.keys(),...byId.keys(),...(o.expected.requiredTargetIds||[])])];
   const rows=ids.map(id=>{const card=byCard.get(id),item=byId.get(id),target=item?.target?.(),b=target?.getBoundingClientRect(),visible=!!target&&target.isConnected&&target.getClientRects().length>0&&b.width>0&&b.height>0&&(()=>{for(let e=target;e;e=e.parentElement){const style=getComputedStyle(e);if(e.hidden||style.display==='none'||style.visibility==='hidden'||style.visibility==='collapse'||Number(style.opacity)===0)return false;}return true;})();
    return {id,adapterItemExists:!!item,cardExists:!!card,sharedDocumentOnly:item?.documentOnly??true,targetExists:!!target,targetTag:target?.tagName||null,targetOdId:target?.getAttribute('data-od-id')||null,targetSize:b?{width:b.width,height:b.height}:null,targetLayoutVisible:visible,expected:!!item&&!item.documentOnly&&visible,locatable:!!card?.classList.contains(o.locatableClass||'is-locatable'),number:!!card?.querySelector(o.number||'.requirement-number'),role:card?.getAttribute('role')??null,tabIndex:card?.tabIndex??-1};});
   return {rows,identityFailures};
  },c);
  actual=inspection.rows;
  failures.push(...inspection.identityFailures);
  if(!actual.some(item=>item.cardExists))failures.push('NO_DOCUMENT_CARDS');const ex=c.expected||{},requiredIds=new Set(ex.requiredTargetIds||[]),exceptions=new Map((ex.allowedMissingTargets||[]).map(v=>[v.id,v.reason]));
  for(const item of actual){
   if(!item.cardExists)failures.push(item.id+':MISSING_DOCUMENT_CARD');
   if(!item.adapterItemExists)failures.push(item.id+':MISSING_ADAPTER_ITEM');
   const independentlyRequired=requiredIds.has(item.id),requiresTarget=independentlyRequired||(ex.requireTargets===true&&item.adapterItemExists&&!item.sharedDocumentOnly);item.targetRequired=requiresTarget;item.targetRequirementSource=independentlyRequired?'explicit expected ID':requiresTarget?'non-documentOnly shared item':null;
   if(requiresTarget&&(!item.adapterItemExists||item.sharedDocumentOnly||!item.targetLayoutVisible)){const reason=exceptions.get(item.id);if(reason)item.missingTargetException=reason;else failures.push(item.id+':REQUIRED_TARGET_MISSING_OR_NOT_POSITIVE_AREA');}
   if(item.locatable!==item.expected)failures.push(item.id+':LOCATABILITY_DISAGREES_WITH_SHARED_ADAPTER');
   if(!item.expected&&(item.number||item.role==='button'||item.tabIndex>=0))failures.push(item.id+':DOCUMENT_ONLY_HAS_LOCATION_CHROME');
   if(item.expected&&ex.numberRequired&&!item.number)failures.push(item.id+':MISSING_NUMBER');
   if(item.expected&&ex.keyboardRequired!==false&&(item.role!=='button'||item.tabIndex<0))failures.push(item.id+':LOCATABLE_NOT_KEYBOARD_REACHABLE');
  }
 }else if(c.kind==='viewport-fit'){
  actual=await page.evaluate(async o=>{
   const frame=document.querySelector(o.frame),port=document.querySelector(o.port);
   if(!frame||!port)return {missing:true};
   const controls=(o.chrome||[]).map(selector=>({selector,node:document.querySelector(selector)}));
   // The browser accounts for clipping and scroll containers along the ancestor chain.
   // A non-zero element rect alone survives even a fully collapsed outer panel.
   const targets=new Set([frame,port,...controls.map(c=>c.node).filter(Boolean)]);
   const intersections=new Map();
   await new Promise((resolve,reject)=>{
    const observer=new IntersectionObserver(entries=>{
     for(const {target,intersectionRect:r} of entries)intersections.set(target,r.width>0&&r.height>0);
     if(intersections.size===targets.size){
      clearTimeout(timeout);
      observer.disconnect();
      resolve();
     }
    });
    const timeout=setTimeout(()=>{
     observer.disconnect();
     reject(new Error('Timed out measuring viewport intersections'));
    },3000);
    for(const node of targets)observer.observe(node);
   });
   function visible(node){
    if(!node?.isConnected||!intersections.get(node))return false;
    const style=getComputedStyle(node);
    if(style.visibility==='hidden'||style.visibility==='collapse')return false;
    for(let current=node;current;current=current.parentElement){
     const s=getComputedStyle(current);
     if(s.display==='none'||Number(s.opacity)===0)return false;
    }
    return true;
   }
   const b=frame.getBoundingClientRect(),r=port.getBoundingClientRect(),s=getComputedStyle(port);
   const l=r.left+port.clientLeft+parseFloat(s.paddingLeft),t=r.top+port.clientTop+parseFloat(s.paddingTop);
   const w=port.clientWidth-parseFloat(s.paddingLeft)-parseFloat(s.paddingRight);
   const h=port.clientHeight-parseFloat(s.paddingTop)-parseFloat(s.paddingBottom);
   return {
    frame:{visible:visible(frame),left:b.left,top:b.top,right:b.right,bottom:b.bottom,width:b.width,height:b.height},
    port:{visible:visible(port),left:l,top:t,right:l+w,bottom:t+h,width:w,height:h,
          scrollWidth:port.scrollWidth,scrollHeight:port.scrollHeight,clientWidth:port.clientWidth,clientHeight:port.clientHeight},
    host:{width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,scrollHeight:document.documentElement.scrollHeight},
    chrome:controls.map(({selector,node})=>{
     const style=node&&getComputedStyle(node);
     return {selector,missing:!node,visible:visible(node),fontSize:style?.fontSize,lineHeight:style?.lineHeight,transform:style?.transform};
    })
   };
  },c);
  if(actual.missing)failures.push('MISSING_FRAME_OR_PORT');else{if(!actual.frame.visible)failures.push('ACTIVE_FRAME_NOT_VISIBLE');if(!actual.port.visible)failures.push('CENTRAL_PORT_NOT_VISIBLE');if(actual.frame.width<=0||actual.frame.height<=0||actual.port.width<=0||actual.port.height<=0)failures.push('ZERO_AREA_ACTIVE_FRAME_OR_PORT');const ex=c.expected||{},tol=c.tolerance??1,b=actual.frame,r=actual.port;if(ex.fitInside!==false&&(b.left<r.left-tol||b.right>r.right+tol||b.top<r.top-tol||b.bottom>r.bottom+tol))failures.push('AUTO_FRAME_OUTSIDE_ACTUAL_CENTRAL_PORT');if(ex.hostNoOverflow!==false&&(actual.host.scrollWidth>actual.host.width+tol||actual.host.scrollHeight>actual.host.height+tol))failures.push('HOST_SCROLL_OR_HORIZONTAL_OVERFLOW');if(ex.localOverflow&&!(r.scrollWidth>r.clientWidth+tol||r.scrollHeight>r.clientHeight+tol))failures.push('MANUAL_OVERFLOW_NOT_OWNED_BY_CENTRAL_PORT');for(const item of actual.chrome){if(item.missing){failures.push(item.selector+':MISSING_CHROME_TARGET');continue;}if(!item.visible)failures.push(item.selector+':CHROME_NOT_VISIBLE');if(item.transform!=='none')failures.push(item.selector+':CHROME_SCALED_WITH_PRODUCT');const expected=ex.chrome?.[item.selector];if(expected?.fontSize!==undefined&&!match(item.fontSize,expected.fontSize,c.cssTolerance??0.05))failures.push(item.selector+':CHROME_FONT_CHANGED');}}
 }else if(c.kind==='routes'){
  actual=[];for(const route of c.routes||[]){
   await page.goto(pathToFileURL(html).href);await ready(page);await actions(page,[...(mapping.setup||[]),...(c.actions||[]),...(route.actions||[])],viewport);
   const link=page.locator(route.selector),href=await link.getAttribute('href'),before=await state(page,c.readers);if(!href){failures.push(route.id+':EMPTY_HREF');continue;}const coldUrl=new URL(href,pathToFileURL(html));if(coldUrl.protocol!=='file:'){failures.push(route.id+':NONLOCAL_ROUTE_HREF');continue;}await link.click();let clicked=await expectedState(page,c.readers,route.expected,c.stateTimeoutMs??1000);const record={id:route.id,href,before,clicked};
   for(const [k,v] of Object.entries(route.expected))if(JSON.stringify(clicked[k])!==JSON.stringify(v))failures.push(route.id+':CLICK_STATE_'+k);
   const cold=await browser.newPage({viewport:{width:viewport.width,height:viewport.height}});cold.on('pageerror',e=>report.pageErrors.push(route.id+': '+String(e)));await cold.goto(coldUrl.href);try{await ready(cold);}catch{record.coldNotReady=true;failures.push(route.id+':COLD_HREF_NOT_READY');}record.cold=await expectedState(cold,c.readers,route.expected,c.stateTimeoutMs??1000);for(const [k,v] of Object.entries(route.expected))if(JSON.stringify(record.cold[k])!==JSON.stringify(v))failures.push(route.id+':COLD_HREF_STATE_'+k);await cold.reload();try{await ready(cold);}catch{record.reloadNotReady=true;failures.push(route.id+':RELOAD_NOT_READY');}record.reloaded=await expectedState(cold,c.readers,route.expected,c.stateTimeoutMs??1000);for(const [k,v] of Object.entries(route.expected))if(JSON.stringify(record.reloaded[k])!==JSON.stringify(v))failures.push(route.id+':RELOAD_STATE_'+k);await cold.close();
   if(c.expected?.history){const beforeExpected=route.beforeExpected||Object.fromEntries((c.historyKeys||Object.keys(before)).map(k=>[k,before[k]]));await page.goBack();try{await ready(page);}catch{record.backNotReady=true;failures.push(route.id+':BACK_NOT_READY');}record.back=await expectedState(page,c.readers,beforeExpected,c.stateTimeoutMs??1000);if(!Object.entries(beforeExpected).every(([k,v])=>JSON.stringify(record.back[k])===JSON.stringify(v)))failures.push(route.id+':BACK_STATE');await page.goForward();try{await ready(page);}catch{record.forwardNotReady=true;failures.push(route.id+':FORWARD_NOT_READY');}record.forward=await expectedState(page,c.readers,route.expected,c.stateTimeoutMs??1000);for(const [k,v] of Object.entries(route.expected))if(JSON.stringify(record.forward[k])!==JSON.stringify(v))failures.push(route.id+':FORWARD_STATE_'+k);}
   actual.push(record);
  }if(!actual.length)failures.push('NO_ROUTE_CASES');await page.goto(pathToFileURL(html).href);await ready(page);await actions(page,mapping.setup||[],viewport);
 }else if(c.kind==='documentation'){
  actual=[];
  for(const target of c.pages){
   await actions(page,[{call:c.navigateCall,args:[target]}]);
   for(const tab of c.tabs){
    await actions(page,[{click:tab.selector}]);
    const values=await page.locator(c.cards).evaluateAll((cards,o)=>{
     function present(node){
      if(!node?.isConnected||!node.getClientRects().length)return false;
      for(let el=node;el;el=el.parentElement){
       const s=getComputedStyle(el);
       if(el.hidden||s.display==='none'||s.visibility==='hidden'||s.visibility==='collapse'||Number(s.opacity)===0)return false;
      }
      const box=node.getBoundingClientRect();
      return box.width>0&&box.height>0;
     }
     return cards.filter(present).map(card=>{
      const main=[...card.querySelectorAll(o.main)].find(present);
      return {page:o.page,tab:o.tab,id:card.getAttribute(o.idAttribute||'data-requirement-id'),
       text:main?.innerText.trim()||'',evidence:card.querySelector(o.evidence)?.textContent.trim()||''};
     });
    },{...c,page:target,tab:tab.id});
    if(!values.length)failures.push(target+'/'+tab.id+':NO_DOCUMENT_CARDS');
    actual.push(...values);
   }
  }
  const patterns=(c.forbiddenMainPatterns||['sourceReqIds','moduleOdId','coverageStatus']).map(s=>new RegExp(s));for(const item of actual){if(!item.id?.trim())failures.push(item.page+'/'+item.tab+':MISSING_DOCUMENT_ID');if(!item.text)failures.push(item.id+':EMPTY_MAIN_TEXT');if(patterns.some(r=>r.test(item.text)))failures.push(item.id+':INTERNAL_FIELDS_IN_MAIN');if(c.expected?.maxMainLength&&item.text.length>c.expected.maxMainLength)failures.push(item.id+':MAIN_TEXT_LIMIT');if(item.evidence.length>=40&&item.text.includes(item.evidence))failures.push(item.id+':FULL_EVIDENCE_COPIED_TO_MAIN');}
  const min=c.expected?.duplicateMinChars??40,chunkCache=new Map();const common=(a,b)=>{if(a===b)return a;let chunks=chunkCache.get(a);if(!chunks){chunks=new Map();for(let i=0;i<=a.length-min;i++)if(!chunks.has(a.slice(i,i+min)))chunks.set(a.slice(i,i+min),i);chunkCache.set(a,chunks);}for(let j=0;j<=b.length-min;j++){const i=chunks.get(b.slice(j,j+min));if(i===undefined)continue;let end=min;while(i+end<a.length&&j+end<b.length&&a[i+end]===b[j+end])end++;return a.slice(i,i+end);}return '';};
  const copies=[];for(let i=0;i<actual.length;i++)for(let j=i+1;j<actual.length;j++){const a=actual[i],b=actual[j];if(a.id===b.id&&a.tab===b.tab||a.id!==b.id&&a.tab!==b.tab||a.text.length<min||b.text.length<min)continue;const shared=a.id!==b.id&&(c.sharedComponents||[]).some(rule=>rule.reason&&new RegExp(rule.pattern).test(a.id)&&new RegExp(rule.pattern).test(b.id));if(shared)continue;const fragment=common(a.text,b.text);if(fragment.length>=min){copies.push({a:a.id,aTab:a.tab,b:b.id,bTab:b.tab,fragment});failures.push(a.id+' / '+b.id+':UNRELATED_OR_CROSS_TAB_COPIED_FRAGMENT');}}if(copies.length)actual.push({copiedFragments:copies});
  if(!actual.length)failures.push('NO_DOCUMENT_TEXT');
 }
 add(viewport,c,actual,[...new Set(failures)]);
}
try{
 for(const viewport of mapping.viewports||[{width:1600,height:900}]){
  const page=await browser.newPage({viewport:{width:viewport.width,height:viewport.height}});page.on('pageerror',e=>report.pageErrors.push(String(e)));await page.goto(pathToFileURL(html).href);await ready(page);await actions(page,[...(mapping.setup||[]),...(viewport.actions||[])],viewport);
  for(const c of mapping.cases){
   const current=page.viewportSize();
   const reason=current.width<c.minWidth?'width '+current.width+' below minWidth '+c.minWidth:
     current.width>c.maxWidth?'width '+current.width+' above maxWidth '+c.maxWidth:null;
   if(reason){
    report.rows.push({id:c.id,clause:c.clause,viewport:current,status:'NOT_APPLICABLE',reason});
    continue;
   }
   try{await actions(page,c.actions||[],viewport);await check(page,c,page.viewportSize());}
   catch(error){add(page.viewportSize(),c,null,['AUDIT_ERROR: '+error.message]);}
  }
  await page.close();
 }
 const covered=new Set(report.rows.filter(r=>r.status!=='NOT_APPLICABLE').map(r=>r.id));
 report.uncoveredCases=mapping.cases.filter(c=>!covered.has(c.id)).map(c=>c.id);
 if(!covered.size)report.error='NO_APPLICABLE_CASES: check viewports and minWidth/maxWidth';
 report.status=!covered.size||report.rows.some(r=>r.status==='FAIL')||report.pageErrors.length?'FAIL':'PASS';
 if(sha(fs.readFileSync(html))!==report.html_sha256){report.status='FAIL';report.integrityError='HTML changed during audit';}
}catch(error){report.status='ERROR';report.error=String(error);}
finally{
 await browser.close();
 writeReport();
 process.exitCode=report.status==='PASS'?0:1;
}
