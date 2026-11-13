
"use client";

import { useEffect, useState } from "react";

export type Ticker =
  | "AAPL"
  | "MSFT"
  | "AMZN"
  | "GOOGL"
  | "NVDA";

export type FinancialRecord = {
  year: number;
  periodEnd: string;
  revenue: number;
  netIncome: number;
  margin: number | null;
  revenueAccession: string;
  netIncomeAccession: string;
};

export type Company = {
  ticker: Ticker;
  name: string;
  color: string;
  records: FinancialRecord[];
};

type ApiRecord = FinancialRecord & {
  ticker: Ticker;
  companyName: string;
};

type ApiResponse = {
  status: string;
  source: string;
  currency: string;
  unit: string;
  recordCount: number;
  records: ApiRecord[];
};

// Display metadata only. Financial values come from Snowflake.

const companyMetadata: Omit<Company, "records">[] = [
  {
    ticker: "AAPL",
    name: "Apple",
    color: "#60a5fa",
  },
  {
    ticker: "MSFT",
    name: "Microsoft",
    color: "#a78bfa",
  },
  {
    ticker: "AMZN",
    name: "Amazon",
    color: "#fbbf24",
  },
  {
    ticker: "GOOGL",
    name: "Alphabet",
    color: "#34d399",
  },
  {
    ticker: "NVDA",
    name: "NVIDIA",
    color: "#fb7185",
  },
];

const API_BASE_URL =
  process.env.NEXT_PUBLIC_MARKETSIGNAL_API_URL ||
  "http://127.0.0.1:8000";

export function useFinancials() {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadFinancials() {
      try {
        const response = await fetch(
          `${API_BASE_URL}/api/financial/annual`,
          {
            cache: "no-store",
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(
            `Financial API returned HTTP ${response.status}`
          );
        }

        const data: ApiResponse = await response.json();

        if (
          data.status !== "success" ||
          !Array.isArray(data.records) ||
          data.records.length === 0 ||
          data.recordCount !== data.records.length
        ) {
          throw new Error(
            "The financial API returned invalid or empty data."
          );
        }

        const invalidRecord = data.records.some(
          (record) =>
            !companyMetadata.some(
              (company) => company.ticker === record.ticker
            ) ||
            !Number.isInteger(record.year) ||
            typeof record.periodEnd !== "string" ||
            !Number.isFinite(record.revenue) ||
            !Number.isFinite(record.netIncome) ||
            (record.margin !== null &&
              !Number.isFinite(record.margin))
        );

        if (invalidRecord) {
          throw new Error(
            "The financial API returned an invalid record."
          );
        }

        const groupedCompanies: Company[] = companyMetadata
          .map((company) => ({
            ...company,
            records: data.records
              .filter(
                (record) => record.ticker === company.ticker
              )
              .sort((a, b) =>
                a.periodEnd.localeCompare(b.periodEnd)
              ),
          }))
          .filter((company) => company.records.length > 0);

        if (!controller.signal.aborted) {
          setCompanies(groupedCompanies);
          setLoading(false);
        }
      } catch (err) {
        if (controller.signal.aborted) return;

        setError(
          err instanceof Error
            ? err.message
            : "Unable to load financial data."
        );

        setLoading(false);
      }
    }

    loadFinancials();

    return () => controller.abort();
  }, []);

  return {
    companies,
    loading,
    error,
  };
}
