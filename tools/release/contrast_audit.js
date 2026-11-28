// WCAG 2.2 SC 1.4.3 using rendered styles (not antialiased glyph edge pixels).
// CSS alpha is composited over ancestor backgrounds. Plotly SVG annotation and
// hover surfaces are resolved from their rendered shapes. Native PDF frames,
// logos and raster figures are reported separately, not declared text passes.
() => {
  const rgba = value => {
    if (!value || value === 'none') return [0,0,0,0];
    const v = value.match(/[\d.]+/g)?.map(Number);
    if (value.startsWith('#')) {
      const h=value.slice(1);return [0,2,4].map(i=>parseInt(h.slice(i,i+2),16)).concat(1);
    }
    return v?.length>=3 ? [v[0],v[1],v[2],v[3]??1] : [0,0,0,0];
  };
  const over = (a,b) => [0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1);
  const lum = c => c.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
    .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
  const ratio = (a,b) => (Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
  const background = el => {
    let nodes=[];for(let p=el;p;p=p.parentElement)nodes.push(p);
    let bg=[255,255,255,1];
    for(const p of nodes.reverse())bg=over(rgba(getComputedStyle(p).backgroundColor),bg);
    const plot=el.closest('.js-plotly-plot');
    if(el instanceof SVGElement && plot?._fullLayout) {
      bg=rgba(plot._fullLayout.paper_bgcolor);
      const annotation=el.closest('.annotation-text-g');
      if(annotation?.querySelector('rect.bg'))bg=over(rgba(getComputedStyle(annotation.querySelector('rect.bg')).fill),bg);
      const hover=el.closest('.hovertext');
      if(hover?.querySelector('path'))bg=over(rgba(getComputedStyle(hover.querySelector('path')).fill),bg);
    }
    return bg;
  };
  const groups=new Map(), unresolved=[];
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  let node;while(node=walker.nextNode()) {
    const el=node.parentElement,text=node.textContent.trim();
    if(!el||!text||el.closest('script,style,noscript,[aria-hidden="true"]'))continue;
    if(document.fullscreenElement && !document.fullscreenElement.contains(el))continue;
    if(el.getClientRects().length===0)continue;
    const cs=getComputedStyle(el);if(cs.visibility!=='visible'||cs.display==='none')continue;
    let opacity=1,hidden=false;
    for(let p=el;p;p=p.parentElement){const c=getComputedStyle(p);opacity*=Number(c.opacity);hidden ||= c.visibility==='hidden'||c.display==='none';}
    if(hidden||opacity===0)continue;
    const bg=background(el),fg=rgba(el instanceof SVGElement?cs.fill:cs.color);
    fg[3]*=opacity;const rendered=over(fg,bg);
    const size=parseFloat(cs.fontSize),weight=parseInt(cs.fontWeight)||400;
    const minimum=size>=24||(size>=18.6666666667&&weight>=700)?3:4.5;
    const result={tag:el.tagName,component:el.closest('[data-testid]')?.getAttribute('data-testid')||el.closest('[role]')?.getAttribute('role')||el.closest('table')?.className||'html',
      foreground:rendered.slice(0,3),background:bg.slice(0,3),font_size_px:size,font_weight:weight,
      ratio:ratio(rendered,bg),required:minimum,opacity,
      disabled:!!el.closest(':disabled,[aria-disabled="true"]'),example:text.slice(0,130),count:1};
    const key=JSON.stringify([result.tag,result.component,result.foreground,result.background,size,weight,minimum,result.disabled]);
    if(groups.has(key))groups.get(key).count++;else groups.set(key,result);
  }
  const measurements=[...groups.values()];
  // Input values and placeholders are painted by the control, not text nodes.
  for(const el of document.querySelectorAll('input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]),textarea')) {
    if(!el.getClientRects().length || (document.fullscreenElement && !document.fullscreenElement.contains(el)))continue;
    const placeholder=!el.value,text=el.value||el.placeholder;if(!text)continue;
    const cs=getComputedStyle(el,placeholder?'::placeholder':null),bg=background(el);
    let opacity=1;for(let p=el;p;p=p.parentElement)opacity*=Number(getComputedStyle(p).opacity);
    const fg=rgba(cs.webkitTextFillColor && cs.webkitTextFillColor!=='currentcolor'?cs.webkitTextFillColor:cs.color);
    fg[3]*=opacity;const rendered=over(fg,bg);
    measurements.push({tag:el.tagName,component:placeholder?'input-placeholder':'input-value',
      foreground:rendered.slice(0,3),background:bg.slice(0,3),font_size_px:parseFloat(cs.fontSize),font_weight:parseInt(cs.fontWeight)||400,
      ratio:ratio(rendered,bg),required:4.5,opacity,disabled:el.disabled,example:text.slice(0,130),count:1});
  }
  for(const e of document.querySelectorAll('[data-testid="stDataFrame"] canvas'))
    if(e.getClientRects().length)unresolved.push('native dataframe canvas text; requires a pixel/manual check');
  const surfaces=[];
  for(const el of document.querySelectorAll('[data-testid="stMain"],[data-testid="stSidebar"],[data-testid="stCode"] pre,input:not([type="checkbox"]):not([type="radio"]),.c2-table th')) {
    if(document.fullscreenElement && !document.fullscreenElement.contains(el))continue;
    const r=el.getBoundingClientRect(),x=Math.floor(r.x+5),y=Math.floor(r.y+(r.height>500?100:r.height/2));
    if(x<0||y<0||x>=innerWidth||y>=innerHeight||r.width<12||r.height<12)continue;
    const hit=document.elementFromPoint(x,y);
    if(!hit || !(el===hit||el.contains(hit)))continue;
    surfaces.push({component:el.dataset.testid||el.tagName,x,y,expected:background(hit).slice(0,3)});
  }
  return {measurements,failures:measurements.filter(r=>r.ratio<r.required),unresolved,
    surfaces,device_pixel_ratio:devicePixelRatio,
    text_nodes:measurements.reduce((s,r)=>s+r.count,0),
    images:document.querySelectorAll('img').length,frames:document.querySelectorAll('iframe').length,
    semantic_tables:document.querySelectorAll('.c2-table').length};
}
