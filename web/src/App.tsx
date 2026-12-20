import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  BadgeCheck,
  BarChart3,
  Check,
  ChevronDown,
  CircleDollarSign,
  ClipboardCopy,
  CloudCog,
  Code2,
  Database,
  Download,
  Gauge,
  LockKeyhole,
  Menu,
  Server,
  ShieldCheck,
  Terminal,
  TriangleAlert,
  TrendingUp,
  X,
  Zap,
} from "lucide-react";
import {
  Area,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import reportJson from "./data/demo_full_report.json";

type Finding = {
  resource_id: string;
  resource_type: string;
  category: string;
  severity: string;
  estimated_monthly_savings_usd: number;
  reason: string;
};

type Recommendation = {
  resource_id: string;
  current_type: string;
  recommended_type: string;
  avg_cpu_pct: number;
  peak_cpu_pct: number;
  monthly_savings_usd: number;
  confidence: string;
};

type ForecastPoint = {
  day: number;
  predicted_daily_usd: number;
  lower_bound_usd: number;
  upper_bound_usd: number;
};

type Anomaly = {
  day_index: number;
  date_label: string;
  actual_usd: number;
  expected_usd: number;
  z_score: number;
  severity: string;
};

type SpotScore = {
  resource_id: string;
  instance_type: string;
  interruption_rate_pct: number;
  risk_score: number;
  spot_eligible: boolean;
  estimated_spot_savings_pct: number;
  recommendation: string;
};

type Report = {
  audit: {
    provider: string;
    region: string;
    generated_at: string;
    findings: Finding[];
    total_monthly_waste_usd: number;
    projected_annual_waste_usd: number;
    breakdown_by_category: Record<string, number>;
    breakdown_by_severity: Record<string, number>;
  };
  intelligence: {
    right_sizing: Recommendation[];
    forecast: {
      horizon_days: number;
      historical_avg_daily_usd: number;
      slope_usd_per_day: number;
      projected_30d_total_usd: number;
      points: ForecastPoint[];
    };
    anomalies: Anomaly[];
    spot_risk: SpotScore[];
    total_additional_monthly_savings_usd: number;
  };
};

type ViewKey = "overview" | "audit" | "forecast" | "spot";
type QuickstartTab = "Docker" | "CLI" | "Read-only IAM";

const report = reportJson as Report;
const money = (value: number, digits = 2) =>
  `$${value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
const shortMoney = (value: number) =>
  `$${value.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

const navItems: { key: ViewKey; label: string; icon: typeof BarChart3; target: string }[] = [
  { key: "overview", label: "Overview", icon: BarChart3, target: "overview" },
  { key: "audit", label: "Waste Audit", icon: Database, target: "waste-audit" },
  { key: "forecast", label: "Forecast & Anomalies", icon: TrendingUp, target: "forecast" },
  { key: "spot", label: "Spot Risk", icon: Gauge, target: "spot-risk" },
];

const quickstartSnippets: Record<QuickstartTab, string> = {
  Docker: "docker run --rm quenvir:0.1.0 full-report --provider aws --region us-east-1 --mock",
  CLI: "pip install -e .\nquenvir full-report --provider aws --region us-east-1 --mock --markdown report.md",
  "Read-only IAM": JSON.stringify({
    Version: "2012-10-17",
    Statement: [{
      Effect: "Allow",
      Action: [
        "ec2:DescribeVolumes",
        "ec2:DescribeInstances",
        "ec2:DescribeAddresses",
        "cloudwatch:GetMetricStatistics",
        "ce:GetCostAndUsage",
      ],
      Resource: "*",
    }],
  }, null, 2),
};

function CountUp({ value, kind = "money", suffix = "" }: { value: number; kind?: "money" | "integer"; suffix?: string }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const duration = 900;
    const start = performance.now();
    let frame = 0;
    const animate = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - progress) ** 4;
      setShown(value * eased);
      if (progress < 1) frame = requestAnimationFrame(animate);
    };
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  const formatted = kind === "money" ? money(shown) : Math.round(shown).toLocaleString("en-US");
  return <>{formatted}{suffix}</>;
}

