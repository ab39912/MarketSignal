
"use client";

import { useState, type ReactNode, type ComponentType } from "react";

import ResearchPanel from "./research-panel";

import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Bot,
  Check,
  CheckCircle2,
  Database,
  FileText,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  useFinancials,
  type Ticker,
  type FinancialRecord,
  type Company,
} from "./financials";

// ----------------------------------------------------
// Types and configuration
// ----------------------------------------------------

type Metric = "revenue" | "netIncome" | "margin";

type Page =
  | "overview"
  | "analytics"
  | "research"
  | "sources";

const metricLabels: Record<Metric, string> = {
  revenue: "Annual Revenue",
  netIncome: "Annual Net Income",
  margin: "Net Profit Margin",
};

const navigation = [
  {
    id: "overview" as const,
    label: "Overview",
    icon: LayoutDashboard,
  },
  {
    id: "analytics" as const,
    label: "Financial Analytics",
    icon: BarChart3,
  },
  {
    id: "research" as const,
    label: "SEC AI Research",
    icon: Bot,
  },
  {
    id: "sources" as const,
    label: "Data Sources",
    icon: Database,
  },
];

// ----------------------------------------------------
// Financial utility functions
// ----------------------------------------------------

function metricValue(
  record: FinancialRecord,
  metric: Metric
): number | null {
  if (metric === "revenue") {
    return record.revenue;
  }

  if (metric === "netIncome") {
    return record.netIncome;
  }

  return record.margin;
}

function formatValue(
  value: number | null,
  metric: Metric
) {
  if (value === null) {
    return "N/A";
  }

  if (metric === "margin") {
    return `${value.toFixed(2)}%`;
  }

  return `$${value.toFixed(2)}B`;
}

function latestRecord(company: Company) {
  return company.records[company.records.length - 1];
}

function calculateChange(
  latest: FinancialRecord,
  previous: FinancialRecord | undefined,
  metric: Metric
): number | null {
  if (!previous) {
    return null;
  }

  // Avoid calculating annual growth across missing years.
  if (latest.year - previous.year !== 1) {
    return null;
  }

  const currentValue = metricValue(latest, metric);
  const previousValue = metricValue(previous, metric);

  if (currentValue === null || previousValue === null) {
    return null;
  }

  // Margin changes are measured in percentage points.
  if (metric === "margin") {
    return currentValue - previousValue;
  }

  // Avoid misleading growth rates from zero or negative bases.
  if (previousValue <= 0) {
    return null;
  }

  return (
    ((currentValue - previousValue) / previousValue) * 100
  );
}

// ----------------------------------------------------
// Reusable UI components
// ----------------------------------------------------

function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={
        "rounded-2xl border border-white/10 bg-[#111827] " +
        className
      }
    >
      {children}
    </div>
  );
}

function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
}: {
  title: string;
  value: string;
  subtitle: string;
  icon: ComponentType<{
    size?: number;
    className?: string;
  }>;
}) {
  return (
    <Panel className="p-5">
      <div className="mb-5 flex items-center justify-between">
        <span className="text-sm text-slate-400">
          {title}
        </span>

        <div className="rounded-xl bg-blue-400/10 p-2.5 text-blue-400">
          <Icon size={19} />
        </div>
      </div>

      <div className="text-3xl font-semibold tracking-tight">
        {value}
      </div>

      <div className="mt-2 text-xs text-slate-500">
        {subtitle}
      </div>
    </Panel>
  );
}

function LoadingScreen() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#090e19] p-6 text-slate-100">
      <div className="mb-5 h-12 w-12 animate-spin rounded-full border-4 border-blue-500/20 border-t-blue-500" />

      <h2 className="text-xl font-semibold">
        Loading MarketSignal
      </h2>

      <p className="mt-2 text-center text-sm text-slate-400">
        Retrieving financial data from Snowflake...
      </p>
    </div>
  );
}

