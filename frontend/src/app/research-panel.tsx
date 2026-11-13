
"use client";

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";

import {
  Bot,
  Send,
  Sparkles,
  FileText,
  ChevronDown,
  ExternalLink,
  AlertTriangle,
  Loader2,
  MessageSquare,
  Trash2,
} from "lucide-react";

import ReactMarkdown from "react-markdown";

// ----------------------------------------------------
// Types
// ----------------------------------------------------

type Ticker =
  | "AAPL"
  | "MSFT"
  | "AMZN"
  | "GOOGL"
  | "NVDA";

type ResearchSource = {
  citationId: number;
  ticker: Ticker;
  filingType: string;
  accessionNumber: string;
  sectionId: string;
  sectionTitle: string;
  chunkIndex: number;
  startChar: number;
  endChar: number;
  similarity: number;
  excerpt: string;
  validationStatus: string;
};

type ResearchResponse = {
  status: string;
  ticker: Ticker;
  question: string;
  answer: string;
  sourceCount: number;
  sources: ResearchSource[];
  requiresReview: boolean;
};

type ResearchTurn = {
  id: number;
  ticker: Ticker;
  question: string;
  status: "loading" | "success" | "error";
  response?: ResearchResponse;
  error?: string;
};

// ----------------------------------------------------
// Configuration
// ----------------------------------------------------

const API_BASE_URL =
  process.env.NEXT_PUBLIC_MARKETSIGNAL_API_URL ||
  "http://127.0.0.1:8000";

const companies: {
  ticker: Ticker;
  name: string;
  cik: string;
}[] = [
  {
    ticker: "AAPL",
    name: "Apple",
    cik: "320193",
  },
  {
    ticker: "MSFT",
    name: "Microsoft",
    cik: "789019",
  },
  {
    ticker: "AMZN",
    name: "Amazon",
    cik: "1018724",
  },
  {
    ticker: "GOOGL",
    name: "Alphabet",
    cik: "1652044",
  },
  {
    ticker: "NVDA",
    name: "NVIDIA",
    cik: "1045810",
  },
];

const exampleQuestions = [
  "What are the company's major supply chain risks?",
  "What are the biggest risks to the company's business?",
  "What factors affected the company's financial performance?",
  "What competitive challenges does the company face?",
];

// ----------------------------------------------------
// Helpers
// ----------------------------------------------------

function getCompanyName(ticker: Ticker) {
  return (
    companies.find((company) => company.ticker === ticker)
      ?.name || ticker
  );
}

function getSecFilingUrl(source: ResearchSource) {
  const company = companies.find(
    (item) => item.ticker === source.ticker
  );

  if (!company) {
    return null;
  }

  const accession = source.accessionNumber;

  // Validate standard SEC accession format.
  if (!/^\d{10}-\d{2}-\d{6}$/.test(accession)) {
    return null;
  }

  const accessionWithoutHyphens =
    accession.replace(/-/g, "");

  return (
    `https://www.sec.gov/Archives/edgar/data/` +
    `${company.cik}/${accessionWithoutHyphens}/` +
    `${accession}-index.htm`
  );
}

function getAccessionYear(accession: string) {
  const match = accession.match(
    /^\d{10}-(\d{2})-\d{6}$/
  );

  if (!match) {
    return null;
  }

  return 2000 + Number(match[1]);
}

// ----------------------------------------------------
// Expandable SEC source card
// ----------------------------------------------------

