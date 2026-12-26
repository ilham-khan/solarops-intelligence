"use strict";
(() => {
  const data = window.SOLAR_DATA;
  const $ = id => document.getElementById(id);
  const text = (id, value) => { $(id).textContent = value; };
  const fmt = (n, digits = 1) => n.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const pct = n => fmt(n * 100, 1) + "%";
  const {sum,filterReadings,estimate,dailyAggregate,paginate,toCSV} = window.SolarAnalytics;
  const PAGE_SIZE = 6;
  let filtered = [], page = 0;
  const options = data.sites.map(s => {
    const option = document.createElement("option");
    option.value = s.site_id;
    option.textContent = s.site_name + " · " + s.capacity_kwp + " kWp";
    return option;
  });
  $("siteFilter").append(...options);
  const formatDate = date => new Date(date + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  const getFiltered = () => filterReadings(data.readings, $("siteFilter").value, $("rangeFilter").value);
  function render() {
    filtered = getFiltered();
    page = 0;
    const actual = sum(filtered, "actual_kwh"), expected = sum(filtered, "expected_kwh"), alerts = sum(filtered, "alert");
    $("actualKpi").innerHTML = fmt(actual / 1000, 2) + " <small>MWh</small>";
    $("expectedKpi").innerHTML = fmt(expected / 1000, 2) + " <small>MWh</small>";
    text("ratioKpi", expected ? pct(actual / expected) : "—");
    text("alertKpi", alerts);
    text("actualSub", filtered.length + " site-day observations");
    text("alertSub", pct(alerts / Math.max(1, filtered.length)) + " of selected readings");
    text("periodLabel", formatDate(filtered[0].date) + " – " + formatDate(filtered.at(-1).date) + " " + filtered.at(-1).date.slice(0,4));
    text("alertCount", alerts);
    renderSites();
    renderTable();
    drawChart();
  }
  function renderSites() {
    const groups = data.sites.map(s => ({ ...s, rows: filtered.filter(r => r.site_id === s.site_id) })).filter(s => s.rows.length);
    const container = $("siteBars");
    container.replaceChildren();
    for (const site of groups) {
      const actual = sum(site.rows, "actual_kwh"), expected = sum(site.rows, "expected_kwh");
      const ratio = expected ? actual / expected : 0;
      const div = document.createElement("div");
      div.className = "site-row";
      // The input payload is generated locally using fixed, synthetic site names.
      div.innerHTML = '<div class="site-row-head"><strong></strong><small></small><span class="site-ratio"></span></div><div class="bar-track"><div class="bar-fill"></div></div><div class="site-row-foot"><span></span><span></span></div>';
      div.querySelector("strong").textContent = site.site_name;
      div.querySelector("small").textContent = site.capacity_kwp + " kWp";
      div.querySelector(".site-ratio").textContent = pct(ratio);
      div.querySelector(".bar-fill").style.width = Math.min(100, ratio * 100) + "%";
      const spans = div.querySelectorAll(".site-row-foot span");
      spans[0].textContent = fmt(actual / 1000, 2) + " MWh";
      spans[1].textContent = sum(site.rows, "alert") + " alerts";
      container.append(div);
    }
  }
  function renderTable() {
    const result = paginate(filtered,page,PAGE_SIZE,$("showAll").checked);
    const {total,totalPages,visible}=result; page=result.page;
    const tbody = $("alertsBody");
    tbody.replaceChildren();
    if (!visible.length) {
      const tr = tbody.insertRow(); const td = tr.insertCell(); td.colSpan = 6; td.textContent = "No matching alerts in this selection.";
    }
    for (const row of visible) {
      const tr = tbody.insertRow();
      [row.date, row.site_name, fmt(row.actual_kwh), fmt(row.expected_kwh), fmt(row.shortfall_pct) + "%", row.alert ? "Alert" : "Normal"].forEach((v,i) => {
        const td = tr.insertCell();
        if (i >= 2 && i <= 4) td.className = "number";
        if (i === 5) {
          const tag = document.createElement("span");
          tag.className = row.alert ? "tag alert" : "tag";
          tag.textContent = v; td.append(tag);
        } else td.textContent = v;
      });
    }
    text("rowsLabel", total ? `Showing ${page*PAGE_SIZE+1}–${Math.min(total,(page+1)*PAGE_SIZE)} of ${total}` : "0 readings");
    $("prevPage").disabled = page === 0;
    $("nextPage").disabled = page >= totalPages - 1;
  }
  function drawChart() {
    const canvas = $("trend"), ctx = canvas.getContext("2d");
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height || !filtered.length) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(rect.width * dpr); canvas.height = Math.round(rect.height * dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0);
    const daily = dailyAggregate(filtered);
    const w = rect.width, h = rect.height, margin = { left: 44, right: 26, top: 16, bottom: 32 };
    const plotW = w-margin.left-margin.right, plotH = h-margin.top-margin.bottom;
    const max = Math.max(...daily.flatMap(d => [d.actual,d.expected]),1);
    const raw = max/4, scale = 10**Math.floor(Math.log10(raw)), step = Math.ceil(raw/scale)*scale;
    const ymax = step*4;
    const x = i => margin.left + plotW * i / Math.max(1,daily.length-1);
    const y = v => margin.top + plotH * (1-v/ymax);
    ctx.font = "10px system-ui,sans-serif"; ctx.textBaseline = "middle"; ctx.textAlign = "right";
    for(let i=0;i<=4;i++){
      const val = i*step, py = y(val);
      ctx.beginPath(); ctx.moveTo(margin.left,py); ctx.lineTo(w-margin.right,py);
      ctx.strokeStyle="#e5ebed"; ctx.lineWidth=1; ctx.stroke();
      ctx.fillStyle="#6b808b"; ctx.fillText(fmt(val,0),margin.left-7,py);
    }
    const tickCount=Math.min(w < 380 ? 4 : 6,daily.length);
    ctx.textAlign="center";ctx.textBaseline="top";
    for(let j=0;j<tickCount;j++){
      const i = Math.round(j*(daily.length-1)/Math.max(1,tickCount-1));
      ctx.fillText(formatDate(daily[i].date),x(i),h-margin.bottom+10);
    }
    ctx.beginPath(); ctx.moveTo(x(0),y(0));
    daily.forEach((d,i)=>ctx.lineTo(x(i),y(d.actual)));
    ctx.lineTo(x(daily.length-1),y(0)); ctx.closePath();
    const gradient = ctx.createLinearGradient(0,margin.top,0,h-margin.bottom);
    gradient.addColorStop(0,"rgba(18,134,106,.18)");gradient.addColorStop(1,"rgba(18,134,106,.015)");
    ctx.fillStyle=gradient;ctx.fill();
    function line(field,color,dashes) {
      ctx.beginPath(); daily.forEach((d,i)=>i ? ctx.lineTo(x(i),y(d[field])) : ctx.moveTo(x(i),y(d[field])));
      ctx.strokeStyle=color;ctx.lineWidth=2;ctx.lineJoin="round";ctx.setLineDash(dashes);ctx.stroke();ctx.setLineDash([]);
    }
    line("expected","#829ab6",[5,4]);
    line("actual","#12866a",[]);
    daily.forEach((d,i)=>{if(d.alert){ctx.beginPath();ctx.arc(x(i),y(d.actual),3.5,0,Math.PI*2);ctx.fillStyle="#d99047";ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=1;ctx.stroke();}});
    text("chartSummary",`Daily actual energy ranges from ${fmt(Math.min(...daily.map(d=>d.actual)))} to ${fmt(Math.max(...daily.map(d=>d.actual)))} kWh. ${daily.filter(d=>d.alert).length} days include alerts.`);
  }
  function forecast() {
    const ids = ["capacity","sun","temp","age"];
    const inputs = ids.map(id => $(id));
    if(inputs.some(el => !el.checkValidity() || el.value.trim() === "")) {
      text("forecastValue","—");text("forecastBaseline","Enter values within the displayed field limits.");return;
    }
    const [cap,sun,temp,age] = inputs.map(el=>Number(el.value));
    const model=data.metrics.model, energy=estimate(model,cap,sun,temp,age);
    text("forecastValue",fmt(energy)+" kWh");
    text("forecastBaseline","Fixed-ratio baseline: "+fmt(cap*sun*.78)+" kWh");
    const values={capacity_kwp:cap,sun_hours:sun,temperature_c:temp,age_years:age};
    const extrapolation=Object.entries(values).some(([k,v])=>v<model.training_bounds[k][0] || v>model.training_bounds[k][1]);
    text("forecastNote",extrapolation ? "Caution: one or more inputs are outside the illustrative training-domain bounds. Not operationally validated." : "Scenario estimate, not a weather forecast or an engineering guarantee.");
  }
  function model() {
    const e = data.metrics.evaluation, d = data.metrics.detection, mae=e.ridge.mae_kwh, baseline=e.baseline.mae_kwh;
    text("maeValue",fmt(mae,2)+" kWh");text("improvement",pct(1-mae/baseline)+" lower MAE");
    text("baseMae",fmt(baseline,2)+" kWh");text("ridgeMae",fmt(mae,2)+" kWh");
    $("baseBar").style.width="100%";$("ridgeBar").style.width=(mae/baseline*100)+"%";
    text("precision",pct(d.precision));text("recall",pct(d.recall));text("threshold",pct(data.metrics.model.alert_threshold));
    text("modelNote",`MAE evaluated on ${e.rows} normal synthetic test readings; detection evaluated on all ${d.rows} readings (${d.tp} true alerts, ${d.fp} false alerts, ${d.fn} missed faults). Real-world performance is unknown.`);
  }
  $("siteFilter").addEventListener("change",render);
  $("rangeFilter").addEventListener("change",render);
  $("showAll").addEventListener("change",()=>{page=0;renderTable();});
  $("prevPage").addEventListener("click",()=>{page--;renderTable();});
  $("nextPage").addEventListener("click",()=>{page++;renderTable();});
  ["capacity","sun","temp","age"].forEach(id=>$(id).addEventListener("input",forecast));
  $("export").addEventListener("click",()=>{
    const csv=toCSV(filtered);
    const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
    const link=document.createElement("a");link.href=url;link.download="solarops-holdout-readings.csv";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  document.querySelectorAll("nav a").forEach(a=>a.addEventListener("click",()=>{document.querySelectorAll("nav a").forEach(item=>item.classList.remove("active"));a.classList.add("active");}));
  new ResizeObserver(drawChart).observe($("trend"));
  render();forecast();model();
})();