function buildChartRows(data: Report) {
  const historyLength = 30;
  const { historical_avg_daily_usd: average, slope_usd_per_day: slope } = data.intelligence.forecast;
  const spikes = new Map(data.intelligence.anomalies.map((item) => [item.day_index, item]));
  const history = Array.from({ length: historyLength }, (_, index) => {
    const linear = average + slope * (index - (historyLength - 1) / 2);
    const anomaly = spikes.get(index);
    const spend = anomaly?.actual_usd ?? Math.max(0, linear + Math.sin(index * 1.7) * 3.4);
    return {
      label: index === historyLength - 1 ? "Today" : `-${historyLength - 1 - index}d`,
      spend,
      trend: linear,
      spike: anomaly ? spend : undefined,
      bandBase: undefined,
      bandWidth: undefined,
    };
  });
  const forecast = data.intelligence.forecast.points.map((point) => ({
    label: `+${point.day}d`,
    spend: undefined,
    trend: point.predicted_daily_usd,
    spike: undefined,
    bandBase: point.lower_bound_usd,
    bandWidth: Math.max(0, point.upper_bound_usd - point.lower_bound_usd),
  }));
  return [...history, ...forecast];
}

function App() {
  const [activeView, setActiveView] = useState<ViewKey>("overview");
  const [modalOpen, setModalOpen] = useState(false);
  const [quickstartTab, setQuickstartTab] = useState<QuickstartTab>("Docker");
  const [copied, setCopied] = useState(false);
  const [eligibleOnly, setEligibleOnly] = useState(false);
  const [selectedWaste, setSelectedWaste] = useState<string | null>(null);
  const chartRows = useMemo(() => buildChartRows(report), []);

  const monthlySavings = report.audit.total_monthly_waste_usd + report.intelligence.total_additional_monthly_savings_usd;
  const annualSavings = monthlySavings * 12;
  const activeFindings = report.audit.findings.length + report.intelligence.right_sizing.length + report.intelligence.anomalies.length;
  const eligibleCount = report.intelligence.spot_risk.filter((item) => item.spot_eligible).length;
  const spotPercent = report.intelligence.spot_risk.length
    ? Math.round((eligibleCount / report.intelligence.spot_risk.length) * 100)
    : 0;
  const wasteSegments = [
    { key: "unattached_ebs", label: "Unattached EBS", value: report.audit.breakdown_by_category.unattached_ebs ?? 0, color: "#8b78ff" },
    { key: "idle_ec2", label: "Idle EC2", value: report.audit.breakdown_by_category.idle_ec2 ?? 0, color: "#50d7be" },
    { key: "unassociated_eip", label: "Unassociated EIP", value: report.audit.breakdown_by_category.unassociated_eip ?? 0, color: "#f4b768" },
    { key: "right_sizing", label: "Right-sizing", value: report.intelligence.total_additional_monthly_savings_usd, color: "#5e9eff" },
  ];
  const selectedSegment = wasteSegments.find((item) => item.key === selectedWaste);
  const filteredSpot = report.intelligence.spot_risk.filter((item) => !eligibleOnly || item.spot_eligible);

  useEffect(() => {
    if (!modalOpen) return;
    const onKeyDown = (event: KeyboardEvent) => event.key === "Escape" && setModalOpen(false);
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [modalOpen]);

  const goTo = (key: ViewKey, target: string) => {
    setActiveView(key);
    document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const copySnippet = async () => {
    try {
      await navigator.clipboard.writeText(quickstartSnippets[quickstartTab]);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };

  const downloadSample = () => {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "quenvir-full-report-demo.json";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="app-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <header className="topbar glass-panel">
        <a className="brand" href="#overview" onClick={() => goTo("overview", "overview")} aria-label="Quenvir overview">
          <span className="brand-mark"><CloudCog size={19} strokeWidth={1.8} /></span>
          <span className="brand-word">quenvir<span className="brand-period">.</span></span>
        </a>
        <div className="status-pill"><span className="status-dot" /> IN-VPC <b>•</b> READ-ONLY</div>
        <nav className="main-nav" aria-label="Dashboard views">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.key} className={`nav-item ${activeView === item.key ? "active" : ""}`} onClick={() => goTo(item.key, item.target)}>
                <Icon size={15} /> <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="header-actions">
          <button className="icon-button sample-download" title="Download the sample report JSON" onClick={downloadSample}><Download size={16} /></button>
          <button className="primary-button run-demo" onClick={() => setModalOpen(true)}><Code2 size={16} /> <span>Run Demo CLI</span><ArrowRight size={15} /></button>
          <button className="icon-button mobile-menu" aria-label="Open quickstart" onClick={() => setModalOpen(true)}><Menu size={18} /></button>
        </div>
      </header>

      <main className="dashboard-content">
        <section id="overview" className="hero-section anchor-section">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-line" /> AWS COST INTELLIGENCE <span className="demo-label">LOCAL DEMO DATA</span></div>
            <h1>Know where your<br /><em>cloud spend</em> goes.</h1>
            <p className="hero-subtitle">Read-only cost intelligence, running beside your workloads. Find waste, right-size safely, and forecast what’s next.</p>
            <div className="hero-meta">
              <span><ShieldCheck size={14} /> No mutation permissions</span>
              <span><Activity size={14} /> {report.audit.region} · Updated just now</span>
            </div>
          </div>
          <div className="hero-side glass-panel">
            <div className="side-glow" />
            <div className="side-label"><span className="pulse-indicator" /> EXECUTIVE SIGNAL</div>
            <p className="side-copy">Identified <strong>{money(monthlySavings)}</strong> in potential monthly savings across <strong>{activeFindings} actionable signals</strong>.</p>
            <button className="text-link" onClick={() => goTo("audit", "waste-audit")}>Inspect findings <ArrowRight size={15} /></button>
            <div className="side-orbit orbit-one" /><div className="side-orbit orbit-two" />
          </div>
        </section>

        <section className="kpi-grid" aria-label="Executive key metrics">
          <KpiCard icon={<CircleDollarSign size={17} />} label="PROJECTED MONTHLY SAVINGS" value={<CountUp value={monthlySavings} />} note="Waste + right-sizing" tone="violet" />
          <KpiCard icon={<TrendingUp size={17} />} label="PROJECTED ANNUAL SAVINGS" value={<CountUp value={annualSavings} />} note="At current run rate" tone="mint" />
          <KpiCard icon={<TriangleAlert size={17} />} label="ACTIVE FINDINGS" value={<CountUp value={activeFindings} kind="integer" />} note={`${report.audit.findings.length} audit · ${report.intelligence.anomalies.length} spikes`} tone="amber" />
          <KpiCard icon={<BarChart3 size={17} />} label="FORECASTED 30-DAY SPEND" value={<CountUp value={report.intelligence.forecast.projected_30d_total_usd} />} note="OLS · 95% prediction band" tone="blue" />
          <KpiCard icon={<Zap size={17} />} label="SPOT-ELIGIBLE WORKLOADS" value={<CountUp value={spotPercent} kind="integer" suffix="%" />} note={`${eligibleCount} of ${report.intelligence.spot_risk.length} workloads`} tone="gold" />
        </section>

        <div className="trust-strip glass-panel">
          <div className="trust-icon"><LockKeyhole size={16} /></div>
          <div><strong>Zero vendor data plane</strong><span>Inventory and billing are processed by your deployment.</span></div>
          <div className="trust-divider" />
          <div className="trust-icon green"><BadgeCheck size={17} /></div>
          <div><strong>Read-only IAM</strong><span>Describe + Get actions. No resource mutations.</span></div>
          <div className="trust-spacer" />
          <span className="trust-tag security-tag">ZERO VENDOR EGRESS</span>
          <span className="trust-tag">READ-ONLY IAM</span>
          <span className="trust-tag region-tag">AWS · {report.audit.region}</span>
        </div>

        <section id="forecast" className="section-block anchor-section">
          <SectionHeading eyebrow="SPEND TRAJECTORY" title="Forecast & anomalies" detail="Daily actuals, fitted trend, and the 95% projection band." action={<span className="section-chip"><span className="chip-dot" /> 30 DAY MODEL</span>} />
          <div className="glass-panel chart-card">
            <div className="chart-heading">
              <div><span className="micro-label">PROJECTED CLOUD SPEND</span><h3>{money(report.intelligence.forecast.projected_30d_total_usd)} <small>next 30 days</small></h3></div>
              <div className="chart-legend"><span><i className="legend-line mint-line" /> Historical spend</span><span><i className="legend-line blue-line" /> OLS trend</span><span><i className="legend-band" /> 95% band</span><span><i className="legend-spike" /> Anomaly</span></div>
            </div>
            <div className="chart-wrap">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartRows} margin={{ top: 8, right: 14, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="forecastBand" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#738dff" stopOpacity={0.20} />
                      <stop offset="100%" stopColor="#738dff" stopOpacity={0.02} />
                    </linearGradient>
                    <linearGradient id="spendFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#55d7bd" stopOpacity={0.19} />
                      <stop offset="100%" stopColor="#55d7bd" stopOpacity={0.005} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#ffffff0c" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: "#758091", fontSize: 10 }} tickLine={false} axisLine={false} interval={5} />
                  <YAxis tickFormatter={(value: number) => shortMoney(value)} tick={{ fill: "#758091", fontSize: 10 }} tickLine={false} axisLine={false} width={52} />
                  <Tooltip contentStyle={{ background: "#111822", border: "1px solid #ffffff20", borderRadius: 12, color: "#f3f6fb", fontSize: 12 }} formatter={(value) => money(Number(value))} labelStyle={{ color: "#9aa6b7" }} />
                  <ReferenceLine x="Today" stroke="#ffffff38" strokeDasharray="4 5" label={{ value: "NOW", fill: "#7e8b9d", fontSize: 9, position: "insideTopRight" }} />
                  <Area dataKey="bandBase" stackId="confidence" stroke="none" fill="transparent" fillOpacity={0} isAnimationActive={false} />
                  <Area dataKey="bandWidth" name="95% confidence band" stackId="confidence" stroke="none" fill="url(#forecastBand)" isAnimationActive={false} />
                  <Area dataKey="spend" name="Historical spend" type="monotone" stroke="#55d7bd" strokeWidth={2.2} fill="url(#spendFill)" connectNulls={false} dot={false} activeDot={{ r: 4, fill: "#55d7bd", stroke: "#08110f", strokeWidth: 2 }} />
                  <Line dataKey="trend" name="OLS trend" type="monotone" stroke="#8095ff" strokeWidth={2} strokeDasharray="5 5" dot={false} connectNulls />
                  <Line dataKey="spike" name="Detected anomaly" type="linear" stroke="transparent" dot={{ r: 5, fill: "#ff8c79", stroke: "#251414", strokeWidth: 2 }} activeDot={{ r: 7, fill: "#ff8c79", stroke: "white", strokeWidth: 2 }} connectNulls={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="chart-footer"><span><span className="footer-dot" /> Spend trend <b>+{money(report.intelligence.forecast.slope_usd_per_day)}/day</b></span><span><TriangleAlert size={13} /> {report.intelligence.anomalies.length} spend spikes flagged</span><span className="mono subtle">MODEL: OLS · 1.96σ</span></div>
            <p className="chart-source-note">Historical line is reconstructed for the static demo; anomaly values and OLS forecast points are read from the report JSON.</p>
          </div>
          <div className="anomaly-row">
            {report.intelligence.anomalies.map((anomaly) => <div className="anomaly-card glass-panel" key={anomaly.day_index}>
              <div className="anomaly-icon"><TriangleAlert size={16} /></div>
              <div className="anomaly-main"><span className="micro-label">{anomaly.date_label.toUpperCase()} · {anomaly.severity.toUpperCase()} SPIKE</span><strong>{money(anomaly.actual_usd)} <small>vs {money(anomaly.expected_usd)} expected</small></strong></div>
              <div className="z-score mono">{anomaly.z_score.toFixed(2)}<small> Z</small></div>
            </div>)}
          </div>
        </section>

        <section id="waste-audit" className="section-block anchor-section">
          <SectionHeading eyebrow="WHERE MONEY LEAKS" title="Waste audit" detail="Resource-level signals with estimated monthly impact." action={<span className="section-chip">{report.audit.findings.length} RESOURCES</span>} />
          <div className="insight-grid">
            <div className="glass-panel breakdown-card">
              <div className="card-topline"><div><span className="micro-label">SAVINGS BY SOURCE</span><h3>Waste breakdown</h3></div><button className="quiet-select" onClick={() => setSelectedWaste(null)}>Monthly <ChevronDown size={13} /></button></div>
              <div className="donut-layout">
                <div className="donut-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={wasteSegments} dataKey="value" nameKey="label" innerRadius={67} outerRadius={91} paddingAngle={4} stroke="none" onClick={(slice) => { const key = String(slice.key ?? ""); setSelectedWaste(key === selectedWaste ? null : key); }}>
                        {wasteSegments.map((slice) => <Cell key={slice.key} fill={slice.color} />)}
                      </Pie>
                      <Tooltip formatter={(value) => money(Number(value))} contentStyle={{ background: "#111822", border: "1px solid #ffffff20", borderRadius: 10, color: "#fff" }} />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="donut-center"><span>{selectedSegment ? "SELECTED" : "TOTAL"}</span><strong>{money(selectedSegment?.value ?? monthlySavings, 0)}</strong><small>{selectedSegment?.label ?? "monthly"}</small></div>
                </div>
                <div className="donut-legend">
                  {wasteSegments.map((slice) => <button className={`legend-row ${selectedWaste === slice.key ? "selected" : ""}`} key={slice.key} onClick={() => setSelectedWaste(selectedWaste === slice.key ? null : slice.key)}><span className="legend-swatch" style={{ background: slice.color }} /><span>{slice.label}</span><b>{money(slice.value)}</b></button>)}
                  <div className="legend-total"><span>Combined estimate</span><strong>{money(monthlySavings)}<small> / mo</small></strong></div>
                </div>
              </div>
              <div className="breakdown-note"><ArrowDownRight size={14} /> Click a segment to isolate its contribution.</div>
            </div>
            <div className="glass-panel finding-card">
              <div className="card-topline"><div><span className="micro-label">RESOURCE FINDINGS</span><h3>Action queue</h3></div><span className="queue-status"><span /> OPEN</span></div>
              <div className="finding-list">
                {report.audit.findings.map((finding) => <div className="finding-row" key={finding.resource_id}>
                  <div className={`finding-mark mark-${finding.severity}`}><Server size={15} /></div>
                  <div className="finding-detail"><strong>{finding.category.replaceAll("_", " ")}</strong><span className="mono">{finding.resource_id}</span></div>
                  <span className={`severity-pill ${finding.severity}`}>{finding.severity}</span>
                  <b className="finding-money mono">{money(finding.estimated_monthly_savings_usd)}<small> /mo</small></b>
                </div>)}
              </div>
              <div className="card-bottom-note"><ShieldCheck size={14} /> Findings are recommendations only. Quenvir never changes resources.</div>
            </div>
          </div>
        </section>

        <section className="section-block">
          <SectionHeading eyebrow="SAFE CAPACITY RIGHT-SIZING" title="Right-size with headroom" detail="Recommendations include a 1.3× CPU safety factor before sizing down." action={<span className="section-chip mint-chip"><span className="chip-dot" /> {report.intelligence.right_sizing.length} CANDIDATES</span>} />
          <div className="glass-panel table-card">
            <div className="table-scroll"><table className="recommendation-table">
              <thead><tr><th>RESOURCE</th><th>CURRENT → RECOMMENDED</th><th>AVG CPU</th><th>PEAK CPU</th><th>CONFIDENCE</th><th className="align-right">MONTHLY SAVE</th></tr></thead>
              <tbody>{report.intelligence.right_sizing.map((item) => <tr key={item.resource_id}>
                <td><span className="resource-name mono">{item.resource_id}</span><small>EC2 · {item.current_type}</small></td>
                <td><span className="instance-transition"><span>{item.current_type}</span><ArrowRight size={14} /><b>{item.recommended_type}</b></span></td>
                <td><CpuMeter value={item.avg_cpu_pct} /></td>
                <td><CpuMeter value={item.peak_cpu_pct} peak /></td>
                <td><span className={`confidence-pill ${item.confidence}`}>{item.confidence}</span></td>
                <td className="align-right mono save-cell">{money(item.monthly_savings_usd)}<small> /mo</small></td>
              </tr>)}</tbody>
            </table></div>
            <div className="table-foot"><span><LockKeyhole size={13} /> No resizing is performed.</span><span className="mono">CPU LOOKBACK · 14 DAYS</span></div>
          </div>
        </section>

        <section id="spot-risk" className="section-block anchor-section">
          <SectionHeading eyebrow="INTERRUPTION-AWARE COMPUTE" title="Spot risk matrix" detail="Eligibility is a signal; workload owners decide whether to move." action={<label className="filter-toggle"><input type="checkbox" checked={eligibleOnly} onChange={(event) => setEligibleOnly(event.target.checked)} /><span className="toggle-track" /><span>Eligible only</span></label>} />
          <div className="spot-summary glass-panel">
            <div className="spot-summary-icon"><Zap size={18} /></div>
            <div><span className="micro-label">ELIGIBLE WORKLOAD POOL</span><strong>{eligibleCount}<small> / {report.intelligence.spot_risk.length} workloads</small></strong></div>
            <div className="spot-summary-meter"><span style={{ width: `${spotPercent}%` }} /></div>
            <div className="spot-summary-rate"><b>{spotPercent}%</b><span>eligible</span></div>
            <span className="spot-savings-tag">~65% off On-Demand</span>
          </div>
          <div className="spot-grid">
            {filteredSpot.map((item) => {
              const stateful = item.recommendation.toLowerCase().includes("stateful workload");
              return <article className={`glass-panel spot-card ${item.spot_eligible ? "spot-good" : "spot-hold"}`} key={item.resource_id}>
                <div className="spot-card-head"><div className="spot-resource-icon"><Server size={16} /></div><span className={`eligibility-pill ${item.spot_eligible ? "eligible" : "not-eligible"}`}>{item.spot_eligible ? <Check size={12} /> : <LockKeyhole size={12} />}{item.spot_eligible ? "ELIGIBLE" : "ON-DEMAND"}</span></div>
                <span className="mono spot-id">{item.resource_id}</span>
                <div className="spot-instance">{item.instance_type}<span className={`workload-pill ${stateful ? "stateful" : "stateless"}`}>{stateful ? "STATEFUL" : "STATELESS"}</span></div>
                <div className="spot-metrics"><div><span>INTERRUPTION</span><b>{item.interruption_rate_pct.toFixed(1)}%</b></div><div><span>RISK SCORE</span><b className={item.risk_score > 45 ? "risk-high" : "risk-low"}>{item.risk_score.toFixed(1)}<small> /100</small></b></div></div>
                <div className="risk-gauge"><span style={{ width: `${item.risk_score}%` }} className={item.risk_score > 45 ? "high" : "low"} /></div>
                <div className="spot-card-foot"><span>Est. savings</span><strong>{item.spot_eligible ? `~${item.estimated_spot_savings_pct}%` : "—"}</strong></div>
              </article>;
            })}
          </div>
          <div className="spot-disclaimer"><BadgeCheck size={14} /> Spot signals use interruption history and resilience metadata. They do not migrate workloads.</div>
        </section>

        <section className="quickstart-section glass-panel">
          <div className="quickstart-copy"><div className="quickstart-icon"><Terminal size={18} /></div><span className="micro-label">YOUR VPC. YOUR ROLE. YOUR DATA.</span><h2>Run Quenvir<br />where it matters.</h2><p>Start with sample data, then attach a read-only AWS role and run the same report inside your VPC.</p><button className="primary-button" onClick={() => setModalOpen(true)}>Open quickstart <ArrowRight size={15} /></button></div>
          <div className="quickstart-terminal">
            <div className="terminal-tabs">{(["Docker", "CLI", "Read-only IAM"] as QuickstartTab[]).map((tab) => <button className={quickstartTab === tab ? "selected" : ""} key={tab} onClick={() => { setQuickstartTab(tab); setCopied(false); }}>{tab}</button>)}</div>
            <div className="terminal-window"><div className="terminal-dots"><i /><i /><i /><span>quenvir / quickstart</span></div><pre>{quickstartSnippets[quickstartTab]}</pre><button className="copy-button" onClick={copySnippet}>{copied ? <Check size={14} /> : <ClipboardCopy size={14} />}{copied ? "Copied" : "Copy"}</button></div>
            <div className="quickstart-foot"><span><LockKeyhole size={13} /> IAM is read-only</span><span><CloudCog size={13} /> Self-hosted</span><span><ArrowRight size={13} /> Mock mode needs no credentials</span></div>
          </div>
        </section>

        <footer className="page-footer"><div className="brand footer-brand"><span className="brand-mark"><CloudCog size={17} /></span><span className="brand-word">quenvir<span className="brand-period">.</span></span></div><span>Cloud cost intelligence, inside your VPC.</span><span className="footer-build mono">DEMO REPORT · {report.audit.region}</span></footer>
      </main>

      {modalOpen && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setModalOpen(false)}>
        <section className="demo-modal glass-panel" role="dialog" aria-modal="true" aria-labelledby="modal-title">
          <div className="modal-head"><div className="modal-icon"><Terminal size={19} /></div><button className="icon-button" onClick={() => setModalOpen(false)} aria-label="Close"><X size={18} /></button></div>
          <span className="micro-label">OPERATOR QUICKSTART</span><h2 id="modal-title">Run the demo.<br /><em>Keep control.</em></h2>
          <p className="modal-copy">Start locally with mock data or run Quenvir in your VPC under a read-only IAM role.</p>
          <div className="terminal-tabs modal-tabs">{(["Docker", "CLI", "Read-only IAM"] as QuickstartTab[]).map((tab) => <button className={quickstartTab === tab ? "selected" : ""} key={tab} onClick={() => { setQuickstartTab(tab); setCopied(false); }}>{tab}</button>)}</div>
          <div className="modal-snippet"><pre>{quickstartSnippets[quickstartTab]}</pre><button className="copy-button" onClick={copySnippet}>{copied ? <Check size={14} /> : <ClipboardCopy size={14} />}{copied ? "Copied" : "Copy"}</button></div>
          <div className="modal-proof"><span><ShieldCheck size={14} /> Read-only calls</span><span><LockKeyhole size={14} /> No vendor data plane</span></div>
        </section>
      </div>}
    </div>
  );
}

function KpiCard({ icon, label, value, note, tone }: { icon: ReactNode; label: string; value: ReactNode; note: string; tone: string }) {
  return <article className={`glass-panel kpi-card tone-${tone}`}><div className="kpi-top"><span className="kpi-icon">{icon}</span><span className="kpi-change"><ArrowDownRight size={12} /> IDENTIFIED</span></div><span className="kpi-label">{label}</span><strong className="kpi-value mono">{value}</strong><span className="kpi-note">{note}</span><div className="kpi-edge" /></article>;
}

function SectionHeading({ eyebrow, title, detail, action }: { eyebrow: string; title: string; detail: string; action?: ReactNode }) {
  return <div className="section-heading"><div><span className="eyebrow section-eyebrow">{eyebrow}</span><h2>{title}</h2><p>{detail}</p></div>{action}</div>;
}

function CpuMeter({ value, peak = false }: { value: number; peak?: boolean }) {
  return <div className="cpu-meter"><div className="cpu-track"><span className={peak ? "peak-fill" : "avg-fill"} style={{ width: `${Math.min(100, value)}%` }} /></div><b className="mono">{value.toFixed(0)}%</b></div>;
}

export default App;