function SourceCard({
  source,
}: {
  source: ResearchSource;
}) {
  const filingUrl = getSecFilingUrl(source);

  const accessionYear = getAccessionYear(
    source.accessionNumber
  );

  const needsReview =
    source.validationStatus === "needs_review";

  const sectionLabel =
    source.sectionId === "item_1a"
      ? "Item 1A"
      : source.sectionId === "item_7"
      ? "Item 7"
      : source.sectionId;

  return (
    <details className="group rounded-xl border border-white/10 bg-[#0c1321]">
      <summary className="flex cursor-pointer list-none items-start justify-between gap-3 p-4 [&::-webkit-details-marker]:hidden">
        <div className="flex min-w-0 items-start gap-3">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-500/10 text-blue-400">
            <FileText size={17} />
          </div>

          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-100">
                [{source.citationId}] {source.ticker}{" "}
                {source.filingType}
              </span>

              {accessionYear && (
                <span className="rounded-md bg-white/5 px-2 py-0.5 text-xs text-slate-400">
                  Filed {accessionYear}
                </span>
              )}
            </div>

            <p className="mt-1 text-xs text-slate-400">
              {sectionLabel} · {source.sectionTitle}
            </p>

            <p className="mt-2 break-all text-[11px] text-slate-500">
              Accession: {source.accessionNumber}
            </p>
          </div>
        </div>

        <ChevronDown
          size={17}
          className="mt-1 shrink-0 text-slate-500 transition-transform group-open:rotate-180"
        />
      </summary>

      <div className="space-y-4 border-t border-white/10 p-4">
        {/* Source metadata */}

        <div className="flex flex-wrap gap-2 text-xs">
          <span className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-slate-300">
            Similarity: {source.similarity.toFixed(4)}
          </span>

          <span className="rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-slate-300">
            Chunk: {source.chunkIndex}
          </span>

          <span
            className={`rounded-lg px-3 py-1.5 ${
              needsReview
                ? "border border-amber-500/20 bg-amber-500/10 text-amber-300"
                : "border border-white/10 bg-white/5 text-slate-300"
            }`}
          >
            {needsReview
              ? "Needs review"
              : source.validationStatus}
          </span>
        </div>

        {/* Retrieved SEC text */}

        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Retrieved Filing Passage
          </h4>

          <div className="max-h-64 overflow-y-auto whitespace-pre-wrap rounded-xl border border-white/5 bg-[#090e19] p-4 text-sm leading-7 text-slate-300">
            {source.excerpt}
          </div>
        </div>

        {needsReview && (
          <p className="text-xs leading-5 text-amber-300/80">
            This passage was automatically extracted.
            Formatting errors or incomplete text may
            remain. Consult the original filing for
            verification.
          </p>
        )}

        {/* Original SEC filing */}

        {filingUrl && (
          <a
            href={filingUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 rounded-lg border border-blue-500/20 bg-blue-500/10 px-3 py-2 text-xs font-medium text-blue-300 transition hover:bg-blue-500/20"
          >
            View original SEC filing
            <ExternalLink size={13} />
          </a>
        )}
      </div>
    </details>
  );
}

// ----------------------------------------------------
// AI answer component
// ----------------------------------------------------

function ResearchAnswer({
  response,
}: {
  response: ResearchResponse;
}) {
  return (
    <div className="space-y-5">
      {/* Answer metadata */}

      <div className="flex flex-wrap items-center gap-2">
        <div className="inline-flex items-center gap-2 rounded-lg bg-violet-500/10 px-3 py-1.5 text-xs text-violet-300">
          <Sparkles size={13} />
          Snowflake Cortex
        </div>

        <div className="rounded-lg bg-white/5 px-3 py-1.5 text-xs text-slate-400">
          {response.sourceCount} retrieved passages
        </div>
      </div>

      {/* Markdown answer */}

      <div className="text-sm leading-7 text-slate-200 [&_p]:mb-4 [&_p:last-child]:mb-0 [&_ol]:my-3 [&_ol]:list-decimal [&_ol]:space-y-3 [&_ol]:pl-6 [&_ul]:my-3 [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-6 [&_strong]:font-semibold [&_strong]:text-white [&_h1]:mb-3 [&_h1]:text-lg [&_h1]:font-semibold [&_h2]:mb-3 [&_h2]:text-lg [&_h2]:font-semibold [&_h3]:mb-2 [&_h3]:font-semibold">
        <ReactMarkdown
          components={{
            // Do not turn AI-generated URLs into links.
            // Original SEC links are provided separately.
            a: ({ children }) => (
              <span className="text-blue-300">
                {children}
              </span>
            ),
            img: () => null,
          }}
        >
          {response.answer}
        </ReactMarkdown>
      </div>

      {/* Extraction warning */}

      {response.requiresReview && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
          <AlertTriangle
            size={18}
            className="mt-0.5 shrink-0 text-amber-400"
          />

          <div>
            <p className="text-sm font-medium text-amber-300">
              Source text requires review
            </p>

            <p className="mt-1 text-xs leading-6 text-amber-200/70">
              Some retrieved filing passages have not
              been fully validated. Review the original
              SEC documents before relying on this
              answer.
            </p>
          </div>
        </div>
      )}

      {/* Evidence cards */}

      {response.sources.length > 0 && (
        <div className="space-y-3">
          <div>
            <h3 className="text-sm font-semibold">
              Retrieved SEC Sources
            </h3>

            <p className="mt-1 text-xs text-slate-500">
              Expand a source to inspect its original
              passage and filing metadata.
            </p>
          </div>

          {response.sources.map((source) => (
            <SourceCard
              key={source.citationId}
              source={source}
            />
          ))}
        </div>
      )}

      <p className="text-[11px] leading-5 text-slate-500">
        AI-generated research based on retrieved SEC
        filing text. Source references do not guarantee
        that every statement is accurate.
      </p>
    </div>
  );
}

