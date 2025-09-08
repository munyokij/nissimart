const { useEffect, useState, useMemo, useRef } = React;

const API_BASE = (location.hostname === "localhost" || location.hostname === "127.0.0.1")
  ? "http://localhost:8000"
  : "http://localhost:8000"; // adjust if deployed

function useFetch(url) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  useEffect(() => {
    let mounted = true;
    setLoading(true);
    fetch(url)
      .then(r => r.json())
      .then(d => { if (mounted) { setData(d); setError(null); } })
      .catch(e => setError(e))
      .finally(() => mounted && setLoading(false));
    return () => { mounted = false; }
  }, [url]);
  return { data, loading, error };
}

function KPI({ label, value, suffix }){
  return (
    <div className="card kpi">
      <div className="label">{label}</div>
      <div className="value">{value}{suffix || ""}</div>
    </div>
  );
}

function useChart(canvasRef, config){
  useEffect(() => {
    if (!canvasRef.current) return;
    const chart = new Chart(canvasRef.current, config);
    return () => chart.destroy();
  }, [JSON.stringify(config)]);
}

function Dashboard(){
  const [selectedClass, setSelectedClass] = useState("");
  const classes = useFetch(`${API_BASE}/classes`);
  const overall = useFetch(`${API_BASE}/kpi/overall`);
  const classUrl = selectedClass ? `${API_BASE}/kpi/class/${encodeURIComponent(selectedClass)}` : null;
  const classKpi = useFetch(classUrl || `${API_BASE}/health`); // placeholder until selected
  const atRiskUrl = `${API_BASE}/at-risk${selectedClass ? `?classId=${encodeURIComponent(selectedClass)}` : ""}`;
  const atRisk = useFetch(atRiskUrl);
  const trendUrl = `${API_BASE}/attendance/trend${selectedClass ? `?classId=${encodeURIComponent(selectedClass)}` : ""}`;
  const trend = useFetch(trendUrl);

  const trendCanvas = useRef(null);
  const barCanvas = useRef(null);

  const avgSubject = selectedClass && classKpi.data && classKpi.data.average_subject ? classKpi.data.average_subject :
                     (overall.data ? overall.data.average_subject : {});
  useChart(trendCanvas, {
    type: "line",
    data: {
      labels: trend.data ? trend.data.trend.map(t => t.date) : [],
      datasets: [{
        label: "Attendance Rate (%)",
        data: trend.data ? trend.data.trend.map(t => t.attendance_rate) : [],
        fill: false,
        tension: 0.2
      }]
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, max: 100 } }
    }
  });

  const barLabels = Object.keys(avgSubject || {});
  const barValues = barLabels.map(k => avgSubject[k]);
  useChart(barCanvas, {
    type: "bar",
    data: {
      labels: barLabels,
      datasets: [{ label: "Average Score", data: barValues }]
    },
    options: { responsive: true, plugins: { legend: { display:false } }, scales: { y: { beginAtZero: true, max: 100 } } }
  });

  return (
    <div>
      <div className="header">
        <div className="title">Nissmart School Analytics Dashboard</div>
        <div style={{display:"flex", gap:8}}>
          <select className="select" value={selectedClass} onChange={e => setSelectedClass(e.target.value)}>
            <option value="">All Classes</option>
            {classes.data && classes.data.classes.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
          <a className="btn" href={`${API_BASE}/export/at-risk.csv${selectedClass ? `?classId=${encodeURIComponent(selectedClass)}` : ""}`}>Export At-Risk CSV</a>
        </div>
      </div>
      <div className="container">
        <div className="row">
          <KPI label="Overall Attendance" value={overall.data ? overall.data.attendance.attendance_rate : 0} suffix="%" />
          <KPI label="Overall Average Score" value={overall.data ? overall.data.overall_average : 0} />
          <div className="card chart">
            <div className="label">Attendance Trend (last 30 days)</div>
            <canvas ref={trendCanvas} height="120"></canvas>
          </div>
          <div className="card chart">
            <div className="label">Average Score by Subject</div>
            <canvas ref={barCanvas} height="120"></canvas>
          </div>
          <div className="card table">
            <div className="label">At-Risk Students</div>
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Class</th>
                  <th>Attendance %</th>
                  <th>Average Score</th>
                  <th>Reasons</th>
                </tr>
              </thead>
              <tbody>
                {atRisk.data && atRisk.data.at_risk.length ? atRisk.data.at_risk.map(r => (
                  <tr key={r.student_id}>
                    <td>{r.name}</td>
                    <td>{r.class}</td>
                    <td>{r.attendance_rate}</td>
                    <td>{r.average_score}</td>
                    <td>{r.reasons.map((x,i)=>(<span key={i} className="badge">{x}</span>))}</td>
                  </tr>
                )) : <tr><td colSpan="5">No at-risk students</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
        <div className="footer">Latest term: <span className="link">{(classes.data && classes.data.latest_term) || "-"}</span></div>
      </div>
    </div>
  );
}

function App(){
  return <Dashboard/>;
}

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(<App/>);
