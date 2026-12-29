'use strict';
window.HyperspaceProgressReport = {
  generate: function (goals, experiments, evidence, evaluations) {
    const reviews = [];
    for (let i=0; i<localStorage.length; i++) {
      const key=localStorage.key(i);
      if (!key || !key.startsWith('hyperspace-review:') || key.startsWith('hyperspace-review-history:')) continue;
      const parts=key.split(':'); if(parts.length!==3) continue;
      try { const v=JSON.parse(localStorage.getItem(key)); if(Number.isInteger(v.score)&&v.score>=0&&v.score<=10&&typeof v.notes==='string'&&v.notes.length<=500) reviews.push({report_id:parts[1],case_id:parts[2],score:v.score,notes:v.notes}); } catch {}
    }
    const linked=[];
    for(const item of evidence){ if(!item.available||!item.link||!Array.isArray(item.link.case_ids)) continue; for(const caseId of item.link.case_ids){const review=reviews.find(r=>r.report_id===item.link.report_id&&r.case_id===caseId);if(review)linked.push({...review,goal_id:item.goal_id,experiment_id:item.experiment_id});} }
    const average=items=>items.length?items.reduce((sum,x)=>sum+x.score,0)/items.length:null;
    const flags=new Map(); for(const item of evidence){if(item.available)for(const flag of item.summary.quality_flags||[])flags.set(flag,(flags.get(flag)||0)+1);}
    const terms=new Map(), stop=new Set(['the','and','for','with','that','this','from','have','were','was','are','but','not','you','your','into','about','when','then','they','them','should','could','would','after','before','more','less','very','also','only','what','which','there','their','while','because','need','needs','some','each','case','model','test','tests']);
    for(const r of linked)for(const word of (r.notes.toLowerCase().match(/[a-z0-9-]{3,}/g)||[]))if(!stop.has(word))terms.set(word,(terms.get(word)||0)+1);
    const recurring=Array.from(terms.entries()).filter(x=>x[1]>=2).sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,8);
    const lines=['# Hyperspace AGI Lab — Research progress report','', 'Generated: '+new Date().toISOString(),'','## Scope and counts',
      '- Research goals: '+goals.length+' ('+goals.filter(x=>x.status==='active').length+' active, '+goals.filter(x=>x.status==='completed').length+' completed)',
      '- Experiments: '+experiments.length+' ('+experiments.filter(x=>x.status==='completed').length+' marked completed, '+experiments.filter(x=>x.status==='planned').length+' planned, '+experiments.filter(x=>x.status==='running').length+' running, '+experiments.filter(x=>x.status==='cancelled').length+' cancelled)',
      '- Evidence links: '+evidence.length+' ('+evidence.filter(x=>x.available).length+' available, '+evidence.filter(x=>!x.available).length+' unavailable)',
      '- Browser-local human reviews: '+reviews.length+' total; '+linked.length+' matched to linked evidence',
      '- Mean score among linked reviews: '+(average(linked)===null?'not available':average(linked).toFixed(2)+'/10'),'','## Goal-by-goal progress'];
    for(const goal of goals){const items=experiments.filter(x=>x.goal_id===goal.id), ev=evidence.filter(x=>x.goal_id===goal.id), scored=linked.filter(x=>x.goal_id===goal.id);
      lines.push('','### Goal #'+goal.id+': '+goal.title,'- Status: '+goal.status,'- Experiments: '+items.length,'- Evidence links: '+ev.length,'- Linked human reviews: '+scored.length,'- Mean linked score: '+(average(scored)===null?'not available':average(scored).toFixed(2)+'/10'));
      for(const x of items){const matched=linked.filter(r=>r.experiment_id===x.id);lines.push('- Experiment #'+x.id+' — '+x.title+' ['+x.status+']','  - User-entered outcome: '+(x.outcome||'Not recorded'),'  - Linked human reviews: '+matched.length+(matched.length?'; mean score '+average(matched).toFixed(2)+'/10':''));}
    }
    lines.push('','## Recurring diagnostic flags'); if(flags.size){for(const [flag,count] of Array.from(flags.entries()).sort((a,b)=>b[1]-a[1]))lines.push('- '+flag+': '+count+' evidence link(s)');}else lines.push('- No flags in available evidence.');
    lines.push('','## Repeated words in linked review notes'); if(recurring.length){for(const [word,count] of recurring)lines.push('- '+word+': '+count+' occurrences');}else lines.push('- No repeated terms found in notes attached to linked evidence.');
    lines.push('','## Interpretation limits','- Goal and experiment statuses/outcomes are manually entered, not independently verified.','- Human scores and notes are subjective browser-local annotations. Only reviews matching linked report/case IDs are included in per-goal feedback.','- Repeated note terms are lexical counts, not sentiment analysis or semantic interpretation.','- Evidence flags and structural validity do not establish reasoning quality, hypothesis truth, or model capability.','- This report is generated in the browser; it is not stored on the API or uploaded anywhere.');
    const esc=v=>String(v).replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[c]));
    const groups=goals.map(goal=>{const items=experiments.filter(x=>x.goal_id===goal.id), ev=evidence.filter(x=>x.goal_id===goal.id), scored=linked.filter(x=>x.goal_id===goal.id);return '<article class="evidence-item"><strong>#'+goal.id+' · '+esc(goal.title)+'</strong><p>Status: '+esc(goal.status)+' · '+items.length+' experiment(s) · '+ev.length+' evidence link(s)</p><p>Linked reviews: '+scored.length+' · Mean score: '+(average(scored)===null?'—':average(scored).toFixed(2)+'/10')+'</p>'+items.map(x=>'<p>Experiment #'+x.id+': '+esc(x.title)+' · '+esc(x.status)+' · '+esc(x.outcome||'Outcome not recorded')+'</p>').join('')+'</article>';}).join('');
    const flagHtml=flags.size?Array.from(flags.entries()).sort((a,b)=>b[1]-a[1]).map(x=>'<p>'+esc(x[0])+' · '+x[1]+' evidence link(s)</p>').join(''):'<p class="result-meta">No flags in available evidence.</p>';
    const termsHtml=recurring.length?recurring.map(x=>'<span class="tag">'+esc(x[0])+' · '+x[1]+'</span>').join(' '):'<p class="result-meta">No repeated terms found.</p>';
    const mean=average(linked);
    const html='<div class="metric-grid"><div class="metric"><strong>'+goals.length+'</strong><small>Goals</small></div><div class="metric"><strong>'+experiments.length+'</strong><small>Experiments</small></div><div class="metric"><strong>'+evidence.length+'</strong><small>Evidence links</small></div><div class="metric"><strong>'+linked.length+'</strong><small>Linked reviews</small></div></div><p class="result-meta">Mean linked human score: '+(mean===null?'Not available':mean.toFixed(2)+'/10')+'</p><div class="analytics-subheading">Progress by goal</div>'+(groups||'<div class="empty-state">No research goals recorded yet.</div>')+'<div class="analytics-subheading">Recurring diagnostic flags</div>'+flagHtml+'<div class="analytics-subheading">Repeated terms in linked review notes</div>'+termsHtml+'<p class="review-note">Descriptive report only. Statuses are user-entered; reviews remain browser-local; repeated terms are lexical counts, not sentiment or semantic analysis.</p>';
    return {html:html,markdown:lines.join('\n')};
  }
};