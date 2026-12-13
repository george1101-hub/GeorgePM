/* AnnotationPointers: shared, framework-independent annotation geometry. */
(function (global) {
  'use strict';
  let nextInstance = 0;
  const SVG = 'http://www.w3.org/2000/svg';
  const resolve = value => typeof value === 'function' ? value() : value;
  const box = r => ({left:r.left, top:r.top, right:r.right, bottom:r.bottom,
    width:r.right-r.left, height:r.bottom-r.top});
  const clamp = (n, low, high) => Math.max(low, Math.min(n, high));
  const intersection = (a, b, x = true, y = true) => box({
    left:x ? Math.max(a.left,b.left) : a.left, right:x ? Math.min(a.right,b.right) : a.right,
    top:y ? Math.max(a.top,b.top) : a.top, bottom:y ? Math.min(a.bottom,b.bottom) : a.bottom
  });
  const clipValue = value => /^(auto|scroll|hidden|clip|overlay)$/.test(value);
  const innerBox = el => {
    const r=el.getBoundingClientRect(), sx=el.offsetWidth ? r.width/el.offsetWidth : 1,
      sy=el.offsetHeight ? r.height/el.offsetHeight : 1;
    return box({left:r.left+el.clientLeft*sx, top:r.top+el.clientTop*sy,
      right:r.left+(el.clientLeft+el.clientWidth)*sx,
      bottom:r.top+(el.clientTop+el.clientHeight)*sy});
  };
  function present(el) {
    if (!el || !el.isConnected || !el.getBoundingClientRect || !el.getClientRects().length) return false;
    for (let p=el; p && p.nodeType===1; p=p.parentElement) {
      const s=getComputedStyle(p);
      if (p.hidden || s.display==='none' || s.visibility==='hidden' || s.visibility==='collapse' || Number(s.opacity)===0) return false;
    }
    const r=el.getBoundingClientRect();
    return r.width>0 && r.height>0;
  }
  function visibleBox(el, viewportBox) {
    if (!present(el)) return null;
    let r=intersection(box(el.getBoundingClientRect()), viewportBox);
    for (let p=el.parentElement; p && p!==document.body; p=p.parentElement) {
      const s=getComputedStyle(p), x=clipValue(s.overflowX), y=clipValue(s.overflowY);
      if (x || y) r=intersection(r, innerBox(p), x, y);
    }
    return r.width>0 && r.height>0 ? r : null;
  }
  function scrollLocal(el) {
    if (!el) return;
    for (let p=el.parentElement; p && p!==document.body && p!==document.documentElement; p=p.parentElement) {
      const s=getComputedStyle(p);
      if (!/auto|scroll|overlay/.test(s.overflowY+' '+s.overflowX)) continue;
      const a=el.getBoundingClientRect(), b=innerBox(p), sx=p.clientWidth ? b.width/p.clientWidth : 1,
        sy=p.clientHeight ? b.height/p.clientHeight : 1;
      if (a.top<b.top || a.bottom>b.bottom) p.scrollTop+=(a.top-b.top-(b.height-a.height)/2)/sy;
      if (a.left<b.left || a.right>b.right) p.scrollLeft+=(a.left-b.left-(b.width-a.width)/2)/sx;
      return;
    }
  }
  // Segment intersection includes collinear overlap, not just crossing diagonals.
  function segmentsOverlap(a,b) {
    const cross=(p,q,r)=>(q.x-p.x)*(r.y-p.y)-(q.y-p.y)*(r.x-p.x);
    const on=(p,q,r)=>Math.abs(cross(p,q,r))<.1 && r.x>=Math.min(p.x,q.x)-.1 && r.x<=Math.max(p.x,q.x)+.1 && r.y>=Math.min(p.y,q.y)-.1 && r.y<=Math.max(p.y,q.y)+.1;
    const p={x:a.x1,y:a.y1},q={x:a.x2,y:a.y2},r={x:b.x1,y:b.y1},s={x:b.x2,y:b.y2};
    return cross(p,q,r)*cross(p,q,s)<0 && cross(r,s,p)*cross(r,s,q)<0 ||
      on(p,q,r)||on(p,q,s)||on(r,s,p)||on(r,s,q);
  }

  function create(options) {
    if (!options || typeof options.getItems!=='function') throw new TypeError('AnnotationPointers requires getItems().');
    const id='annotation-pointer-'+(++nextInstance), root=document.createElement('div');
    root.className='ap-pointer-root'; root.dataset.annotationComponent='pointer-1'; root.dataset.annotationInstance=id;
    root.setAttribute('aria-label','界面注释');
    const color=options.color || '#e8456f', diameter=Math.max(1,Number(options.diameter)||18), hit=Math.max(44,diameter,Number(options.hitSize)||44), radius=diameter/2;
    root.style.setProperty('--ap-color',color); root.style.setProperty('--ap-diameter',diameter+'px');
    root.style.setProperty('--ap-hit-size',hit+'px'); root.style.setProperty('--ap-opacity',String(options.opacity ?? .7));
    root.style.zIndex=String(options.zIndex ?? 1000);
    const svg=document.createElementNS(SVG,'svg'); svg.classList.add('ap-pointer-lines'); svg.setAttribute('aria-hidden','true');
    const defs=document.createElementNS(SVG,'defs'), arrow=document.createElementNS(SVG,'marker');
    arrow.id=id+'-arrow'; arrow.setAttribute('viewBox','0 0 8 8'); arrow.setAttribute('refX','8'); arrow.setAttribute('refY','4');
    arrow.setAttribute('markerWidth','8'); arrow.setAttribute('markerHeight','8'); arrow.setAttribute('markerUnits','userSpaceOnUse'); arrow.setAttribute('orient','auto');
    const tip=document.createElementNS(SVG,'path');tip.setAttribute('d','M0 0 L8 4 L0 8 Z');arrow.append(tip);defs.append(arrow);
    const clip=document.createElementNS(SVG,'clipPath'), clipRect=document.createElementNS(SVG,'rect');
    clip.id=id+'-clip';clip.setAttribute('clipPathUnits','userSpaceOnUse');clip.append(clipRect);defs.append(clip);
    svg.append(defs);root.append(svg);document.body.append(root);
    let destroyed=false, raf=0, timer=0, active=null, hover=null, scope, lastMode, lastPlatform,
      initialized=false, lastHostId, webFocus=null, webDeadline=0, lastRows=[], linkedDoc=null;
    const nodes=new Map(), docState=new Map(), observed=new Set(), reduced=global.matchMedia('(prefers-reduced-motion: reduce)');
    const getItems=()=>Array.from(options.getItems() || []).filter(x=>x && x.id!=null).map(x=>({...x,id:String(x.id)}));
    const hostActive=()=>options.getActiveId ? options.getActiveId() : active;
    const getMode=()=>options.getMode ? options.getMode() : 'review';
    const getPlatform=()=>options.getPlatform ? options.getPlatform() : 'H5';
    const getScope=()=>options.getScopeKey ? options.getScopeKey() : '';
    const targetOf=item=>resolve(item.target);
    const docOf=item=>resolve(item.doc);
    const eligible=item=>!item.documentOnly && present(targetOf(item));
    const clearTimer=()=>{global.clearTimeout(timer);timer=0;};
    function clearSelection() {
      clearTimer();active=null;hover=null;webFocus=null;webDeadline=0;
      if(linkedDoc) linkedDoc.classList.remove('ap-doc-selected');linkedDoc=null;
    }
    function startWeb(id) {
      clearTimer();webFocus=id;
      for(const n of nodes.values())n.button.classList.remove('ap-pointer-pulse');
      const ms=reduced.matches ? 3000 : 4200;webDeadline=Date.now()+ms;
      timer=global.setTimeout(()=>{webFocus=null;webDeadline=0;refresh();},ms);
    }
    function trackDocs(items) {
      const current=new Set();
      for (const item of items) {
        const doc=docOf(item);if (!doc || !eligible(item) || options.bindDocs===false) continue;
        current.add(doc);
        if (!docState.has(doc)) {
          docState.set(doc,{role:doc.getAttribute('role'),tabindex:doc.getAttribute('tabindex')});
          doc.classList.add('ap-doc-link');
          if(!/^(A|BUTTON|INPUT|SELECT|TEXTAREA|SUMMARY)$/.test(doc.tagName)) {
            if(!doc.hasAttribute('role'))doc.setAttribute('role','button');
            if(!doc.hasAttribute('tabindex'))doc.tabIndex=0;
          }
        }
      }
      for (const [doc,saved] of docState) if(!current.has(doc)) {
        doc.classList.remove('ap-doc-link','ap-doc-selected');
        if(saved.role===null)doc.removeAttribute('role');else doc.setAttribute('role',saved.role);
        if(saved.tabindex===null)doc.removeAttribute('tabindex');else doc.setAttribute('tabindex',saved.tabindex);
        docState.delete(doc);
      }
    }
    function updateObserved(elements) {
      if(!resizeObserver)return;
      const wanted=new Set(elements.filter(el=>el && el.nodeType===1));
      for(const el of observed)if(!wanted.has(el)){resizeObserver.unobserve(el);observed.delete(el);}
      for(const el of wanted)if(!observed.has(el)){resizeObserver.observe(el);observed.add(el);}
    }
    function setDocHighlight(items) {
      const item=items.find(x=>x.id===active && eligible(x)), doc=item ? docOf(item) : null;
      if(linkedDoc!==doc){if(linkedDoc)linkedDoc.classList.remove('ap-doc-selected');linkedDoc=doc;}
      if(linkedDoc)linkedDoc.classList.add('ap-doc-selected');
    }
    function ensureNode(item) {
      let n=nodes.get(item.id);
      if(!n){
        const button=document.createElement('button');button.type='button';button.className='ap-pointer-marker';button.dataset.annotationId=item.id;
        const number=document.createElement('span');number.className='ap-pointer-number';button.append(number);root.append(button);
        const group=document.createElementNS(SVG,'g'), line=document.createElementNS(SVG,'line');group.classList.add('ap-pointer-line');group.setAttribute('clip-path','url(#'+clip.id+')');
        line.setAttribute('marker-end','url(#'+id+'-arrow)');group.append(line);svg.append(group);
        button.addEventListener('click',()=>select(item.id,{source:'marker'}));
        button.addEventListener('pointerenter',()=>{hover=item.id;refresh();});
        button.addEventListener('pointerleave',()=>{hover=null;refresh();});
        button.addEventListener('focus',()=>{hover=item.id;refresh();});
        button.addEventListener('blur',()=>{hover=null;refresh();});
        n={button,number,group,line};nodes.set(item.id,n);
      }
      n.number.textContent=String(item.number ?? item.id);
      n.button.setAttribute('aria-label','注释编号'+String(item.number ?? item.id));
      n.button.setAttribute('aria-pressed',String(active===item.id));
      return n;
    }
    function render() {
      raf=0;if(destroyed)return;
      const mode=getMode(), platform=getPlatform(), scopeKey=getScope(), host=hostActive();
      const changed=initialized && (scopeKey!==scope || mode!==lastMode || platform!==lastPlatform);
      if(changed){clearSelection();lastHostId=host;}
      else if(!initialized){active=platform==='H5' && host!=null ? String(host) : null;lastHostId=host;}
      else if(options.getActiveId && host!==lastHostId){
        lastHostId=host;
        if (host==null) clearSelection();
        else {active=String(host);if(platform!=='H5')startWeb(active);}
      }
      initialized=true;scope=scopeKey;lastMode=mode;lastPlatform=platform;
      const items=getItems(), viewport=resolve(options.viewport), frame=resolve(options.frame);
      // A modal may disappear without changing route or host selection.
      // An offscreen but still mounted target remains eligible for scrolling.
      if (active !== null && !items.some(item => item.id === active && eligible(item))) clearSelection();
      if (hover !== null && !items.some(item => item.id === hover && eligible(item))) hover = null;
      trackDocs(mode==='review' ? items : []);setDocHighlight(mode==='review' ? items : []);
      updateObserved([viewport,frame,...items.map(targetOf)]);
      const liveIds=new Set(items.map(x=>x.id));
      for(const [key,n] of nodes)if(!liveIds.has(key)){n.button.remove();n.group.remove();nodes.delete(key);}
      for(const [key,n] of nodes){n.button.hidden=true;n.group.style.display='none';if(platform==='H5'||key!==webFocus)n.button.classList.remove('ap-pointer-pulse');}
      lastRows=[];
      root.hidden=mode!=='review';
      if(mode!=='review' || !present(viewport) || !present(frame))return;
      const viewportVisible=visibleBox(viewport,box({left:0,top:0,right:global.innerWidth,bottom:global.innerHeight}));
      if(!viewportVisible)return;
      const vp=intersection(innerBox(viewport),viewportVisible), fr=box(frame.getBoundingClientRect());
      if(vp.width<=0 || vp.height<=0)return;
      clipRect.setAttribute('x',String(vp.left));clipRect.setAttribute('y',String(vp.top));clipRect.setAttribute('width',String(vp.width));clipRect.setAttribute('height',String(vp.height));
      svg.setAttribute('viewBox','0 0 '+global.innerWidth+' '+global.innerHeight);
      const gap=platform==='H5' ? Number(options.gap ?? 50) : Number(options.webGap ?? 14);
      const left=fr.left-gap-radius, right=fr.right+gap+radius, fits=x=>x-hit/2>=vp.left && x+hit/2<=vp.right;
      let cx=null;
      if(options.side==='right')cx=fits(right)?right:(fits(left)?left:null);
      else cx=fits(left)?left:(fits(right)?right:null);
      if(cx===null)return;
      const side=cx<fr.left?'left':'right', chosen=platform==='H5' ? null : webFocus;
      if(platform!=='H5' && !chosen)return;
      const rows=items.filter(item=>!item.documentOnly && (platform==='H5' || item.id===chosen)).map(item=>{
        const target=targetOf(item), visible=visibleBox(target,vp);
        return visible ? {item,target,visible,cy:(visible.top+visible.bottom)/2} : null;
      }).filter(Boolean).sort((a,b)=>a.cy-b.cy || a.visible.left-b.visible.left || a.item.id.localeCompare(b.item.id));
      let previous=-Infinity, crowded=false;
      for(const row of rows){
        const desired=clamp(row.cy,vp.top+hit/2,vp.bottom-hit/2);
        row.y=Math.max(desired,previous+hit);previous=row.y;
        if(Math.abs(row.y-desired)>.5)crowded=true;
      }
      if(rows.length && rows[rows.length-1].y>vp.bottom-hit/2){
        crowded=true;
        for(let i=rows.length-1;i>=0;i--)rows[i].y=Math.min(rows[i].y,vp.bottom-hit/2-(rows.length-1-i)*hit);
      }
      const visibleRows=[];
      for(const row of rows){
        if(row.y-hit/2<vp.top || row.y+hit/2>vp.bottom)continue;
        const n=ensureNode(row.item), x1=cx+(side==='left'?radius:-radius), x2=side==='left'?row.visible.left:row.visible.right;
        n.button.hidden=false;n.button.style.left=(cx-hit/2)+'px';n.button.style.top=(row.y-hit/2)+'px';
        n.button.classList.toggle('is-active',row.item.id===active);
        n.button.classList.toggle('ap-pointer-pulse',platform!=='H5'&&!reduced.matches&&webDeadline-Date.now()>3000);
        row.line={x1,y1:row.y,x2,y2:row.cy};
        for(const [k,v]of Object.entries(row.line))n.line.setAttribute(k,String(v));
        row.node=n;visibleRows.push(row);
      }
      for(let i=0;i<visibleRows.length;i++)for(let j=i+1;j<visibleRows.length;j++)if(segmentsOverlap(visibleRows[i].line,visibleRows[j].line))crowded=true;
      const focused=hover || active;
      for(const row of visibleRows){
        const show=!crowded || row.item.id===focused;
        row.node.group.style.display=show?'':'none';
        lastRows.push({id:row.item.id,number:row.item.number,side,circle:{cx,cy:row.y,radius},
          hit:{left:cx-hit/2,top:row.y-hit/2,width:hit,height:hit},target:row.visible,
          line:{...row.line,visible:show},crowded});
      }
    }
    function refresh(){if(!destroyed&&!raf)raf=global.requestAnimationFrame(render);}
    function select(value, meta) {
      if(destroyed)return false;
      const id=String(value), source=meta?.source || 'api';
      let item=getItems().find(x=>x.id===id);
      if(!item || !eligible(item))return false;
      const s=getScope(), p=getPlatform(), m=getMode();
      if(initialized&&(s!==scope||p!==lastPlatform||m!==lastMode))clearSelection();
      initialized=true;scope=s;lastMode=m;lastPlatform=p;active=id;lastHostId=hostActive();
      if(p!=='H5')startWeb(id);
      if(options.onSelect)options.onSelect(id,{source});
      item=getItems().find(x=>x.id===id) || item;
      if(source==='marker') {
        if(options.revealDoc)options.revealDoc(item,{source});else scrollLocal(docOf(item));
      } else {
        if(options.revealTarget)options.revealTarget(item,{source});else scrollLocal(targetOf(item));
      }
      refresh();return true;
    }
    function docEvent(event) {
      if(options.bindDocs===false || getMode()!=='review')return;
      if(event.type==='keydown' && !['Enter',' '].includes(event.key))return;
      const item=getItems().find(x=>{const doc=docOf(x);return doc&&doc.contains(event.target)&&eligible(x);});
      if(!item)return;
      const doc=docOf(item), control=event.target.closest?.('a,button,input,select,textarea,summary,[data-annotation-no-select]');
      if(control && control!==doc)return;
      if(event.type==='keydown')event.preventDefault();
      select(item.id,{source:'doc'});
    }
    const observer=new MutationObserver(records=>{
      if(records.some(record=>{
        if(root.contains(record.target))return false;
        if(record.type==='attributes' && record.attributeName==='class') {
          const strip=s=>(s||'').split(/\s+/).filter(x=>x&&!/^ap-doc-/.test(x)).sort().join(' ');
          if(strip(record.oldValue)===strip(record.target.getAttribute('class')))return false;
        }
        if(record.type==='attributes' && docState.has(record.target) && ['role','tabindex'].includes(record.attributeName))return false;
        return true;
      }))refresh();
    });
    const resizeObserver=global.ResizeObserver ? new ResizeObserver(refresh) : null;
    observer.observe(resolve(options.observeRoot) || document.body,{subtree:true,childList:true,attributes:true,attributeOldValue:true});
    document.addEventListener('scroll',refresh,true);global.addEventListener('resize',refresh);
    document.addEventListener('click',docEvent);document.addEventListener('keydown',docEvent);
    if(global.visualViewport){global.visualViewport.addEventListener('resize',refresh);global.visualViewport.addEventListener('scroll',refresh);}
    const onReduced=()=>{if(webFocus)startWeb(webFocus);refresh();};
    if(reduced.addEventListener)reduced.addEventListener('change',onReduced);
    refresh();
    return {
      refresh,select,
      inspect:()=>({instanceId:id,destroyed,mode:getMode(),platform:getPlatform(),scopeKey:scope,
        activeId:active,hoverId:hover,webFocusId:webFocus,webDeadline,rows:lastRows.map(x=>JSON.parse(JSON.stringify(x)))}),
      destroy(){
        if(destroyed)return;destroyed=true;clearSelection();if(raf)global.cancelAnimationFrame(raf);
        observer.disconnect();if(resizeObserver)resizeObserver.disconnect();
        document.removeEventListener('scroll',refresh,true);global.removeEventListener('resize',refresh);
        document.removeEventListener('click',docEvent);document.removeEventListener('keydown',docEvent);
        if(global.visualViewport){global.visualViewport.removeEventListener('resize',refresh);global.visualViewport.removeEventListener('scroll',refresh);}
        if(reduced.removeEventListener)reduced.removeEventListener('change',onReduced);
        trackDocs([]);nodes.clear();observed.clear();lastRows=[];root.remove();
      }
    };
  }
  global.AnnotationPointers=Object.freeze({version:'1.0.0',create});
})(window);