// ----------------------------------------------------
// Main SEC Research Panel
// ----------------------------------------------------

export default function ResearchPanel() {
  const [ticker, setTicker] =
    useState<Ticker>("AAPL");

  const [question, setQuestion] = useState("");

  const [turns, setTurns] =
    useState<ResearchTurn[]>([]);

  const [isLoading, setIsLoading] =
    useState(false);

  const requestRef =
    useRef<AbortController | null>(null);

  const nextTurnId = useRef(1);

  const chatEndRef =
    useRef<HTMLDivElement | null>(null);

  // Cancel an outstanding browser request if the user
  // leaves the research page.

  useEffect(() => {
    return () => {
      requestRef.current?.abort();
    };
  }, []);

  // Scroll to the newest response.

  useEffect(() => {
    if (turns.length > 0) {
      chatEndRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "end",
      });
    }
  }, [turns]);

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (
      trimmedQuestion.length < 3 ||
      trimmedQuestion.length > 1000 ||
      requestRef.current
    ) {
      return;
    }

    const controller = new AbortController();

    requestRef.current = controller;

    const turnId = nextTurnId.current++;

    const selectedTicker = ticker;

    const newTurn: ResearchTurn = {
      id: turnId,
      ticker: selectedTicker,
      question: trimmedQuestion,
      status: "loading",
    };

    setTurns((current) => [...current, newTurn]);

    setIsLoading(true);

    setQuestion("");

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/research/ask`,
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            question: trimmedQuestion,
            ticker: selectedTicker,
            top_k: 3,
          }),

          signal: controller.signal,
        }
      );

      if (!response.ok) {
        throw new Error(
          `Research API returned HTTP ${response.status}.`
        );
      }

      const data: ResearchResponse =
        await response.json();

      if (
        data.status !== "success" ||
        data.ticker !== selectedTicker ||
        typeof data.answer !== "string" ||
        !Array.isArray(data.sources) ||
        data.sourceCount !== data.sources.length
      ) {
        throw new Error(
          "The research API returned an invalid response."
        );
      }

      if (!controller.signal.aborted) {
        setTurns((current) =>
          current.map((turn) =>
            turn.id === turnId
              ? {
                  ...turn,
                  status: "success",
                  response: data,
                }
              : turn
          )
        );
      }
    } catch (error) {
      if (controller.signal.aborted) {
        return;
      }

      const message =
        error instanceof Error
          ? error.message
          : "Unable to generate a research answer.";

      setTurns((current) =>
        current.map((turn) =>
          turn.id === turnId
            ? {
                ...turn,
                status: "error",
                error: message,
              }
            : turn
        )
      );
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;

        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }
  }

  function clearConversation() {
    if (!isLoading) {
      setTurns([]);
      setQuestion("");
    }
  }

  return (
    <div className="space-y-6">
      {/* ============================================ */}
      {/* Research hero                                */}
      {/* ============================================ */}

      <div className="relative overflow-hidden rounded-2xl border border-violet-400/15 bg-gradient-to-r from-[#191d43] via-[#18243c] to-[#14283c] p-6 md:p-8">
        <div className="relative z-10">
          <div className="mb-5 inline-flex rounded-xl bg-violet-400/15 p-3 text-violet-300">
            <Bot size={28} />
          </div>

          <h2 className="text-2xl font-semibold tracking-tight md:text-3xl">
            SEC AI Research
          </h2>

          <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-300">
            Ask questions about company risks, business
            performance, and management disclosures.
            MarketSignal retrieves relevant SEC filing
            passages and generates answers using
            Snowflake Cortex.
          </p>

          <div className="mt-5 flex flex-wrap gap-2">
            <span className="rounded-lg border border-violet-400/20 bg-violet-400/10 px-3 py-1.5 text-xs text-violet-300">
              Semantic Search
            </span>

            <span className="rounded-lg border border-blue-400/20 bg-blue-400/10 px-3 py-1.5 text-xs text-blue-300">
              SEC Citations
            </span>

            <span className="rounded-lg border border-emerald-400/20 bg-emerald-400/10 px-3 py-1.5 text-xs text-emerald-300">
              Cortex AI
            </span>
          </div>
        </div>

        <div className="pointer-events-none absolute -right-16 -top-20 h-72 w-72 rounded-full bg-violet-500/10 blur-3xl" />
      </div>

      {/* ============================================ */}
      {/* Research workspace                           */}
      {/* ============================================ */}

      <div className="overflow-hidden rounded-2xl border border-white/10 bg-[#111827]">
        {/* Workspace header */}

        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 p-5 md:p-6">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white">
              <Bot size={23} />
            </div>

            <div>
              <h3 className="font-semibold">
                MarketSignal AI
              </h3>

              <p className="mt-0.5 text-xs text-slate-500">
                SEC Filing Research Assistant
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Company selector */}

            <select
              value={ticker}
              onChange={(event) =>
                setTicker(event.target.value as Ticker)
              }
              disabled={isLoading}
              aria-label="Select research company"
              className="rounded-xl border border-white/10 bg-[#0c1321] px-3 py-2.5 text-sm text-slate-200 outline-none focus:border-blue-500 disabled:opacity-50"
            >
              {companies.map((company) => (
                <option
                  key={company.ticker}
                  value={company.ticker}
                >
                  {company.ticker} · {company.name}
                </option>
              ))}
            </select>

            {/* Clear chat */}

            <button
              type="button"
              onClick={clearConversation}
              disabled={isLoading || turns.length === 0}
              title="Clear research conversation"
              aria-label="Clear research conversation"
              className="rounded-xl border border-white/10 p-2.5 text-slate-400 transition hover:bg-white/5 hover:text-white disabled:cursor-not-allowed disabled:opacity-30"
            >
              <Trash2 size={17} />
            </button>
          </div>
        </div>

        {/* ========================================== */}
        {/* Empty conversation state                   */}
        {/* ========================================== */}

        {turns.length === 0 && (
          <div className="px-5 py-10 md:px-8 md:py-14">
            <div className="mx-auto max-w-xl text-center">
              <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-violet-500/10 text-violet-400">
                <MessageSquare size={30} />
              </div>

              <h3 className="text-xl font-semibold">
                What would you like to research?
              </h3>

              <p className="mt-3 text-sm leading-6 text-slate-400">
                You are currently researching{" "}
                <span className="font-medium text-slate-200">
                  {getCompanyName(ticker)}
                </span>
                . Ask a question or choose an example
                below.
              </p>
            </div>

            <div className="mx-auto mt-8 grid max-w-3xl gap-3 md:grid-cols-2">
              {exampleQuestions.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => setQuestion(example)}
                  className="flex items-start gap-3 rounded-xl border border-white/10 bg-[#0c1321] p-4 text-left text-sm leading-6 text-slate-300 transition hover:border-blue-500/40 hover:bg-blue-500/5"
                >
                  <Sparkles
                    size={16}
                    className="mt-1 shrink-0 text-blue-400"
                  />

                  {example}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* ========================================== */}
        {/* Conversation                               */}
        {/* ========================================== */}

        {turns.length > 0 && (
          <div className="space-y-8 p-5 md:p-7">
            {turns.map((turn) => (
              <div
                key={turn.id}
                className="space-y-5"
              >
                {/* User question */}

                <div className="flex justify-end">
                  <div className="max-w-[90%] rounded-2xl rounded-tr-sm border border-blue-500/20 bg-blue-500/10 p-4 md:max-w-[80%]">
                    <div className="mb-2 flex items-center justify-between gap-3">
                      <span className="text-xs font-medium text-blue-300">
                        You
                      </span>

                      <span className="rounded-md bg-blue-500/15 px-2 py-0.5 text-[10px] text-blue-300">
                        {turn.ticker}
                      </span>
                    </div>

                    <p className="whitespace-pre-wrap text-sm leading-6 text-slate-100">
                      {turn.question}
                    </p>
                  </div>
                </div>

                {/* AI response */}

                <div className="flex items-start gap-3 md:gap-4">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-violet-500/15 text-violet-400">
                    <Bot size={19} />
                  </div>

                  <div className="min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-white/10 bg-[#0c1321] p-4 md:p-5">
                    <div className="mb-4 flex items-center justify-between gap-2">
                      <h4 className="text-sm font-semibold">
                        MarketSignal AI
                      </h4>

                      <span className="text-xs text-slate-500">
                        {turn.ticker}
                      </span>
                    </div>

                    {/* Loading response */}

                    {turn.status === "loading" && (
                      <div
                        className="flex items-start gap-3 py-3"
                        role="status"
                        aria-live="polite"
                      >
                        <Loader2
                          size={19}
                          className="mt-0.5 animate-spin text-violet-400"
                        />

                        <div>
                          <p className="text-sm text-slate-300">
                            Researching SEC filings...
                          </p>

                          <p className="mt-2 text-xs leading-5 text-slate-500">
                            Retrieving relevant passages
                            and generating an answer
                            with Snowflake Cortex.
                          </p>
                        </div>
                      </div>
                    )}

                    {/* Successful response */}

                    {turn.status === "success" &&
                      turn.response && (
                        <ResearchAnswer
                          response={turn.response}
                        />
                      )}

                    {/* Failed response */}

                    {turn.status === "error" && (
                      <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-4">
                        <div className="flex items-start gap-2">
                          <AlertTriangle
                            size={17}
                            className="mt-0.5 shrink-0 text-rose-400"
                          />

                          <div>
                            <p className="text-sm font-medium text-rose-300">
                              Research request failed
                            </p>

                            <p className="mt-2 text-xs leading-5 text-slate-400">
                              {turn.error}
                            </p>

                            <p className="mt-2 text-xs leading-5 text-slate-500">
                              Check that FastAPI is
                              running and Snowflake
                              Cortex is accessible.
                            </p>

                            <button
                              type="button"
                              disabled={isLoading}
                              onClick={() => {
                                setTicker(turn.ticker);
                                setQuestion(
                                  turn.question
                                );
                              }}
                              className="mt-3 rounded-lg border border-white/10 px-3 py-2 text-xs text-slate-300 hover:bg-white/5 disabled:opacity-50"
                            >
                              Retry Question
                            </button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}

            <div ref={chatEndRef} />
          </div>
        )}

        {/* ========================================== */}
        {/* Question input                             */}
        {/* ========================================== */}

        <div className="border-t border-white/10 bg-[#0c1321] p-5 md:p-6">
          <form
            onSubmit={handleSubmit}
            className="space-y-3"
          >
            <div className="rounded-xl border border-white/10 bg-[#090e19] p-3 transition focus-within:border-blue-500/60">
              <textarea
                value={question}
                onChange={(event) =>
                  setQuestion(event.target.value)
                }
                placeholder={`Ask a question about ${getCompanyName(
                  ticker
                )}'s SEC filings...`}
                disabled={isLoading}
                maxLength={1000}
                rows={3}
                aria-label="Research question"
                className="w-full resize-none bg-transparent px-2 py-2 text-sm leading-6 text-slate-200 outline-none placeholder:text-slate-600 disabled:opacity-50"
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    !event.shiftKey &&
                    !event.nativeEvent.isComposing
                  ) {
                    event.preventDefault();

                    event.currentTarget.form
                      ?.requestSubmit();
                  }
                }}
              />

              <div className="flex items-center justify-between gap-3 border-t border-white/5 pt-3">
                <div className="flex items-center gap-2 px-2 text-xs text-slate-500">
                  <FileText size={13} />

                  SEC 10-K · {ticker}
                </div>

                <button
                  type="submit"
                  disabled={
                    isLoading ||
                    question.trim().length < 3
                  }
                  className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-500"
                >
                  {isLoading ? (
                    <>
                      <Loader2
                        size={16}
                        className="animate-spin"
                      />

                      Researching
                    </>
                  ) : (
                    <>
                      <Send size={15} />

                      Ask AI
                    </>
                  )}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
              <span>
                Enter to send · Shift + Enter for a
                new line
              </span>

              <span>
                {question.length}/1000 characters
              </span>
            </div>
          </form>
        </div>
      </div>

      {/* ============================================ */}
      {/* Research limitations                         */}
      {/* ============================================ */}

      <div className="flex items-start gap-3 rounded-xl border border-white/10 bg-[#111827] p-4">
        <FileText
          size={17}
          className="mt-0.5 shrink-0 text-blue-400"
        />

        <div>
          <p className="text-sm font-medium">
            About the research data
          </p>

          <p className="mt-2 text-xs leading-6 text-slate-400">
            MarketSignal currently searches indexed
            Risk Factors (Item 1A) and Management&apos;s
            Discussion and Analysis (Item 7) sections
            from selected SEC 10-K filings. Filing
            coverage may differ from the financial
            dashboard&apos;s latest reporting periods.
            Each question is researched independently
            using the selected company.
          </p>

          <p className="mt-2 text-xs leading-6 text-slate-500">
            Answers are AI-generated and should be
            checked against their cited SEC sources.
            MarketSignal does not provide investment
            advice.
          </p>
        </div>
      </div>
    </div>
  );
}
