async function fetchJSON(url, opts = {}) {
    const res = await fetch(url, opts);
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(`HTTP ${res.status}: ${txt}`);
    }
    return res.json();
  }
  
  function el(id) { return document.getElementById(id); }
  
  function renderTable(items) {
    if (!items || items.length === 0) {
      el("tableWrap").innerHTML = `<div class="p-4 text-sm text-slate-400">추천 결과가 없습니다.</div>`;
      return;
    }
  
    const rows = items.map((it, idx) => {
      const tags = (it.tags || []).join(", ");
      const score = (it.score ?? 0).toFixed(1);
      const name = it.name ? it.name : "";
      return `
        <tr class="border-b border-white/5 hover:bg-white/5 cursor-pointer" data-symbol="${it.symbol}" data-name="${name}">
          <td class="px-3 py-2 text-xs text-slate-500">${idx + 1}</td>
          <td class="px-3 py-2 text-sm font-medium text-slate-100">${it.symbol}</td>
          <td class="px-3 py-2 text-sm text-slate-200">${name}</td>
          <td class="px-3 py-2 text-sm text-slate-200">${score}</td>
          <td class="px-3 py-2 text-xs text-slate-400">${tags}</td>
        </tr>
      `;
    }).join("");
  
    el("tableWrap").innerHTML = `
      <table class="w-full text-left">
        <thead class="sticky top-0 bg-slate-950/80 backdrop-blur border-b border-white/10">
          <tr>
            <th class="px-3 py-2 text-xs text-slate-400 w-12">#</th>
            <th class="px-3 py-2 text-xs text-slate-400 w-24">코드</th>
            <th class="px-3 py-2 text-xs text-slate-400">종목명</th>
            <th class="px-3 py-2 text-xs text-slate-400 w-20">점수</th>
            <th class="px-3 py-2 text-xs text-slate-400">태그</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }
  
  function plotChart(chart) {
    const x = chart.dates;
  
    // 상단: 캔들 + MA
    const candle = {
      type: "candlestick",
      x,
      open: chart.open,
      high: chart.high,
      low: chart.low,
      close: chart.close,
      name: "OHLC",
      xaxis: "x",
      yaxis: "y",
    };
  
    const ma20 = { type: "scatter", mode: "lines", x, y: chart.ma20, name: "MA20", xaxis: "x", yaxis: "y" };
    const ma60 = { type: "scatter", mode: "lines", x, y: chart.ma60, name: "MA60", xaxis: "x", yaxis: "y" };
  
    // 하단: 거래량 bar
    const vol = {
      type: "bar",
      x,
      y: chart.volume,
      name: "Volume",
      xaxis: "x",
      yaxis: "y2",
      opacity: 0.7,
    };
  
    const layout = {
      margin: { l: 48, r: 10, t: 10, b: 40 },
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
  
      // 같은 x 공유
      xaxis: {
        showgrid: false,
        color: "#cbd5e1",
        rangeslider: { visible: false },
      },
  
      // ✅ 상단(가격) 영역
      yaxis: {
        domain: [0.32, 1.0],
        showgrid: true,
        gridcolor: "rgba(255,255,255,0.06)",
        color: "#cbd5e1",
      },
  
      // ✅ 하단(거래량) 영역
      yaxis2: {
        domain: [0.0, 0.25],
        showgrid: true,
        gridcolor: "rgba(255,255,255,0.06)",
        color: "#cbd5e1",
      },
  
      legend: { orientation: "h", x: 0, y: 1.1, font: { color: "#cbd5e1" } },
      bargap: 0.15,
    };
  
    const config = { displayModeBar: false, responsive: true };
    Plotly.newPlot("chart", [candle, ma20, ma60, vol], layout, config);
  }
  
  async function loadReco() {
    const market = el("market").value;
    const limit = parseInt(el("limit").value || "50", 10);
  
    el("meta").textContent = "불러오는 중...";
    const data = await fetchJSON(`/api/reco/latest?market=${encodeURIComponent(market)}&limit=${limit}`);
    renderTable(data.items || []);
    el("meta").textContent = `run_id=${data.run_id} / ${data.items?.length || 0}건`;
  
    // row click
    el("tableWrap").querySelectorAll("tr[data-symbol]").forEach((tr) => {
      tr.addEventListener("click", async () => {
        const symbol = tr.getAttribute("data-symbol");
        const name = tr.getAttribute("data-name") || "";
        el("chartTitle").textContent = `${symbol} ${name}`.trim();
  
        try {
          const chart = await fetchJSON(`/api/chart/${encodeURIComponent(symbol)}?limit=220`);
          plotChart(chart);
        } catch (e) {
          el("chartTitle").textContent = `차트 로딩 실패: ${e.message}`;
        }
      });
    });
  }
  
  document.addEventListener("DOMContentLoaded", () => {
    el("btnReco").addEventListener("click", () => {
      loadReco().catch((e) => { el("meta").textContent = e.message; });
    });
  
    // 첫 진입 시 자동 로드(원치 않으면 주석처리)
    loadReco().catch(() => {});
  });