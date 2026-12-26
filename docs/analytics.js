"use strict";
(function (root) {
  const sum = (rows, key) => rows.reduce((acc, row) => acc + row[key], 0);
  function filterReadings(rows, site, range) {
    const dates = [...new Set(rows.map(r => r.date))].sort();
    const start = range === "all" ? dates[0] : dates[Math.max(0, dates.length - Number(range))];
    return rows.filter(r => r.date >= start && (site === "all" || r.site_id === site));
  }
  function estimate(model, capacity, sun, temperature, age) {
    if (![capacity,sun,temperature,age].every(Number.isFinite) || capacity <= 0 || sun < 0 || age < 0) throw new RangeError("Invalid scenario inputs");
    if (sun === 0) return 0;
    const features = [sun,sun*Math.max(temperature-25,0),sun*age];
    return Math.max(0, capacity*(model.intercept+features.reduce((acc,v,i)=>acc+v*model.coefficients[i],0)));
  }
  function dailyAggregate(rows) {
    const groups = new Map();
    for (const r of rows) {
      const day = groups.get(r.date) || {date:r.date,actual:0,expected:0,alert:false};
      day.actual += r.actual_kwh; day.expected += r.expected_kwh; day.alert ||= !!r.alert;
      groups.set(r.date,day);
    }
    return [...groups.values()].sort((a,b)=>a.date.localeCompare(b.date));
  }
  function paginate(rows, page, size, showAll) {
    const sorted = rows.filter(r=>showAll || r.alert).sort((a,b)=>b.shortfall_pct-a.shortfall_pct || b.date.localeCompare(a.date));
    const totalPages=Math.max(1,Math.ceil(sorted.length/size));
    const currentPage=Math.max(0,Math.min(page,totalPages-1));
    return {total:sorted.length,totalPages,page:currentPage,visible:sorted.slice(currentPage*size,(currentPage+1)*size)};
  }
  function toCSV(rows) {
    const fields=["date","site_id","capacity_kwp","sun_hours","temperature_c","actual_kwh","expected_kwh","shortfall_pct","alert","synthetic_fault"];
    const escape = v => {
      const s=String(v ?? "");
      return /[",\r\n]/.test(s) ? '"' + s.replaceAll('"','""') + '"' : s;
    };
    return [fields.join(","),...rows.map(r=>fields.map(k=>escape(r[k])).join(","))].join("\n")+"\n";
  }
  const api={sum,filterReadings,estimate,dailyAggregate,paginate,toCSV};
  if(typeof module==="object" && module.exports) module.exports=api;
  else root.SolarAnalytics=api;
})(typeof window === "undefined" ? globalThis : window);