function ErrorScreen({
  error,
}: {
  error: string;
}) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#090e19] p-6 text-slate-100">
      <div className="w-full max-w-md rounded-2xl border border-rose-500/20 bg-[#111827] p-8 text-center">
        <h2 className="text-xl font-semibold">
          Unable to load financial data
        </h2>

        <p className="mt-3 text-sm text-rose-300">
          {error}
        </p>

        <p className="mt-4 text-sm leading-6 text-slate-400">
          Make sure your FastAPI backend is running on
          port 8000 and can connect to Snowflake.
        </p>

        <button
          onClick={() => window.location.reload()}
          className="mt-6 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold transition hover:bg-blue-500"
        >
          Retry Connection
        </button>
      </div>
    </div>
  );
}

// ----------------------------------------------------
// Main MarketSignal application
// ----------------------------------------------------

export default function Home() {
  // Real financial data from FastAPI and Snowflake.
  const { companies, loading, error } = useFinancials();

  const [page, setPage] = useState<Page>("overview");

  const [metric, setMetric] =
    useState<Metric>("revenue");

  const [selectedTickers, setSelectedTickers] =
    useState<Ticker[]>(["AAPL", "MSFT"]);

  // --------------------------------------------------
  // Loading and error states
  // --------------------------------------------------

  if (loading) {
    return <LoadingScreen />;
  }

  if (error) {
    return <ErrorScreen error={error} />;
  }

  if (companies.length === 0) {
    return (
      <ErrorScreen error="No financial data is available." />
    );
  }

  // --------------------------------------------------
  // Company selection
  // --------------------------------------------------

  const availableTickers = companies.map(
    (company) => company.ticker
  );

  const validSelectedTickers = selectedTickers.filter(
    (ticker) => availableTickers.includes(ticker)
  );

  const activeTickers =
    validSelectedTickers.length > 0
      ? validSelectedTickers
      : [companies[0].ticker];

  const selectedCompanies = companies.filter(
    (company) => activeTickers.includes(company.ticker)
  );

  function toggleTicker(ticker: Ticker) {
    setSelectedTickers((current) => {
      const validCurrent = current.filter(
        (item) => availableTickers.includes(item)
      );

      const active =
        validCurrent.length > 0
          ? validCurrent
          : [companies[0].ticker];

      if (active.includes(ticker)) {
        // Always keep at least one company selected.
        if (active.length === 1) {
          return active;
        }

        return active.filter((item) => item !== ticker);
      }

      return [...active, ticker];
    });
  }

  // --------------------------------------------------
  // Dynamic chart data
  // --------------------------------------------------

  const years = Array.from(
    new Set(
      selectedCompanies.flatMap((company) =>
        company.records.map((record) => record.year)
      )
    )
  ).sort((a, b) => a - b);

  const chartData = years.map((year) => {
    const point: Record<
      string,
      number | string | null
    > = {
      year: String(year),
    };

    selectedCompanies.forEach((company) => {
      const record = company.records.find(
        (row) => row.year === year
      );

      const value = record
        ? metricValue(record, metric)
        : null;

      point[company.ticker] =
        value !== null
          ? Number(value.toFixed(2))
          : null;
    });

    return point;
  });

  const pageTitle =
    page === "overview"
      ? "Overview"
      : page === "analytics"
      ? "Financial Analytics"
      : page === "research"
      ? "SEC AI Research"
      : "Data Sources";

  // --------------------------------------------------
  // Main dashboard layout
  // --------------------------------------------------

  return (
    <div className="min-h-screen bg-[#090e19] text-slate-100">
      {/* ============================================ */}
      {/* Sidebar                                     */}
      {/* ============================================ */}

      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-white/10 bg-[#0c1321] lg:flex">
        <div className="flex items-center gap-3 px-6 py-7">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600">
            <Activity size={22} />
          </div>

          <div>
            <div className="text-lg font-bold tracking-tight">
              MarketSignal
            </div>

            <div className="text-[11px] text-slate-500">
              FINANCIAL INTELLIGENCE
            </div>
          </div>
        </div>

        <div className="px-4 pt-6">
          <div className="mb-3 px-3 text-[11px] font-semibold tracking-widest text-slate-500">
            WORKSPACE
          </div>

          <nav className="space-y-1">
            {navigation.map((item) => {
              const Icon = item.icon;
              const active = page === item.id;

              return (
                <button
                  key={item.id}
                  onClick={() => setPage(item.id)}
                  aria-current={
                    active ? "page" : undefined
                  }
                  className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition ${
                    active
                      ? "bg-blue-500/15 font-semibold text-blue-400"
                      : "text-slate-400 hover:bg-white/5 hover:text-white"
                  }`}
                >
                  <Icon size={18} />

                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="mt-auto p-4">
          <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
            <div className="flex items-center gap-2 text-sm font-medium text-emerald-400">
              <CheckCircle2 size={16} />

              Pipeline Verified
            </div>

            <p className="mt-2 text-xs leading-5 text-slate-400">
              Airflow: 4/4 tasks passed

              <br />

              dbt: 37/37 checks passed
            </p>

            <p className="mt-2 text-[10px] text-slate-500">
              Last verified pipeline results
            </p>
          </div>

          <p className="mt-4 px-2 text-xs text-slate-600">
            MarketSignal · Development Preview
          </p>
        </div>
      </aside>

      {/* ============================================ */}
      {/* Main content                                */}
      {/* ============================================ */}

      <div className="lg:pl-64">
        {/* Header */}

        <header className="border-b border-white/10 bg-[#0c1321]/80 px-5 py-5 md:px-8">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4">
            <div>
              <p className="text-xs text-slate-500">
                MARKET INTELLIGENCE / WORKSPACE
              </p>

              <h1 className="mt-1 text-xl font-semibold tracking-tight md:text-2xl">
                {pageTitle}
              </h1>
            </div>

            <div className="flex items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />

              Snowflake data loaded
            </div>
          </div>
        </header>

        {/* Mobile navigation */}

        <div className="flex gap-2 overflow-x-auto border-b border-white/10 px-4 py-3 lg:hidden">
          {navigation.map((item) => (
            <button
              key={item.id}
              onClick={() => setPage(item.id)}
              aria-current={
                page === item.id ? "page" : undefined
              }
              className={`shrink-0 rounded-lg px-3 py-2 text-xs ${
                page === item.id
                  ? "bg-blue-500/20 text-blue-300"
                  : "bg-white/5 text-slate-400"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <main className="mx-auto max-w-7xl space-y-7 p-5 md:p-8">
          {/* ======================================== */}
          {/* Overview and Financial Analytics         */}
          {/* ======================================== */}

          {(page === "overview" ||
            page === "analytics") && (
            <>
              {/* Hero section */}

              <div className="relative overflow-hidden rounded-2xl border border-blue-400/15 bg-gradient-to-r from-[#192c52] via-[#16233e] to-[#221a43] p-6 md:p-8">
                <div className="relative z-10">
                  <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-blue-300/20 bg-blue-300/10 px-3 py-1 text-xs text-blue-200">
                    <Sparkles size={13} />

                    SEC-powered analytics
                  </div>

                  <h2 className="max-w-xl text-2xl font-semibold tracking-tight md:text-3xl">
                    Financial intelligence, powered by
                    data.
                  </h2>

                  <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-300">
                    Explore annual revenue, profitability,
                    and growth across leading public
                    companies using MarketSignal&apos;s
                    SEC financial data, retrieved directly
                    from Snowflake.
                  </p>
                </div>

                <div className="pointer-events-none absolute -right-12 -top-16 h-64 w-64 rounded-full bg-violet-500/10 blur-3xl" />
              </div>

              {/* KPI cards */}

              <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
                <StatCard
                  title="Companies Tracked"
                  value={String(companies.length)}
                  subtitle="SEC Company Facts"
                  icon={BarChart3}
                />

                <StatCard
                  title="Financial Metrics"
                  value="3"
                  subtitle="Revenue · Net Income · Margin"
                  icon={Activity}
                />

                <StatCard
                  title="Filing Chunks"
                  value="308"
                  subtitle="Last verified SEC 10-K index"
                  icon={FileText}
                />

                <StatCard
                  title="Vector Embeddings"
                  value="308"
                  subtitle="Last verified Cortex index"
                  icon={Sparkles}
                />
              </div>

              {/* Financial performance chart */}

              <Panel className="p-5 md:p-7">
                <div className="mb-7 flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h3 className="text-lg font-semibold">
                      Financial Performance
                    </h3>

                    <p className="mt-1 text-sm text-slate-400">
                      Compare annual company financials
                    </p>
                  </div>

                  {/* Metric selection */}

                  <div className="flex flex-wrap gap-2">
                    {(
                      [
                        "revenue",
                        "netIncome",
                        "margin",
                      ] as Metric[]
                    ).map((option) => (
                      <button
                        key={option}
                        onClick={() => setMetric(option)}
                        aria-pressed={metric === option}
                        className={`rounded-lg border px-3 py-2 text-xs font-medium transition ${
                          metric === option
                            ? "border-blue-500 bg-blue-500/15 text-blue-300"
                            : "border-white/10 bg-white/5 text-slate-400 hover:text-white"
                        }`}
                      >
                        {metricLabels[option]}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Company selection */}

                <div className="mb-7 flex flex-wrap gap-2">
                  {companies.map((company) => {
                    const active = activeTickers.includes(
                      company.ticker
                    );

                    return (
                      <button
                        key={company.ticker}
                        onClick={() =>
                          toggleTicker(company.ticker)
                        }
                        aria-pressed={active}
                        className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs transition ${
                          active
                            ? "border-white/20 bg-white/10 text-white"
                            : "border-white/10 text-slate-500 hover:border-white/20"
                        }`}
                      >
                        <span
                          className="h-2.5 w-2.5 rounded-full"
                          style={{
                            backgroundColor: active
                              ? company.color
                              : "#475569",
                          }}
                        />

                        {company.ticker}

                        {active && <Check size={12} />}
                      </button>
                    );
                  })}
                </div>

                {/* Chart units */}

                <div className="mb-3 text-xs text-slate-500">
                  {metric === "margin"
                    ? "Net profit margin (%)"
                    : "USD billions"}
                </div>

                {/* Recharts line chart */}

                <div className="h-80 w-full min-w-0">
                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <LineChart
                      data={chartData}
                      margin={{
                        top: 10,
                        right: 15,
                        left: 0,
                        bottom: 10,
                      }}
                    >
                      <CartesianGrid
                        stroke="#253044"
                        strokeDasharray="3 5"
                        vertical={false}
                      />

                      <XAxis
                        dataKey="year"
                        tick={{
                          fill: "#94a3b8",
                          fontSize: 12,
                        }}
                        axisLine={false}
                        tickLine={false}
                      />

                      <YAxis
                        tick={{
                          fill: "#94a3b8",
                          fontSize: 12,
                        }}
                        axisLine={false}
                        tickLine={false}
                        width={55}
                        tickFormatter={(value) =>
                          metric === "margin"
                            ? `${value}%`
                            : `$${value}`
                        }
                      />

                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#141e30",
                          border: "1px solid #334155",
                          borderRadius: "12px",
                          color: "#f8fafc",
                        }}
                        labelStyle={{
                          color: "#cbd5e1",
                        }}
                        formatter={(value) => {
                          if (typeof value !== "number") {
                            return "N/A";
                          }

                          return formatValue(value, metric);
                        }}
                      />

                      <Legend
                        verticalAlign="bottom"
                        height={30}
                        wrapperStyle={{
                          fontSize: "12px",
                          paddingTop: "10px",
                        }}
                      />

                      {selectedCompanies.map((company) => (
                        <Line
                          key={company.ticker}
                          type="monotone"
                          dataKey={company.ticker}
                          name={company.ticker}
                          stroke={company.color}
                          strokeWidth={3}
                          dot={{ r: 4 }}
                          activeDot={{ r: 6 }}
                          connectNulls={false}
                        />
                      ))}
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                <p className="mt-5 text-xs leading-5 text-slate-500">
                  Reporting period-end years are shown on
                  the horizontal axis. Companies have
                  different fiscal year-end dates. Missing
                  reporting periods are not interpolated.
                </p>
              </Panel>

              {/* Financial comparison table */}

              <Panel className="overflow-hidden">
                <div className="border-b border-white/10 p-5 md:p-6">
                  <h3 className="text-lg font-semibold">
                    Latest Annual Snapshot
                  </h3>

                  <p className="mt-1 text-sm text-slate-400">
                    Financial values for the latest available
                    reporting period of each selected company
                  </p>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full min-w-[650px] text-left text-sm">
                    <thead className="bg-white/[0.03] text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-6 py-4">
                          Company
                        </th>

                        <th className="px-6 py-4">
                          Period End
                        </th>

                        <th className="px-6 py-4">
                          {metricLabels[metric]}
                        </th>

                        <th className="px-6 py-4">
                          Change vs. Prior Year
                        </th>
                      </tr>
                    </thead>

                    <tbody>
                      {selectedCompanies.map((company) => {
                        const latest =
                          latestRecord(company);

                        const previous =
                          company.records[
                            company.records.length - 2
                          ];

                        const currentValue = metricValue(
                          latest,
                          metric
                        );

                        const change = calculateChange(
                          latest,
                          previous,
                          metric
                        );

                        return (
                          <tr
                            key={company.ticker}
                            className="border-t border-white/5 hover:bg-white/[0.03]"
                          >
                            {/* Company */}

                            <td className="px-6 py-5">
                              <div className="flex items-center gap-3">
                                <span
                                  className="h-3 w-3 rounded-full"
                                  style={{
                                    background:
                                      company.color,
                                  }}
                                />

                                <div>
                                  <div className="font-semibold">
                                    {company.ticker}
                                  </div>

                                  <div className="text-xs text-slate-500">
                                    {company.name}
                                  </div>
                                </div>
                              </div>
                            </td>

                            {/* Reporting period */}

                            <td className="px-6 py-5 text-slate-400">
                              {latest.periodEnd}
                            </td>

                            {/* Financial value */}

                            <td className="px-6 py-5 font-semibold">
                              {formatValue(
                                currentValue,
                                metric
                              )}
                            </td>

                            {/* Year-over-year change */}

                            <td className="px-6 py-5">
                              {change === null ? (
                                <span className="text-slate-500">
                                  N/A
                                </span>
                              ) : (
                                <div
                                  className={`inline-flex items-center gap-1 ${
                                    change >= 0
                                      ? "text-emerald-400"
                                      : "text-rose-400"
                                  }`}
                                >
                                  {change >= 0 ? (
                                    <ArrowUpRight
                                      size={15}
                                    />
                                  ) : (
                                    <ArrowDownRight
                                      size={15}
                                    />
                                  )}

                                  {change >= 0 ? "+" : ""}

                                  {change.toFixed(2)}

                                  {metric === "margin"
                                    ? " pp"
                                    : "%"}
                                </div>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                <div className="border-t border-white/10 px-6 py-4 text-xs leading-5 text-slate-500">
                  Source: Snowflake GOLD financial models
                  derived from SEC Company Facts. Revenue
                  and net income growth use annual
                  percentage changes. Margin changes are
                  measured in percentage points.
                </div>
              </Panel>
            </>
          )}

          {/* ======================================== */}
          {/* SEC AI Research                          */}
          {/* ======================================== */}

          {page === "research" && <ResearchPanel />}

          {/* ======================================== */}
          {/* Data Sources                             */}
          {/* ======================================== */}

          {page === "sources" && (
            <>
              <div>
                <h2 className="text-2xl font-semibold">
                  Data Infrastructure
                </h2>

                <p className="mt-2 text-slate-400">
                  MarketSignal&apos;s data engineering and
                  AI infrastructure
                </p>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                {[
                  [
                    "SEC Company Facts",
                    "Financial reporting data",
                  ],
                  [
                    "AWS S3",
                    "Raw data storage",
                  ],
                  [
                    "Snowflake",
                    "Warehouse and Cortex AI",
                  ],
                  [
                    "dbt",
                    "Financial models and quality tests",
                  ],
                  [
                    "Apache Airflow",
                    "Scheduled orchestration",
                  ],
                  [
                    "Cortex Embeddings",
                    "Semantic filing retrieval",
                  ],
                  [
                    "FastAPI",
                    "Financial analytics and AI API",
                  ],
                  [
                    "Next.js",
                    "Interactive financial dashboard",
                  ],
                ].map(([name, description]) => (
                  <Panel
                    key={name}
                    className="p-5"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex items-start gap-3">
                        <Database
                          size={19}
                          className="mt-0.5 shrink-0 text-blue-400"
                        />

                        <div>
                          <h3 className="font-semibold">
                            {name}
                          </h3>

                          <p className="mt-1 text-sm text-slate-400">
                            {description}
                          </p>
                        </div>
                      </div>

                      <CheckCircle2
                        size={18}
                        className="shrink-0 text-emerald-400"
                      />
                    </div>
                  </Panel>
                ))}
              </div>

              {/* Backend status */}

              <Panel className="flex items-start gap-3 p-5">
                <ShieldCheck
                  size={22}
                  className="shrink-0 text-emerald-400"
                />

                <div>
                  <h3 className="font-semibold">
                    Connected Backend
                  </h3>

                  <p className="mt-2 text-sm leading-6 text-slate-400">
                    Financial analytics are retrieved
                    from Snowflake through the FastAPI
                    backend. The Airflow pipeline and
                    dbt models provide the underlying
                    financial data. SEC AI Research
                    integration is in progress.
                  </p>
                </div>
              </Panel>

              {/* Data pipeline */}

              <Panel className="p-6">
                <h3 className="mb-5 font-semibold">
                  Data Pipeline
                </h3>

                <div className="flex flex-wrap items-center gap-2 text-sm">
                  {[
                    "SEC API",
                    "AWS S3",
                    "Snowflake",
                    "dbt",
                    "FastAPI",
                    "Next.js",
                  ].map((name, index, items) => (
                    <div
                      key={name}
                      className="flex items-center gap-2"
                    >
                      <span className="rounded-lg border border-blue-500/20 bg-blue-500/10 px-3 py-2 text-blue-300">
                        {name}
                      </span>

                      {index < items.length - 1 && (
                        <span className="text-slate-500">
                          →
                        </span>
                      )}
                    </div>
                  ))}
                </div>

                <p className="mt-4 text-xs leading-5 text-slate-500">
                  Airflow orchestrates the SEC Company
                  Facts ingestion and dbt transformations.
                  FastAPI serves the resulting Snowflake
                  financial models to the Next.js
                  application.
                </p>
              </Panel>
            </>
          )}

          {/* ======================================== */}
          {/* Footer                                   */}
          {/* ======================================== */}

          <footer className="border-t border-white/10 pt-5 text-xs leading-5 text-slate-500">
            MarketSignal · SEC Financial Intelligence ·
            Development Preview

            <span className="mt-1 block">
              Financial figures are historical SEC-based
              observations retrieved from Snowflake.
              Data is not a live market feed or
              investment advice.
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}
