"use client";

import {
  useEffect,
  useEffectEvent,
  useMemo,
  useState,
  useTransition,
} from "react";

import {
  API_BASE_URL,
  bootstrapDemoEnvironment,
  createUser,
  followTrader,
  getEvents,
  getFollowing,
  getPositions,
  getTraders,
  getUser,
  scoreTrader,
  seedDemoEnvironment,
  simulateCopy,
  triggerDemoTrade,
  unfollowTrader,
  updateDemoPrice,
  updateUserSettings,
} from "@/lib/api";
import type {
  ActivityEvent,
  FollowingTrader,
  RiskMode,
  SimulationResponse,
  Trader,
  UpdateUserSettingsPayload,
  UserPosition,
  UserProfile,
} from "@/lib/types";

type NoticeTone = "error" | "info" | "success";

const defaultUserAddress = "0xcopy-demo-user";

function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(value);
}

function formatPercent(value: number) {
  return `${value.toFixed(2)}%`;
}

function formatTimestamp(value: string | null) {
  if (!value) {
    return "Just now";
  }

  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function normalizeAddress(value: string) {
  return value.trim();
}

function StatPill({
  label,
  value,
  accent = "default",
}: {
  label: string;
  value: string;
  accent?: "default" | "good" | "warn";
}) {
  const accentClass =
    accent === "good"
      ? "border-emerald-200/80 bg-emerald-100/80 text-emerald-900"
      : accent === "warn"
        ? "border-amber-200/80 bg-amber-100/80 text-amber-900"
        : "border-slate-200/80 bg-white/80 text-slate-700";

  return (
    <div
      className={`rounded-full border px-3 py-2 text-xs font-semibold uppercase tracking-[0.24em] ${accentClass}`}
    >
      <span className="mr-2 opacity-70">{label}</span>
      <span>{value}</span>
    </div>
  );
}

function SectionFrame({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-[2rem] border border-white/60 bg-white/70 p-6 shadow-[0_30px_80px_-48px_rgba(15,23,42,0.65)] backdrop-blur">
      <div className="mb-5 flex flex-col gap-2">
        <span className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-cyan-700">
          {eyebrow}
        </span>
        <h2 className="text-xl font-semibold tracking-tight text-slate-950">
          {title}
        </h2>
        <p className="max-w-2xl text-sm leading-6 text-slate-600">
          {description}
        </p>
      </div>
      {children}
    </section>
  );
}

export function CopyPilotDashboard() {
  const [traders, setTraders] = useState<Trader[]>([]);
  const [workspaceAddress, setWorkspaceAddress] = useState(defaultUserAddress);
  const [activeUserAddress, setActiveUserAddress] = useState(defaultUserAddress);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [following, setFollowing] = useState<FollowingTrader[]>([]);
  const [positions, setPositions] = useState<UserPosition[]>([]);
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  const [simulation, setSimulation] = useState<SimulationResponse | null>(null);
  const [notice, setNotice] = useState<{
    tone: NoticeTone;
    message: string;
  } | null>(null);
  const [isPending, startTransition] = useTransition();
  const [createUserForm, setCreateUserForm] = useState({
    address: defaultUserAddress,
    equity: "2500",
    riskMode: "balanced" as RiskMode,
  });
  const [simulationForm, setSimulationForm] = useState({
    followerEquity: "1000",
    whalePositionSize: "5000",
    whaleLeverage: "8",
    whaleEquity: "50000",
    allocationPct: "0.20",
    riskMode: "safe" as RiskMode,
  });
  const [followForm, setFollowForm] = useState({
    traderId: "",
    allocationPct: "0.15",
    maxLeverage: "3",
    maxPositionPct: "0.10",
    riskMode: "safe" as RiskMode,
  });
  const [demoSeedForm, setDemoSeedForm] = useState({
    userAddress: defaultUserAddress,
    createUser: true,
  });
  const [demoTradeForm, setDemoTradeForm] = useState({
    traderId: "",
    symbol: "BTC-PERP",
    side: "long" as "long" | "short",
    size: "12000",
    leverage: "8",
    entryPrice: "50000",
    traderEquity: "100000",
  });
  const [demoPriceForm, setDemoPriceForm] = useState({
    symbol: "BTC-PERP",
    currentPrice: "55000",
  });
  const [settingsForm, setSettingsForm] = useState({
    riskMode: "balanced" as RiskMode,
    maxLeverage: "5",
    maxPositionPct: "0.20",
    maxDailyLossPct: "0.05",
    autoTpSl: true,
  });

  const topTrader = traders[0] ?? null;

  const traderOptions = useMemo(
    () =>
      traders.map((trader) => ({
        label: `${trader.name} (${trader.score.toFixed(1)})`,
        value: String(trader.id),
      })),
    [traders],
  );

  async function refreshTraders() {
    const nextTraders = await getTraders();
    setTraders(nextTraders);
    const fallbackTraderId = nextTraders[0] ? String(nextTraders[0].id) : "";

    setFollowForm((current) => ({
      ...current,
      traderId:
        current.traderId &&
        nextTraders.some((trader) => String(trader.id) === current.traderId)
          ? current.traderId
          : fallbackTraderId,
    }));
    setDemoTradeForm((current) => ({
      ...current,
      traderId:
        current.traderId &&
        nextTraders.some((trader) => String(trader.id) === current.traderId)
          ? current.traderId
          : fallbackTraderId,
    }));
  }

  async function hydrateWorkspace(address: string) {
    const normalizedAddress = normalizeAddress(address);

    if (!normalizedAddress) {
      return;
    }

    const [nextUser, nextFollowing, nextPositions, nextEvents] = await Promise.all([
      getUser(normalizedAddress),
      getFollowing(normalizedAddress),
      getPositions(normalizedAddress),
      getEvents(normalizedAddress),
    ]);

    setUser(nextUser);
    setFollowing(nextFollowing);
    setPositions(nextPositions);
    setEvents(nextEvents);
    setActiveUserAddress(normalizedAddress);
    setWorkspaceAddress(normalizedAddress);
    setSettingsForm({
      riskMode: nextUser.risk_mode,
      maxLeverage: String(nextUser.max_leverage),
      maxPositionPct: String(nextUser.max_position_pct),
      maxDailyLossPct: String(nextUser.max_daily_loss_pct),
      autoTpSl: nextUser.auto_tp_sl,
    });
  }

  function setFeedback(tone: NoticeTone, message: string) {
    setNotice({ tone, message });
  }

  async function runSimulation() {
    const nextSimulation = await simulateCopy({
      follower_equity: Number(simulationForm.followerEquity),
      whale_position_size: Number(simulationForm.whalePositionSize),
      whale_leverage: Number(simulationForm.whaleLeverage),
      whale_equity: Number(simulationForm.whaleEquity),
      allocation_pct: Number(simulationForm.allocationPct),
      risk_mode: simulationForm.riskMode,
    });

    setSimulation(nextSimulation);
    setFeedback("success", "Risk simulation updated from the live backend.");
  }

  async function handleCreateUser() {
    const normalizedAddress = normalizeAddress(createUserForm.address);

    if (!normalizedAddress) {
      setFeedback("error", "Enter a wallet address before creating a workspace.");
      return;
    }

    await createUser({
      address: normalizedAddress,
      equity: Number(createUserForm.equity),
      risk_mode: createUserForm.riskMode,
    });

    await hydrateWorkspace(normalizedAddress);
    setFeedback("success", `Workspace ready for ${normalizedAddress}.`);
  }

  async function handleRefreshWorkspace() {
    const normalizedAddress = normalizeAddress(workspaceAddress);

    if (!normalizedAddress) {
      setFeedback("error", "Enter a wallet address to load the workspace.");
      return;
    }

    await hydrateWorkspace(normalizedAddress);
    setFeedback("info", `Refreshed workspace for ${normalizedAddress}.`);
  }

  async function handleUpdateSettings() {
    if (!activeUserAddress) {
      setFeedback("error", "Create or load a user workspace before updating settings.");
      return;
    }

    const payload: UpdateUserSettingsPayload = {
      risk_mode: settingsForm.riskMode,
      max_leverage: Number(settingsForm.maxLeverage),
      max_position_pct: Number(settingsForm.maxPositionPct),
      max_daily_loss_pct: Number(settingsForm.maxDailyLossPct),
      auto_tp_sl: settingsForm.autoTpSl,
    };

    await updateUserSettings(activeUserAddress, payload);
    await hydrateWorkspace(activeUserAddress);
    setFeedback("success", "Risk controls updated.");
  }

  async function handleFollowTrader() {
    const normalizedAddress = normalizeAddress(activeUserAddress || workspaceAddress);

    if (!normalizedAddress) {
      setFeedback("error", "Create or load a user workspace before following traders.");
      return;
    }

    if (!followForm.traderId) {
      setFeedback("error", "Choose a trader to follow.");
      return;
    }

    await followTrader({
      user_address: normalizedAddress,
      trader_id: Number(followForm.traderId),
      allocation_pct: Number(followForm.allocationPct),
      max_leverage: Number(followForm.maxLeverage),
      max_position_pct: Number(followForm.maxPositionPct),
      risk_mode: followForm.riskMode,
    });

    await hydrateWorkspace(normalizedAddress);
    setFeedback("success", "Follow settings saved and synced.");
  }

  async function handleUnfollowTrader(traderId: number) {
    if (!activeUserAddress) {
      setFeedback("error", "Load a user workspace before unfollowing.");
      return;
    }

    await unfollowTrader({
      user_address: activeUserAddress,
      trader_id: traderId,
    });

    await hydrateWorkspace(activeUserAddress);
    setFeedback("info", "Trader removed from your copied roster.");
  }

  async function handleScoreTrader(traderId: number) {
    await scoreTrader(traderId);
    await refreshTraders();
    setFeedback("success", "Trader score refreshed from the backend.");
  }

  async function handleSeedDemoEnvironment() {
    const normalizedAddress = normalizeAddress(
      demoSeedForm.userAddress || createUserForm.address || defaultUserAddress,
    );

    const result = await seedDemoEnvironment({
      user_address: normalizedAddress,
      create_user: demoSeedForm.createUser,
    });

    await refreshTraders();

    setCreateUserForm((current) => ({
      ...current,
      address: normalizedAddress,
    }));
    setWorkspaceAddress(normalizedAddress);
    setDemoSeedForm((current) => ({
      ...current,
      userAddress: normalizedAddress,
    }));

    if (result.user) {
      await hydrateWorkspace(result.user.address);
    }

    setFeedback(
      "success",
      "Demo traders are loaded. Follow one, then trigger a demo trade below.",
    );
  }

  async function handleBootstrapDemoWorkspace() {
    const normalizedAddress = normalizeAddress(
      demoSeedForm.userAddress || createUserForm.address || defaultUserAddress,
    );

    const result = await bootstrapDemoEnvironment({
      user_address: normalizedAddress,
      create_user: true,
      allocation_pct: Number(followForm.allocationPct),
      max_leverage: Number(followForm.maxLeverage),
      max_position_pct: Number(followForm.maxPositionPct),
      risk_mode: followForm.riskMode,
      create_trade: true,
    });

    await refreshTraders();

    setCreateUserForm((current) => ({
      ...current,
      address: normalizedAddress,
    }));
    setWorkspaceAddress(normalizedAddress);
    setDemoSeedForm((current) => ({
      ...current,
      userAddress: normalizedAddress,
      createUser: true,
    }));
    setFollowForm((current) => ({
      ...current,
      traderId: String(result.selected_trader.id),
    }));
    setDemoTradeForm((current) => ({
      ...current,
      traderId: String(result.selected_trader.id),
    }));

    await hydrateWorkspace(result.user.address);
    setFeedback(
      "success",
      "Instant demo workspace is ready with a live follow, copied position, and activity feed.",
    );
  }

  async function handleTriggerDemoTrade() {
    if (!demoTradeForm.traderId) {
      setFeedback("error", "Seed demo traders before triggering a demo trade.");
      return;
    }

    const result = await triggerDemoTrade({
      trader_id: Number(demoTradeForm.traderId),
      symbol: demoTradeForm.symbol,
      side: demoTradeForm.side,
      size: Number(demoTradeForm.size),
      leverage: Number(demoTradeForm.leverage),
      entry_price: Number(demoTradeForm.entryPrice),
      trader_equity: Number(demoTradeForm.traderEquity),
    });

    const copiedCount = result.result.results.filter(
      (entry) => entry.status === "copied",
    ).length;
    const normalizedAddress = normalizeAddress(activeUserAddress || workspaceAddress);

    if (normalizedAddress) {
      await hydrateWorkspace(normalizedAddress);
    }

    if (copiedCount === 0) {
      setFeedback(
        "info",
        "Demo trade ran, but no copied positions were created yet. Follow a trader first.",
      );
      return;
    }

    setFeedback(
      "success",
      `Demo trade processed and copied into ${copiedCount} follower workspace(s).`,
    );
  }

  async function handleUpdateDemoMarket() {
    const normalizedAddress = normalizeAddress(activeUserAddress || workspaceAddress);

    if (!normalizedAddress) {
      setFeedback("error", "Load a workspace before updating demo prices.");
      return;
    }

    const result = await updateDemoPrice({
      user_address: normalizedAddress,
      symbol: demoPriceForm.symbol || undefined,
      current_price: Number(demoPriceForm.currentPrice),
    });

    setPositions(result.positions);
    setEvents(result.events);

    const actionCount = result.updates.reduce(
      (count, update) => count + update.actions_taken.length,
      0,
    );

    setFeedback(
      actionCount > 0 ? "success" : "info",
      actionCount > 0
        ? "Market move applied and at least one position hit a TP/SL action."
        : "Market move applied. Positions and events refreshed.",
    );
  }

  const initializeDashboard = useEffectEvent(async () => {
    await refreshTraders();
    await runSimulation();

    try {
      await hydrateWorkspace(defaultUserAddress);
    } catch {
      setFeedback(
        "info",
        "No demo user found yet. Create one below to unlock the workspace.",
      );
    }
  });

  useEffect(() => {
    startTransition(() => {
      void initializeDashboard().catch((error: unknown) => {
        setFeedback(
          "error",
          error instanceof Error
            ? error.message
            : "Could not initialize the dashboard.",
        );
      });
    });
  }, []);

  const noticeClass =
    notice?.tone === "error"
      ? "border-rose-200 bg-rose-50 text-rose-900"
      : notice?.tone === "success"
        ? "border-emerald-200 bg-emerald-50 text-emerald-900"
        : "border-cyan-200 bg-cyan-50 text-cyan-900";

  return (
    <main className="relative min-h-screen overflow-hidden bg-[radial-gradient(circle_at_top_left,_rgba(34,211,238,0.18),_transparent_28%),radial-gradient(circle_at_top_right,_rgba(251,191,36,0.22),_transparent_24%),linear-gradient(180deg,_#f7fbff_0%,_#eaf2ff_44%,_#f9f5ea_100%)] px-4 py-8 text-slate-900 sm:px-6 lg:px-10">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-6">
        <section className="rounded-[2.5rem] border border-white/70 bg-slate-950 px-6 py-8 text-white shadow-[0_40px_120px_-48px_rgba(15,23,42,0.9)] sm:px-8">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-3xl">
              <span className="inline-flex rounded-full border border-cyan-400/40 bg-cyan-400/10 px-3 py-1 text-[0.7rem] font-semibold uppercase tracking-[0.28em] text-cyan-200">
                Pacifica Command Deck
              </span>
              <h1 className="mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">
                Copy traders with guardrails, not guesswork.
              </h1>
              <p className="mt-4 max-w-2xl text-base leading-7 text-slate-300">
                This frontend is now wired to the CopyPilot backend for trader
                discovery, risk simulation, user onboarding, follow controls,
                positions, and event activity.
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <StatPill label="API" value={API_BASE_URL} />
              <StatPill
                label="Top Score"
                value={topTrader ? topTrader.score.toFixed(1) : "--"}
                accent="good"
              />
              <StatPill
                label="Workspace"
                value={activeUserAddress || "Unloaded"}
                accent="warn"
              />
            </div>
          </div>
        </section>

        {notice ? (
          <div
            className={`rounded-2xl border px-4 py-3 text-sm font-medium shadow-sm ${noticeClass}`}
          >
            {notice.message}
          </div>
        ) : null}

        <SectionFrame
          eyebrow="Demo Lab"
          title="Seed the environment and drive live test flows"
          description="Use these controls to populate traders, create a demo workspace, trigger copied trades, and move market prices so positions and events update in real time."
        >
          <div className="mb-6 flex flex-col gap-4 rounded-[1.75rem] border border-cyan-200/70 bg-cyan-50/80 p-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-2xl">
              <h3 className="text-base font-semibold text-slate-950">
                Need the fastest test path?
              </h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Launch an instant demo workspace to seed traders, create the
                workspace, follow the strongest ranked trader, and open a copied
                BTC-PERP position in one step.
              </p>
            </div>
            <button
              className="rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
              onClick={() =>
                startTransition(() => {
                  void handleBootstrapDemoWorkspace().catch((error: unknown) => {
                    setFeedback(
                      "error",
                      error instanceof Error
                        ? error.message
                        : "Could not launch the instant demo workspace.",
                    );
                  });
                })
              }
              type="button"
            >
              Launch instant demo
            </button>
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <div className="rounded-[1.5rem] border border-slate-200 bg-slate-50/80 p-4">
              <h3 className="text-base font-semibold text-slate-950">
                1. Seed demo data
              </h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Load three ranked traders plus an optional workspace so the
                dashboard is immediately testable.
              </p>
              <div className="mt-4 space-y-3">
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Demo workspace address
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setDemoSeedForm((current) => ({
                        ...current,
                        userAddress: event.target.value,
                      }))
                    }
                    value={demoSeedForm.userAddress}
                  />
                </label>
                <label className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700">
                  <input
                    checked={demoSeedForm.createUser}
                    className="h-4 w-4 rounded border-slate-300"
                    onChange={(event) =>
                      setDemoSeedForm((current) => ({
                        ...current,
                        createUser: event.target.checked,
                      }))
                    }
                    type="checkbox"
                  />
                  Create or update the demo workspace
                </label>
                <button
                  className="w-full rounded-full bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400"
                  onClick={() =>
                    startTransition(() => {
                      void handleSeedDemoEnvironment().catch((error: unknown) => {
                        setFeedback(
                          "error",
                          error instanceof Error
                            ? error.message
                            : "Could not seed demo data.",
                        );
                      });
                    })
                  }
                  type="button"
                >
                  Seed demo environment
                </button>
              </div>
            </div>

            <div className="rounded-[1.5rem] border border-slate-200 bg-slate-50/80 p-4">
              <h3 className="text-base font-semibold text-slate-950">
                2. Trigger a copied trade
              </h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                After following a trader, run a demo trade to create copied
                positions and activity events.
              </p>
              <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-1">
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Trader
                  <select
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setDemoTradeForm((current) => ({
                        ...current,
                        traderId: event.target.value,
                      }))
                    }
                    value={demoTradeForm.traderId}
                  >
                    {traderOptions.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Symbol
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setDemoTradeForm((current) => ({
                        ...current,
                        symbol: event.target.value,
                      }))
                    }
                    value={demoTradeForm.symbol}
                  />
                </label>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Side
                    <select
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setDemoTradeForm((current) => ({
                          ...current,
                          side: event.target.value as "long" | "short",
                        }))
                      }
                      value={demoTradeForm.side}
                    >
                      <option value="long">Long</option>
                      <option value="short">Short</option>
                    </select>
                  </label>
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Leverage
                    <input
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setDemoTradeForm((current) => ({
                          ...current,
                          leverage: event.target.value,
                        }))
                      }
                      value={demoTradeForm.leverage}
                    />
                  </label>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Size
                    <input
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setDemoTradeForm((current) => ({
                          ...current,
                          size: event.target.value,
                        }))
                      }
                      value={demoTradeForm.size}
                    />
                  </label>
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Entry price
                    <input
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setDemoTradeForm((current) => ({
                          ...current,
                          entryPrice: event.target.value,
                        }))
                      }
                      value={demoTradeForm.entryPrice}
                    />
                  </label>
                </div>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Trader equity
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setDemoTradeForm((current) => ({
                        ...current,
                        traderEquity: event.target.value,
                      }))
                    }
                    value={demoTradeForm.traderEquity}
                  />
                </label>
                <button
                  className="w-full rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
                  onClick={() =>
                    startTransition(() => {
                      void handleTriggerDemoTrade().catch((error: unknown) => {
                        setFeedback(
                          "error",
                          error instanceof Error
                            ? error.message
                            : "Could not trigger demo trade.",
                        );
                      });
                    })
                  }
                  type="button"
                >
                  Trigger demo trade
                </button>
              </div>
            </div>

            <div className="rounded-[1.5rem] border border-slate-200 bg-slate-50/80 p-4">
              <h3 className="text-base font-semibold text-slate-950">
                3. Move the market
              </h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Push price up or down to test live PnL updates and TP/SL event
                handling on open positions.
              </p>
              <div className="mt-4 space-y-3">
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Symbol
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setDemoPriceForm((current) => ({
                        ...current,
                        symbol: event.target.value,
                      }))
                    }
                    value={demoPriceForm.symbol}
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Current market price
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setDemoPriceForm((current) => ({
                        ...current,
                        currentPrice: event.target.value,
                      }))
                    }
                    value={demoPriceForm.currentPrice}
                  />
                </label>
                <button
                  className="w-full rounded-full bg-amber-300 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-amber-200"
                  onClick={() =>
                    startTransition(() => {
                      void handleUpdateDemoMarket().catch((error: unknown) => {
                        setFeedback(
                          "error",
                          error instanceof Error
                            ? error.message
                            : "Could not update demo price.",
                        );
                      });
                    })
                  }
                  type="button"
                >
                  Apply market move
                </button>
              </div>
            </div>
          </div>
        </SectionFrame>

        <div className="grid gap-6 xl:grid-cols-[1.05fr_0.95fr]">
          <SectionFrame
            eyebrow="Traders"
            title="Leaderboard and score controls"
            description="Review the strongest accounts, re-score them from the backend, and pick one for the copy flow."
          >
            <div className="space-y-4">
              {traders.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-500">
                  No traders yet. Use the Demo Lab above to seed a full local
                  environment in one click.
                </div>
              ) : (
                traders.map((trader) => (
                  <article
                    key={trader.id}
                    className="rounded-[1.6rem] border border-slate-200/80 bg-slate-50/90 p-5"
                  >
                    <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                      <div>
                        <div className="flex items-center gap-3">
                          <h3 className="text-lg font-semibold text-slate-950">
                            {trader.name}
                          </h3>
                          <span className="rounded-full bg-cyan-100 px-2.5 py-1 text-xs font-semibold uppercase tracking-[0.24em] text-cyan-800">
                            {trader.trading_style}
                          </span>
                        </div>
                        <p className="mt-2 text-sm text-slate-500">
                          {trader.address}
                        </p>
                      </div>

                      <div className="grid gap-2 sm:grid-cols-2 lg:min-w-[280px]">
                        <StatPill label="Score" value={trader.score.toFixed(1)} />
                        <StatPill
                          label="Risk"
                          value={trader.risk_level}
                          accent={
                            trader.risk_level === "low"
                              ? "good"
                              : trader.risk_level === "high"
                                ? "warn"
                                : "default"
                          }
                        />
                        <StatPill
                          label="Win Rate"
                          value={formatPercent(trader.win_rate)}
                        />
                        <StatPill
                          label="PnL"
                          value={formatCurrency(trader.total_pnl)}
                        />
                      </div>
                    </div>

                    <div className="mt-4 flex flex-col gap-3 border-t border-slate-200 pt-4 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex flex-wrap gap-3 text-sm text-slate-600">
                        <span>{trader.total_trades} trades</span>
                        <span>{trader.avg_leverage.toFixed(1)}x avg leverage</span>
                        <span>{formatPercent(trader.max_drawdown)} max drawdown</span>
                      </div>
                      <div className="flex flex-wrap gap-3">
                        <button
                          className="rounded-full border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 transition hover:border-slate-950 hover:text-slate-950"
                          onClick={() =>
                            startTransition(() => {
                              void handleScoreTrader(trader.id).catch(
                                (error: unknown) => {
                                  setFeedback(
                                    "error",
                                    error instanceof Error
                                      ? error.message
                                      : "Could not score trader.",
                                  );
                                },
                              );
                            })
                          }
                          type="button"
                        >
                          Re-score
                        </button>
                        <button
                          className="rounded-full bg-slate-950 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800"
                          onClick={() =>
                            setFollowForm((current) => ({
                              ...current,
                              traderId: String(trader.id),
                            }))
                          }
                          type="button"
                        >
                          Use in follow form
                        </button>
                      </div>
                    </div>
                  </article>
                ))
              )}
            </div>
          </SectionFrame>

          <div className="grid gap-6">
            <SectionFrame
              eyebrow="Simulator"
              title="Risk-adjusted copy preview"
              description="Tune the follower wallet, the whale position, and the risk mode to preview the copy size before routing real trades."
            >
              <div className="grid gap-4 md:grid-cols-2">
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Follower equity
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setSimulationForm((current) => ({
                        ...current,
                        followerEquity: event.target.value,
                      }))
                    }
                    value={simulationForm.followerEquity}
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Whale position size
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setSimulationForm((current) => ({
                        ...current,
                        whalePositionSize: event.target.value,
                      }))
                    }
                    value={simulationForm.whalePositionSize}
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Whale leverage
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setSimulationForm((current) => ({
                        ...current,
                        whaleLeverage: event.target.value,
                      }))
                    }
                    value={simulationForm.whaleLeverage}
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Whale equity
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setSimulationForm((current) => ({
                        ...current,
                        whaleEquity: event.target.value,
                      }))
                    }
                    value={simulationForm.whaleEquity}
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Allocation cap
                  <input
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setSimulationForm((current) => ({
                        ...current,
                        allocationPct: event.target.value,
                      }))
                    }
                    value={simulationForm.allocationPct}
                  />
                </label>
                <label className="space-y-2 text-sm font-medium text-slate-700">
                  Risk mode
                  <select
                    className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                    onChange={(event) =>
                      setSimulationForm((current) => ({
                        ...current,
                        riskMode: event.target.value as RiskMode,
                      }))
                    }
                    value={simulationForm.riskMode}
                  >
                    <option value="safe">Safe</option>
                    <option value="balanced">Balanced</option>
                    <option value="aggressive">Aggressive</option>
                  </select>
                </label>
              </div>

              <div className="mt-4 flex flex-wrap gap-3">
                <button
                  className="rounded-full bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400"
                  onClick={() =>
                    startTransition(() => {
                      void runSimulation().catch((error: unknown) => {
                        setFeedback(
                          "error",
                          error instanceof Error
                            ? error.message
                            : "Simulation failed.",
                        );
                      });
                    })
                  }
                  type="button"
                >
                  Recalculate
                </button>
              </div>

              {simulation ? (
                <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                  <StatPill
                    label="Copied Size"
                    value={formatCurrency(simulation.result.size)}
                    accent="good"
                  />
                  <StatPill
                    label="Live Leverage"
                    value={`${simulation.result.leverage.toFixed(1)}x`}
                  />
                  <StatPill
                    label="Stop Loss"
                    value={formatCurrency(simulation.result.stop_loss)}
                  />
                  <StatPill
                    label="Take Profit"
                    value={formatCurrency(simulation.result.take_profit)}
                  />
                </div>
              ) : null}
            </SectionFrame>

            <SectionFrame
              eyebrow="Workspace"
              title="User setup and guardrails"
              description="Create a wallet workspace, load an existing one, and tune the risk envelope that drives copied trades."
            >
              <div className="grid gap-4 lg:grid-cols-2">
                <div className="space-y-4">
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Wallet address
                    <input
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setCreateUserForm((current) => ({
                          ...current,
                          address: event.target.value,
                        }))
                      }
                      value={createUserForm.address}
                    />
                  </label>
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Starting equity
                    <input
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setCreateUserForm((current) => ({
                          ...current,
                          equity: event.target.value,
                        }))
                      }
                      value={createUserForm.equity}
                    />
                  </label>
                  <label className="space-y-2 text-sm font-medium text-slate-700">
                    Default risk mode
                    <select
                      className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                      onChange={(event) =>
                        setCreateUserForm((current) => ({
                          ...current,
                          riskMode: event.target.value as RiskMode,
                        }))
                      }
                      value={createUserForm.riskMode}
                    >
                      <option value="safe">Safe</option>
                      <option value="balanced">Balanced</option>
                      <option value="aggressive">Aggressive</option>
                    </select>
                  </label>
                  <div className="flex flex-wrap gap-3">
                    <button
                      className="rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
                      onClick={() =>
                        startTransition(() => {
                          void handleCreateUser().catch((error: unknown) => {
                            setFeedback(
                              "error",
                              error instanceof Error
                                ? error.message
                                : "Could not create user.",
                            );
                          });
                        })
                      }
                      type="button"
                    >
                      Create workspace
                    </button>
                    <button
                      className="rounded-full border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-950 hover:text-slate-950"
                      onClick={() => {
                        setWorkspaceAddress(createUserForm.address);
                        startTransition(() => {
                          void handleRefreshWorkspace().catch((error: unknown) => {
                            setFeedback(
                              "error",
                              error instanceof Error
                                ? error.message
                                : "Could not load workspace.",
                            );
                          });
                        });
                      }}
                      type="button"
                    >
                      Load workspace
                    </button>
                  </div>
                </div>

                <div className="space-y-4 rounded-[1.6rem] border border-slate-200 bg-slate-50/80 p-4">
                  <div>
                    <h3 className="text-base font-semibold text-slate-950">
                      Active workspace
                    </h3>
                    <p className="mt-1 text-sm text-slate-600">
                      {user ? user.address : "No user loaded yet"}
                    </p>
                  </div>

                  <div className="grid gap-4 md:grid-cols-2">
                    <label className="space-y-2 text-sm font-medium text-slate-700">
                      Risk mode
                      <select
                        className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                        onChange={(event) =>
                          setSettingsForm((current) => ({
                            ...current,
                            riskMode: event.target.value as RiskMode,
                          }))
                        }
                        value={settingsForm.riskMode}
                      >
                        <option value="safe">Safe</option>
                        <option value="balanced">Balanced</option>
                        <option value="aggressive">Aggressive</option>
                      </select>
                    </label>
                    <label className="space-y-2 text-sm font-medium text-slate-700">
                      Max leverage
                      <input
                        className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                        onChange={(event) =>
                          setSettingsForm((current) => ({
                            ...current,
                            maxLeverage: event.target.value,
                          }))
                        }
                        value={settingsForm.maxLeverage}
                      />
                    </label>
                    <label className="space-y-2 text-sm font-medium text-slate-700">
                      Max position pct
                      <input
                        className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                        onChange={(event) =>
                          setSettingsForm((current) => ({
                            ...current,
                            maxPositionPct: event.target.value,
                          }))
                        }
                        value={settingsForm.maxPositionPct}
                      />
                    </label>
                    <label className="space-y-2 text-sm font-medium text-slate-700">
                      Max daily loss pct
                      <input
                        className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                        onChange={(event) =>
                          setSettingsForm((current) => ({
                            ...current,
                            maxDailyLossPct: event.target.value,
                          }))
                        }
                        value={settingsForm.maxDailyLossPct}
                      />
                    </label>
                  </div>

                  <label className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700">
                    <input
                      checked={settingsForm.autoTpSl}
                      className="h-4 w-4 rounded border-slate-300"
                      onChange={(event) =>
                        setSettingsForm((current) => ({
                          ...current,
                          autoTpSl: event.target.checked,
                        }))
                      }
                      type="checkbox"
                    />
                    Auto place take-profit and stop-loss orders
                  </label>

                  <button
                    className="rounded-full bg-amber-300 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-amber-200"
                    onClick={() =>
                      startTransition(() => {
                        void handleUpdateSettings().catch((error: unknown) => {
                          setFeedback(
                            "error",
                            error instanceof Error
                              ? error.message
                              : "Could not update settings.",
                          );
                        });
                      })
                    }
                    type="button"
                  >
                    Save guardrails
                  </button>
                </div>
              </div>
            </SectionFrame>
          </div>
        </div>

        <div className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
          <SectionFrame
            eyebrow="Follow"
            title="Copy roster controls"
            description="Pick a trader, set the copy envelope for that relationship, and sync it into the backend."
          >
            <div className="grid gap-4 md:grid-cols-2">
              <label className="space-y-2 text-sm font-medium text-slate-700">
                Workspace address
                <input
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                  onChange={(event) => setWorkspaceAddress(event.target.value)}
                  value={workspaceAddress}
                />
              </label>
              <label className="space-y-2 text-sm font-medium text-slate-700">
                Trader
                <select
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                  onChange={(event) =>
                    setFollowForm((current) => ({
                      ...current,
                      traderId: event.target.value,
                    }))
                  }
                  value={followForm.traderId}
                >
                  {traderOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-2 text-sm font-medium text-slate-700">
                Allocation pct
                <input
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                  onChange={(event) =>
                    setFollowForm((current) => ({
                      ...current,
                      allocationPct: event.target.value,
                    }))
                  }
                  value={followForm.allocationPct}
                />
              </label>
              <label className="space-y-2 text-sm font-medium text-slate-700">
                Max leverage
                <input
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                  onChange={(event) =>
                    setFollowForm((current) => ({
                      ...current,
                      maxLeverage: event.target.value,
                    }))
                  }
                  value={followForm.maxLeverage}
                />
              </label>
              <label className="space-y-2 text-sm font-medium text-slate-700">
                Max position pct
                <input
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                  onChange={(event) =>
                    setFollowForm((current) => ({
                      ...current,
                      maxPositionPct: event.target.value,
                    }))
                  }
                  value={followForm.maxPositionPct}
                />
              </label>
              <label className="space-y-2 text-sm font-medium text-slate-700">
                Copy risk mode
                <select
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none transition focus:border-cyan-400"
                  onChange={(event) =>
                    setFollowForm((current) => ({
                      ...current,
                      riskMode: event.target.value as RiskMode,
                    }))
                  }
                  value={followForm.riskMode}
                >
                  <option value="safe">Safe</option>
                  <option value="balanced">Balanced</option>
                  <option value="aggressive">Aggressive</option>
                </select>
              </label>
            </div>

            <div className="mt-4 flex flex-wrap gap-3">
              <button
                className="rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
                onClick={() =>
                  startTransition(() => {
                    void handleFollowTrader().catch((error: unknown) => {
                      setFeedback(
                        "error",
                        error instanceof Error
                          ? error.message
                          : "Could not follow trader.",
                      );
                    });
                  })
                }
                type="button"
              >
                Save follow profile
              </button>
              <button
                className="rounded-full border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-950 hover:text-slate-950"
                onClick={() =>
                  startTransition(() => {
                    void handleRefreshWorkspace().catch((error: unknown) => {
                      setFeedback(
                        "error",
                        error instanceof Error
                          ? error.message
                          : "Could not refresh workspace.",
                      );
                    });
                  })
                }
                type="button"
              >
                Refresh workspace feeds
              </button>
            </div>

            <div className="mt-5 space-y-3">
              {following.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-500">
                  No followed traders yet. Save a follow profile to populate this
                  section.
                </div>
              ) : (
                following.map((entry) => (
                  <div
                    key={entry.trader_id}
                    className="flex flex-col gap-3 rounded-[1.5rem] border border-slate-200 bg-slate-50/70 p-4 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div>
                      <h3 className="font-semibold text-slate-950">
                        {entry.trader_name}
                      </h3>
                      <p className="mt-1 text-sm text-slate-500">
                        {entry.trader_address}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-3">
                      <StatPill
                        label="Allocation"
                        value={formatPercent(entry.allocation_pct * 100)}
                      />
                      <StatPill
                        label="Cap"
                        value={formatPercent(entry.max_position_pct * 100)}
                      />
                      <StatPill
                        label="Mode"
                        value={entry.risk_mode}
                        accent="good"
                      />
                      <button
                        className="rounded-full border border-rose-300 px-4 py-2 text-sm font-semibold text-rose-700 transition hover:border-rose-500 hover:text-rose-900"
                        onClick={() =>
                          startTransition(() => {
                            void handleUnfollowTrader(entry.trader_id).catch(
                              (error: unknown) => {
                                setFeedback(
                                  "error",
                                  error instanceof Error
                                    ? error.message
                                    : "Could not unfollow trader.",
                                );
                              },
                            );
                          })
                        }
                        type="button"
                      >
                        Unfollow
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </SectionFrame>

          <div className="grid gap-6">
            <SectionFrame
              eyebrow="Positions"
              title="Open copied positions"
              description="Monitor the trades this workspace currently has open and inspect the PnL envelope at a glance."
            >
              <div className="space-y-3">
                {positions.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-500">
                    No open copied positions yet.
                  </div>
                ) : (
                  positions.map((position) => (
                    <div
                      key={position.id}
                      className="grid gap-3 rounded-[1.5rem] border border-slate-200 bg-slate-50/70 p-4 md:grid-cols-[1.2fr_1fr_auto]"
                    >
                      <div>
                        <h3 className="font-semibold text-slate-950">
                          {position.symbol}
                        </h3>
                        <p className="mt-1 text-sm text-slate-500">
                          {position.side.toUpperCase()} at{" "}
                          {formatCurrency(position.entry_price)}
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-3">
                        <StatPill
                          label="Size"
                          value={formatCurrency(position.size)}
                        />
                        <StatPill
                          label="PnL"
                          value={formatCurrency(position.pnl)}
                          accent={position.pnl >= 0 ? "good" : "warn"}
                        />
                        <StatPill
                          label="PnL %"
                          value={formatPercent(position.pnl_pct)}
                          accent={position.pnl_pct >= 0 ? "good" : "warn"}
                        />
                      </div>
                      <div className="text-sm text-slate-500">
                        {formatTimestamp(position.opened_at)}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </SectionFrame>

            <SectionFrame
              eyebrow="Activity"
              title="Event stream"
              description="Every follow decision, copy event, and failure message from the backend surfaces here for quick debugging."
            >
              <div className="space-y-3">
                {events.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-500">
                    No events yet.
                  </div>
                ) : (
                  events.map((event) => (
                    <div
                      key={event.id}
                      className="rounded-[1.5rem] border border-slate-200 bg-slate-50/70 p-4"
                    >
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <span className="text-xs font-semibold uppercase tracking-[0.26em] text-cyan-700">
                          {event.type}
                        </span>
                        <span className="text-sm text-slate-500">
                          {formatTimestamp(event.created_at)}
                        </span>
                      </div>
                      <p className="mt-3 text-sm leading-6 text-slate-700">
                        {event.message}
                      </p>
                      {event.metadata ? (
                        <pre className="mt-3 overflow-x-auto rounded-2xl bg-slate-950 px-4 py-3 text-xs leading-6 text-cyan-100">
                          {event.metadata}
                        </pre>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </SectionFrame>
          </div>
        </div>

        {isPending ? (
          <div className="text-center text-sm font-medium text-slate-500">
            Syncing with the backend...
          </div>
        ) : null}
      </div>
    </main>
  );
}
