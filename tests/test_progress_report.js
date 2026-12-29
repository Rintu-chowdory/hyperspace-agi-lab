'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const values = new Map([
  ['hyperspace-review:evaluation_demo:case-a', JSON.stringify({score:4, notes:'missing validation missing tests', saved_at:'2026-12-29T12:00:00Z'})],
  ['hyperspace-review:evaluation_demo:case-b', JSON.stringify({score:8, notes:'clear output and clear evidence', saved_at:'2026-12-29T12:01:00Z'})],
  ['hyperspace-review:evaluation_other:case-x', JSON.stringify({score:10, notes:'unlinked review', saved_at:'2026-12-29T12:02:00Z'})],
]);
const localStorage = { get length(){return values.size;}, key(i){return [...values.keys()][i] ?? null;}, getItem(k){return values.get(k) ?? null;} };
const window = {};
vm.runInNewContext(fs.readFileSync('web/assets/progress-report.js','utf8'), {window, localStorage});
const result = window.HyperspaceProgressReport.generate(
  [{id:1,title:'Planner reliability',status:'active'}],
  [{id:2,goal_id:1,title:'Validate planner',status:'completed',outcome:'Manual outcome'}],
  [{available:true,experiment_id:2,goal_id:1,link:{report_id:'evaluation_demo',case_ids:['case-a','case-b']},summary:{quality_flags:['missing_phrase']}}],
  [{id:'evaluation_demo',model:'local'}],
);
assert.match(result.markdown, /Linked human reviews: 2/);
assert.match(result.markdown, /Mean linked score: 6\.00\/10/);
assert.match(result.markdown, /missing_phrase: 1 evidence link/);
assert.match(result.markdown, /missing: 2 occurrences/);
assert.match(result.markdown, /not sentiment analysis/);
assert.doesNotMatch(result.markdown, /unlinked review/);
assert.match(result.html, /Planner reliability/);
assert.match(result.html, /6\.00\/10/);
console.log('Stage 12D progress-report tests: 8 assertions passed.');
