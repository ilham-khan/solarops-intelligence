"use strict";
const {test}=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const {sum,filterReadings,estimate,dailyAggregate,paginate,toCSV}=require("../docs/analytics.js");
const data=JSON.parse(fs.readFileSync("docs/data.js","utf8").split("window.SOLAR_DATA = ")[1].trim().replace(/;$/,""));
const rows=data.readings, model=data.metrics.model;

test("all 220 test observations and 18 alerts are available",()=>{
  assert.equal(filterReadings(rows,"all","all").length,220);
  assert.equal(sum(rows,"alert"),18);
});
test("site and period filters combine",()=>{
  const selected=filterReadings(rows,"PV-02","14");
  assert.equal(selected.length,14);
  assert.ok(selected.every(r=>r.site_id==="PV-02"));
  assert.equal(selected[0].date,"2025-12-18");
});
test("browser estimator matches Python exported predictions",()=>{
  for(const r of rows){
    assert.ok(Math.abs(estimate(model,r.capacity_kwp,r.sun_hours,r.temperature_c,r.age_years)-r.expected_kwh)<=.000501);
  }
  assert.equal(estimate(model,25,0,25,2),0);
  assert.throws(()=>estimate(model,-1,4,25,2),RangeError);
});
test("daily aggregation preserves energy totals",()=>{
  const days=dailyAggregate(rows);
  assert.equal(days.length,55);
  assert.ok(Math.abs(sum(days,"actual")-sum(rows,"actual_kwh"))<1e-7);
  assert.ok(Math.abs(sum(days,"expected")-sum(rows,"expected_kwh"))<1e-7);
});
test("pagination shows most severe shortfalls, handles no alerts",()=>{
  const page=paginate(rows,0,6,false);
  assert.equal(page.total,18);
  assert.equal(page.totalPages,3);
  assert.ok(page.visible.every(r=>r.alert));
  assert.ok(page.visible[0].shortfall_pct>=page.visible[5].shortfall_pct);
  assert.equal(paginate([],5,6,false).page,0);
  assert.equal(paginate(rows,99,6,false).page,2);
});
test("export includes exactly the filtered rows and header",()=>{
  const selected=filterReadings(rows,"PV-02","14");
  const csv=toCSV(selected);
  assert.equal(csv.trim().split("\n").length,15);
  assert.ok(csv.includes("expected_kwh"));
  assert.ok(csv.trim().split("\n").slice(1).every(r=>r.includes("PV-02")));
});
